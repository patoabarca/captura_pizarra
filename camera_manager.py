import cv2
import threading
import time
from collections import deque
import config

class CameraManager:
    """
    Gestiona la captura de video de la cámara en un hilo independiente para evitar lag,
    y mantiene un búfer circular de los fotogramas recientes con sus marcas temporales.
    """
    @staticmethod
    def detect_available_cameras():
        """Escanea los índices de cámara 0 a 4 de la computadora para ver cuáles están activos."""
        import os
        available = []
        for index in range(5):
            cap = cv2.VideoCapture(index, cv2.CAP_DSHOW if os.name == 'nt' else cv2.CAP_ANY)
            if cap is not None and cap.isOpened():
                available.append(index)
                cap.release()
        return available

    def __init__(self, camera_index=config.CAMERA_INDEX, 
                 width=config.CAMERA_WIDTH, 
                 height=config.CAMERA_HEIGHT, 
                 buffer_max_frames=config.BUFFER_MAX_FRAMES):
        self.camera_index = camera_index
        self.width = width
        self.height = height
        
        # Cámara (cv2.VideoCapture)
        self.cap = None
        
        # Búfer circular para almacenar diccionarios: {"frame": frame, "timestamp": timestamp}
        self.buffer = deque(maxlen=buffer_max_frames)
        self.buffer_lock = threading.Lock()
        
        # Hilo de captura
        self.thread = None
        self.running = False
        
        # Último frame capturado (para acceso rápido)
        self.latest_frame = None
        self.ret = False
        
    def start(self):
        """Inicializa la cámara y arranca el hilo de captura."""
        import os
        print(f"[CameraManager] Intentando abrir la cámara con índice {self.camera_index} (DirectShow)...")
        self.cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW if os.name == 'nt' else cv2.CAP_ANY)
        
        # Configurar resolución
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        
        # Verificar si se abrió correctamente
        if not self.cap.isOpened():
            raise RuntimeError(f"No se pudo abrir la cámara con índice {self.camera_index}.")
        
        # Obtener y reportar resolución real configurada por el hardware
        actual_w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        print(f"[CameraManager] Cámara abierta correctamente. Resolución: {actual_w}x{actual_h}")
        
        # Iniciar hilo de lectura de frames
        self.running = True
        self.thread = threading.Thread(target=self._update_loop, daemon=True)
        self.thread.start()
        print("[CameraManager] Hilo de captura iniciado.")

    def _update_loop(self):
        """Bucle que corre en un hilo de fondo leyendo frames continuamente."""
        while self.running:
            if self.cap is not None:
                ret, frame = self.cap.read()
                if ret:
                    self.ret = True
                    self.latest_frame = frame
                    
                    # Añadir al búfer circular de forma segura
                    with self.buffer_lock:
                        self.buffer.append({
                            "frame": frame.copy(),
                            "timestamp": time.time()
                        })
                else:
                    self.ret = False
                    print("[CameraManager] Advertencia: No se pudo leer el frame de la cámara.")
            
            # Dormir una pequeña fracción para no sobrecargar la CPU
            # (30 FPS -> aprox 33ms por frame, dormimos un poco menos para estar al día)
            time.sleep(0.01)

    def read(self):
        """Devuelve el último fotograma capturado."""
        return self.ret, self.latest_frame

    def get_recent_frames(self, duration_sec):
        """
        Devuelve una lista con los fotogramas guardados dentro del búfer
        que se encuentren en el rango de los últimos `duration_sec` segundos.
        """
        now = time.time()
        start_time = now - duration_sec
        recent = []
        
        with self.buffer_lock:
            for item in self.buffer:
                if item["timestamp"] >= start_time:
                    recent.append(item)
                    
        return recent

    def stop(self):
        """Detiene el hilo de fondo y libera los recursos de la cámara."""
        print("[CameraManager] Deteniendo gestor de cámara...")
        self.running = False
        if self.thread is not None:
            self.thread.join(timeout=1.0)
            
        if self.cap is not None:
            self.cap.release()
            self.cap = None
            
        print("[CameraManager] Cámara liberada y recursos limpiados.")
