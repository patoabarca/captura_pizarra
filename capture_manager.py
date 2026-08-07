import os
import cv2
import json
import time
from datetime import datetime
import config
from image_processor import ImageProcessor

class CaptureManager:
    """
    Gestiona la selección inteligente del mejor fotograma del búfer circular,
    el guardado de las capturas (original y mejorada) en disco, y el registro
    de metadatos en un archivo JSON.
    """
    def __init__(self, captures_dir=config.CAPTURES_DIR, metadata_file=config.METADATA_FILE, session_id=None):
        self.captures_dir = captures_dir
        self.metadata_file = metadata_file
        self.session_id = session_id if session_id else datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Asegurar que exista la carpeta de capturas
        os.makedirs(self.captures_dir, exist_ok=True)
        
        # Cargar metadatos existentes
        self.metadata_list = self._load_metadata()

    def _load_metadata(self):
        """Carga el archivo JSON de metadatos o crea uno nuevo vacío si no existe."""
        if os.path.exists(self.metadata_file):
            try:
                with open(self.metadata_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                print(f"[CaptureManager] Error al leer {self.metadata_file}: {e}. Reiniciando metadatos.")
                return []
        return []

    def _save_metadata(self):
        """Guarda la lista de metadatos actual en el archivo JSON."""
        try:
            with open(self.metadata_file, "w", encoding="utf-8") as f:
                json.dump(self.metadata_list, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"[CaptureManager] Error al guardar metadatos: {e}")

    def select_best_frame(self, recent_frames, gesture_detector):
        """
        Selecciona el mejor fotograma libre de obstrucción (mano del profesor):
        
        Dado que el gesto de pulgar se sostiene por 1.5s:
        - El rango [0.0s a 1.5s] atrás contiene la mano levantada.
        - El rango [1.5s a 3.0s] atrás corresponde a antes de que el gesto se completara
          (cuando la mano estaba abajo o subiendo).
        
        Por lo tanto, buscamos en los frames más antiguos del búfer (antes de los 1.5s)
        para asegurar que la pizarra esté despejada, y seleccionamos el más nítido de ellos.
        """
        if not recent_frames:
            return None, 0.0
            
        now = time.time()
        print(f"[CaptureManager] Analizando {len(recent_frames)} fotogramas del búfer circular...")
        
        # Separar en dos categorías:
        # 1. Ventana segura: frames capturados hace más de 1.5 segundos (antes del gesto)
        # 2. Ventana activa: frames capturados en los últimos 1.5 segundos (con la mano arriba)
        safe_candidates = []
        active_candidates = []
        
        for item in recent_frames:
            frame = item["frame"]
            timestamp = item["timestamp"]
            age = now - timestamp
            sharpness = ImageProcessor.calculate_sharpness(frame)
            
            cand_data = {
                "frame": frame,
                "timestamp": timestamp,
                "sharpness": sharpness,
                "age": age
            }
            
            # Si el frame es anterior a la validación del gesto (más de 1.4s de antigüedad)
            if age >= 1.4:
                safe_candidates.append(cand_data)
            else:
                active_candidates.append(cand_data)
                
        # Ordenar ambas listas por nitidez (descendente)
        safe_candidates.sort(key=lambda x: x["sharpness"], reverse=True)
        active_candidates.sort(key=lambda x: x["sharpness"], reverse=True)
        
        # 1. Intentar buscar en la zona segura (antes de levantar la mano)
        print(f"[CaptureManager] Zona segura: {len(safe_candidates)} frames. Zona activa: {len(active_candidates)} frames.")
        for cand in safe_candidates[:5]:  # Evaluar los 5 más nítidos de la zona segura
            res = gesture_detector.process_frame(cand["frame"])
            # Si en efecto no hay mano detectada, ¡este es perfecto!
            if not res or not res.hand_landmarks:
                print(f" -> Seleccionado de ZONA SEGURA sin mano (Antigüedad: {cand['age']:.1f}s, Nitidez: {cand['sharpness']:.2f})")
                return cand["frame"], cand["sharpness"]
                
        # 2. Si no encontramos ninguno libre en la zona segura (o estaba vacía),
        # buscamos en la zona activa pero filtrando los que no tengan mano
        for cand in active_candidates[:5]:
            res = gesture_detector.process_frame(cand["frame"])
            if not res or not res.hand_landmarks:
                print(f" -> Seleccionado de ZONA ACTIVA sin mano (Antigüedad: {cand['age']:.1f}s, Nitidez: {cand['sharpness']:.2f})")
                return cand["frame"], cand["sharpness"]
                
        # 3. Fallback absoluto: el frame más nítido de todo el búfer
        all_candidates = safe_candidates + active_candidates
        all_candidates.sort(key=lambda x: x["sharpness"], reverse=True)
        fallback = all_candidates[0]
        print(f" -> Fallback: Todos los frames tienen mano. Seleccionando el más nítido global (Nitidez: {fallback['sharpness']:.2f})")
        return fallback["frame"], fallback["sharpness"]

    def save_capture(self, original_frame, processed_frame, confidence, sharpness):
        """
        Guarda las dos versiones de la captura e incrementa el registro en el archivo JSON.
        Devuelve el número de captura y las rutas.
        """
        # Filtrar capturas que pertenecen a la sesión actual
        session_entries = [m for m in self.metadata_list if m.get("session_id") == self.session_id]
        capture_num = len(session_entries) + 1
        now = datetime.now()
        
        # Formato de nombres: capture_YYYYMMDD_HHMMSS_001
        base_name = f"capture_{self.session_id}_{capture_num:03d}"
        
        orig_filename = f"{base_name}_original.jpg"
        board_filename = f"{base_name}_board.jpg"
        
        orig_path = os.path.join(self.captures_dir, orig_filename)
        board_path = os.path.join(self.captures_dir, board_filename)
        
        # Guardar en disco
        cv2.imwrite(orig_path, original_frame)
        cv2.imwrite(board_path, processed_frame)
        
        # Registrar metadatos
        meta_entry = {
            "session_id": self.session_id,
            "numero_captura": capture_num,
            "fecha": now.strftime("%Y-%m-%d"),
            "hora": now.strftime("%H:%M:%S"),
            "confianza_gesto": float(confidence),
            "puntuacion_nitidez": float(sharpness),
            "archivo_original": orig_filename,
            "archivo_pizarra": board_filename
        }
        
        self.metadata_list.append(meta_entry)
        self._save_metadata()
        
        print(f"[CaptureManager] Captura #{capture_num} guardada correctamente para la sesión {self.session_id}:")
        print(f"  - Original: {orig_filename}")
        print(f"  - Pizarra: {board_filename}")
        
        return capture_num, orig_filename, board_filename

    def update_analysis(self, capture_num, analysis_results):
        """Actualiza la entrada correspondiente a capture_num en los metadatos de la sesión con el análisis multimodal."""
        for entry in self.metadata_list:
            if entry.get("session_id") == self.session_id and entry["numero_captura"] == capture_num:
                entry["transcripcion"] = analysis_results.get("transcripcion", "")
                entry["resumen"] = analysis_results.get("resumen", "")
                entry["partes_ilegibles"] = analysis_results.get("partes_ilegibles", [])
                self._save_metadata()
                print(f"\n[CaptureManager] Metadatos actualizados con análisis IA para captura #{capture_num} de la sesión actual.")
                break
