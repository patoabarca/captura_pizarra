import os
import cv2
import json
import time
import numpy as np
import config

class BoardDetector:
    """
    Gestiona la calibración manual de las cuatro esquinas de la pizarra,
    su persistencia en un archivo JSON y la corrección de perspectiva (warp).
    También guarda otros parámetros de sesión como el índice de cámara seleccionado.
    """
    def __init__(self, config_path=config.BOARD_CONFIG_FILE):
        self.config_path = config_path
        self.corners = self._load_corners()

    def _load_corners(self):
        """Carga las esquinas desde el archivo JSON si existe y es válido (soporta formato lista y diccionario)."""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r") as f:
                    data = json.load(f)
                    # Formato antiguo: lista de 4 puntos
                    if isinstance(data, list) and len(data) == 4:
                        return np.array(data, dtype=np.float32)
                    # Formato nuevo: diccionario
                    elif isinstance(data, dict):
                        corners_data = data.get("corners")
                        if corners_data and len(corners_data) == 4:
                            return np.array(corners_data, dtype=np.float32)
            except Exception as e:
                print(f"[BoardDetector] Error al leer calibración existente: {e}")
        return None

    def load_camera_index(self):
        """Devuelve el índice de cámara guardado en la configuración, o None si no existe."""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data.get("camera_index")
            except Exception as e:
                print(f"[BoardDetector] Error al cargar índice de cámara: {e}")
        return None

    def save_corners(self, camera_index=None):
        """Guarda las cuatro esquinas calibradas en el archivo JSON, preservando el diccionario."""
        if self.corners is not None and len(self.corners) == 4:
            try:
                # Intentar cargar datos existentes para no sobreescribir otros campos
                data = {}
                if os.path.exists(self.config_path):
                    try:
                        with open(self.config_path, "r") as f:
                            loaded = json.load(f)
                            if isinstance(loaded, dict):
                                data = loaded
                    except:
                        pass
                
                data["corners"] = self.corners.tolist()
                if camera_index is not None:
                    data["camera_index"] = camera_index
                
                with open(self.config_path, "w") as f:
                    json.dump(data, f, indent=4)
                print(f"[BoardDetector] Calibración guardada en {self.config_path}")
            except Exception as e:
                print(f"[BoardDetector] Error al guardar calibración: {e}")

    def save_camera_index(self, camera_index):
        """Guarda únicamente el índice de cámara en el archivo de configuración."""
        try:
            data = {}
            if os.path.exists(self.config_path):
                try:
                    with open(self.config_path, "r") as f:
                        loaded = json.load(f)
                        if isinstance(loaded, dict):
                            data = loaded
                except:
                    pass
            
            data["camera_index"] = int(camera_index)
            with open(self.config_path, "w") as f:
                json.dump(data, f, indent=4)
            print(f"[BoardDetector] Índice de cámara {camera_index} guardado en la configuración.")
        except Exception as e:
            print(f"[BoardDetector] Error al guardar índice de cámara: {e}")

    def has_calibration(self):
        """Devuelve True si ya hay una calibración válida guardada."""
        return self.corners is not None and len(self.corners) == 4

    def calibrate(self, cam_manager):
        """
        Abre una interfaz interactiva de OpenCV para seleccionar las 4 esquinas de la pizarra.
        Si ya existe una calibración, la muestra en pantalla y permite aceptarla presionando
        la tecla Espacio, o rehacerla haciendo clic con el ratón.
        """
        # Esperar a obtener un frame válido
        ret, frame = cam_manager.read()
        while not ret or frame is None:
            time.sleep(0.05)
            ret, frame = cam_manager.read()
            
        print("\n==========================================================")
        print(" ASISTENTE DE CONFIGURACIÓN DE PIZARRA")
        print("==========================================================")
        if self.has_calibration():
            print(">>> Se detectó una calibración previa.")
            print(">>> Presioná la barra ESPACIADORA para usar la calibración existente.")
            print(">>> O hacé clic en la imagen para recalibrar (seleccionar 4 esquinas).")
        else:
            print(">>> Seleccioná las 4 esquinas de la pizarra haciendo clic en este orden:")
            print("  1. Superior Izquierda (Top-Left)")
            print("  2. Superior Derecha (Top-Right)")
            print("  3. Inferior Derecha (Bottom-Right)")
            print("  4. Inferior Izquierda (Bottom-Left)")
        print("----------------------------------------------------------")
        
        clicked_points = []
        window_name = "Configuracion de Pizarra"
        
        point_labels = [
            "Superior Izquierda (Top-Left)",
            "Superior Derecha (Top-Right)",
            "Inferior Derecha (Bottom-Right)",
            "Inferior Izquierda (Bottom-Left)"
        ]
        
        calibration_frame = frame.copy()
        
        # Si ya existe calibración, la dibujamos en amarillo como referencia
        if self.has_calibration():
            pts = self.corners.astype(np.int32).reshape((-1, 1, 2))
            cv2.polylines(calibration_frame, [pts], isClosed=True, color=(0, 255, 255), thickness=2, lineType=cv2.LINE_AA)
            for idx, pt in enumerate(self.corners):
                x_c, y_c = int(pt[0]), int(pt[1])
                cv2.circle(calibration_frame, (x_c, y_c), 6, (0, 165, 255), -1, cv2.LINE_AA)
                cv2.putText(calibration_frame, str(idx + 1), (x_c + 10, y_c - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 165, 255), 2, cv2.LINE_AA)
        
        # Estado interno para saber si el usuario empezó a hacer clics nuevos
        user_recalibrating = False
        
        def mouse_callback(event, x, y, flags, param):
            nonlocal user_recalibrating, calibration_frame
            if event == cv2.EVENT_LBUTTONDOWN:
                # Si es el primer clic de la recalibración, limpiamos el frame y los puntos previos
                if not user_recalibrating:
                    user_recalibrating = True
                    clicked_points.clear()
                    calibration_frame = frame.copy()
                    print("[BoardDetector] Iniciando nueva selección de esquinas...")
                    
                if len(clicked_points) < 4:
                    clicked_points.append((x, y))
                    print(f"Esquina {len(clicked_points)} registrada: ({x}, {y})")
                    
                    # Dibujar punto en rojo
                    cv2.circle(calibration_frame, (x, y), 8, (0, 0, 255), -1, cv2.LINE_AA)
                    cv2.putText(calibration_frame, str(len(clicked_points)), (x + 10, y - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2, cv2.LINE_AA)
                    
                    if len(clicked_points) > 1:
                        cv2.line(calibration_frame, clicked_points[-2], clicked_points[-1], (0, 255, 0), 2, cv2.LINE_AA)
                        
                    if len(clicked_points) == 4:
                        cv2.line(calibration_frame, clicked_points[-1], clicked_points[0], (0, 255, 0), 2, cv2.LINE_AA)
                    
                    cv2.imshow(window_name, calibration_frame)
        
        cv2.namedWindow(window_name)
        cv2.setMouseCallback(window_name, mouse_callback)
        cv2.imshow(window_name, calibration_frame)
        
        calibration_finished = False
        
        while not calibration_finished:
            guide_frame = calibration_frame.copy()
            
            # Encabezado guía
            cv2.rectangle(guide_frame, (0, 0), (guide_frame.shape[1], 40), (0, 0, 0), -1)
            
            if not user_recalibrating and self.has_calibration():
                guide_text = "PRESIONA ESPACIO PARA ACEPTAR EXISTENTE, o haz clic para recalibrar"
                cv2.putText(guide_frame, guide_text, (15, 26),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
            else:
                if len(clicked_points) < 4:
                    current_label = point_labels[len(clicked_points)]
                    guide_text = f"Haga clic en: {current_label}"
                else:
                    guide_text = "Calibracion completa. Guardando..."
                cv2.putText(guide_frame, guide_text, (15, 26),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
            
            cv2.imshow(window_name, guide_frame)
            
            key = cv2.waitKey(30) & 0xFF
            
            # Si presiona Espacio (32) o Enter (13) y tenemos calibración previa válida, la aceptamos
            if key == 32 or key == 13:
                if not user_recalibrating and self.has_calibration():
                    print("[BoardDetector] Calibración previa aceptada por el usuario.")
                    calibration_finished = True
                    break
            
            # Salir con 'q' o ESC
            if key == ord('q') or key == 27:
                print("[BoardDetector] Calibración cancelada o cerrada.")
                cv2.destroyWindow(window_name)
                # Si cancela pero ya tenía calibración, seguimos adelante con la previa
                return self.has_calibration()
                
            # Si ya completamos los 4 clics nuevos, finalizamos
            if user_recalibrating and len(clicked_points) == 4:
                calibration_finished = True
                
        # Guardar en caso de haber hecho una calibración nueva
        if user_recalibrating and len(clicked_points) == 4:
            final_guide = calibration_frame.copy()
            cv2.rectangle(final_guide, (0, 0), (final_guide.shape[1], 40), (0, 150, 0), -1)
            cv2.putText(final_guide, "Nueva calibración guardada con éxito!", (15, 26),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
            cv2.imshow(window_name, final_guide)
            cv2.waitKey(800)
            
            self.corners = np.array(clicked_points, dtype=np.float32)
            # Conservamos el índice de cámara al guardar las esquinas
            camera_index = self.load_camera_index()
            self.save_corners(camera_index=camera_index)
            
        cv2.destroyWindow(window_name)
        return True

    def get_board_warp(self, frame):
        """
        Corrige la perspectiva de la pizarra en el frame utilizando homografía de 4 puntos.
        Recorta la región y la redimensiona a config.BOARD_WARP_WIDTH x config.BOARD_WARP_HEIGHT.
        """
        if self.corners is None or len(self.corners) != 4:
            # Si no está calibrado, devuelve el frame original
            return frame
            
        # Destino: Pizarra plana y rectificada con tamaño configurado
        dst_pts = np.array([
            [0, 0],
            [config.BOARD_WARP_WIDTH - 1, 0],
            [config.BOARD_WARP_WIDTH - 1, config.BOARD_WARP_HEIGHT - 1],
            [0, config.BOARD_WARP_HEIGHT - 1]
        ], dtype=np.float32)
        
        # Calcular matriz de homografía
        matrix = cv2.getPerspectiveTransform(self.corners, dst_pts)
        
        # Aplicar transformación
        warped = cv2.warpPerspective(frame, matrix, (config.BOARD_WARP_WIDTH, config.BOARD_WARP_HEIGHT))
        return warped

    def draw_board_outline(self, frame):
        """Dibuja un polígono verde delineando la pizarra calibrada en el frame actual."""
        if self.corners is not None and len(self.corners) == 4:
            pts = self.corners.astype(np.int32).reshape((-1, 1, 2))
            cv2.polylines(frame, [pts], isClosed=True, color=(0, 255, 0), thickness=2, lineType=cv2.LINE_AA)
        return frame
