import os

# ==============================================================================
# CONFIGURACIÓN GENERAL DEL SISTEMA DE CAPTURA DE PIZARRA
# ==============================================================================

# --- Parámetros de la Cámara ---
CAMERA_INDEX = 0             # Índice de la cámara por defecto (generalmente 0)
CAMERA_WIDTH = 1280          # Ancho deseado de la captura (HD)
CAMERA_HEIGHT = 720          # Alto deseado de la captura (HD)
TARGET_FPS = 30              # FPS objetivo para cálculos temporales

# --- Búfer Circular ---
BUFFER_DURATION_SEC = 3.0    # Tiempo a mantener en memoria (segundos)
# Cantidad de frames a mantener (3 segundos * 30 FPS = 90)
BUFFER_MAX_FRAMES = int(BUFFER_DURATION_SEC * TARGET_FPS)

# --- Detector de Gestos (Pulgar hacia arriba) ---
# Confianza mínima para la detección de la mano/gesto (0.0 a 1.0)
GESTURE_CONFIDENCE_THRESHOLD = 0.50
# Tiempo continuo requerido para validar la intención (segundos)
GESTURE_HOLD_DURATION_SEC = 1.5
# Fotogramas consecutivos requeridos (1.5 * 30 = 45 frames)
GESTURE_HOLD_FRAMES = int(GESTURE_HOLD_DURATION_SEC * TARGET_FPS)

# Cooldown después de capturar una pizarra (segundos)
COOLDOWN_DURATION_SEC = 5.0

# --- Persistencia y Rutas ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CAPTURES_DIR = os.path.join(BASE_DIR, "captures")
METADATA_FILE = os.path.join(CAPTURES_DIR, "metadata.json")
BOARD_CONFIG_FILE = os.path.join(BASE_DIR, "board_config.json")

# --- Procesamiento de Imagen ---
# Ancho y alto de la imagen de la pizarra una vez rectificada y recortada
BOARD_WARP_WIDTH = 1280
BOARD_WARP_HEIGHT = 720

# Parámetros para nitidez y mejoras
SHARPNESS_WINDOW_SEC = 2.0   # Ventana de tiempo previo para buscar el frame más nítido (segundos)
SHARPNESS_MAX_FRAMES = int(SHARPNESS_WINDOW_SEC * TARGET_FPS)

# --- Analizador de Contenido (Gemini API) ---
GEMINI_MODEL_NAME = "gemini-2.5-flash"  # Modelo multimodal rápido e inteligente
