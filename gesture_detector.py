import os
import urllib.request
import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import config

# Conexiones de la mano estándar de MediaPipe (21 puntos clave)
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),        # Pulgar
    (0, 5), (5, 6), (6, 7), (7, 8),        # Índice
    (9, 10), (10, 11), (11, 12),           # Medio
    (13, 14), (14, 15), (15, 16),          # Anular
    (0, 17), (17, 18), (18, 19), (19, 20), # Meñique
    (5, 9), (9, 13), (13, 17)              # Conexiones de la palma
]

class GestureDetector:
    """
    Clase encargada de inicializar MediaPipe Gesture Recognizer,
    procesar fotogramas para reconocer el gesto de 'pulgar hacia arriba'
    y dibujar el esqueleto de la mano en pantalla.
    """
    def __init__(self, max_num_hands=1):
        self.model_filename = "gesture_recognizer.task"
        self.model_path = os.path.join(config.BASE_DIR, self.model_filename)
        
        # Descargar el modelo automáticamente si no existe en la carpeta del proyecto
        if not os.path.exists(self.model_path):
            print(f"\n[GestureDetector] Descargando '{self.model_filename}' desde los servidores de Google...")
            url = "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/latest/gesture_recognizer.task"
            try:
                # Crear el directorio si no existe
                os.makedirs(config.BASE_DIR, exist_ok=True)
                urllib.request.urlretrieve(url, self.model_path)
                print("[GestureDetector] Descarga finalizada con éxito.")
            except Exception as e:
                raise RuntimeError(
                    f"No se pudo descargar el modelo de gestos desde {url}. "
                    f"Detalle del error: {e}"
                )
            
        # Configurar las opciones de MediaPipe Gesture Recognizer
        base_options = python.BaseOptions(model_asset_path=self.model_path)
        options = vision.GestureRecognizerOptions(
            base_options=base_options,
            num_hands=max_num_hands,
            running_mode=vision.RunningMode.IMAGE
        )
        self.recognizer = vision.GestureRecognizer.create_from_options(options)
        
    def process_frame(self, frame):
        """
        Procesa un fotograma (formato BGR de OpenCV), lo convierte al formato
        interno de MediaPipe y corre el reconocedor de gestos.
        """
        if frame is None:
            return None
            
        # Convertir BGR a RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        # Crear objeto Image de MediaPipe
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        
        # Ejecutar reconocimiento
        result = self.recognizer.recognize(mp_image)
        return result

    def check_thumb_up(self, result):
        """
        Analiza los resultados del detector de gestos.
        Retorna (is_detected, confidence) indicando si se detecta 'Thumb_Up'
        y el nivel de confianza (0.0 a 1.0).
        """
        if not result or not result.gestures:
            return False, 0.0
            
        # Analizar gestos para cada mano detectada
        for hand_gestures in result.gestures:
            for gesture in hand_gestures:
                if gesture.category_name in ["Thumb_Up", "Thumbs_Up"]:
                    confidence = gesture.score
                    # Si supera la confianza mínima configurada
                    if confidence >= config.GESTURE_CONFIDENCE_THRESHOLD:
                        return True, confidence
                        
        return False, 0.0

    def draw_landmarks(self, frame, result, is_thumb_up=False):
        """
        Dibuja el esqueleto de la mano en el frame.
        Si `is_thumb_up` es True, dibuja las conexiones en verde brillante.
        Si es False, las dibuja en amarillo/celeste.
        """
        if not result or not result.hand_landmarks:
            return frame
            
        h, w, _ = frame.shape
        # Si el pulgar está arriba, usamos verde, sino un color azulado/celeste
        color_connections = (0, 255, 0) if is_thumb_up else (255, 200, 0)
        color_joints = (0, 0, 255) # Rojo para las articulaciones
        
        for hand_lms in result.hand_landmarks:
            # 1. Dibujar líneas de conexión
            for start_idx, end_idx in HAND_CONNECTIONS:
                if start_idx < len(hand_lms) and end_idx < len(hand_lms):
                    lm_start = hand_lms[start_idx]
                    lm_end = hand_lms[end_idx]
                    
                    pt1 = (int(lm_start.x * w), int(lm_start.y * h))
                    pt2 = (int(lm_end.x * w), int(lm_end.y * h))
                    cv2.line(frame, pt1, pt2, color_connections, 2, cv2.LINE_AA)
            
            # 2. Dibujar círculos en las articulaciones
            for lm in hand_lms:
                pt = (int(lm.x * w), int(lm.y * h))
                cv2.circle(frame, pt, 4, color_joints, -1, cv2.LINE_AA)
                
        return frame

    def close(self):
        """Libera los recursos del reconocedor."""
        self.recognizer.close()
