import cv2
import time
import sys
import os
import threading
from camera_manager import CameraManager
from gesture_detector import GestureDetector
from capture_manager import CaptureManager
from board_detector import BoardDetector
from image_processor import ImageProcessor
from content_analyzer import GeminiBoardAnalyzer
import config

def async_analysis_worker(capture_num, board_image_path, capture_manager, analyzer):
    """
    Función trabajadora que corre en un hilo de fondo.
    Envía la imagen a la API de Gemini y guarda la transcripción/resumen
    en el archivo de metadatos cuando finaliza.
    """
    print(f"\n[Worker IA] Hilo de análisis iniciado para la captura #{capture_num}...")
    try:
        analysis_results = analyzer.analyze_board(board_image_path)
        capture_manager.update_analysis(capture_num, analysis_results)
    except Exception as e:
        print(f"[Worker IA] Error en el análisis de la captura #{capture_num}: {e}")

def main():
    print("==========================================================")
    print(" INICIANDO SISTEMA DE CAPTURA DE PIZARRA - ETAPA 6")
    print("==========================================================")
    
    # Generar ID único para la sesión actual
    from datetime import datetime
    session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Inicializar componentes básicos
    capture_manager = CaptureManager(session_id=session_id)
    board_detector = BoardDetector()
    try:
        analyzer = GeminiBoardAnalyzer()
    except Exception as e:
        print(f"[Main] Error al inicializar analizador de contenido: {e}")
        analyzer = None
        
    # 1. Detectar cámaras disponibles en el sistema
    available_cameras = CameraManager.detect_available_cameras()
    saved_cam_index = board_detector.load_camera_index()
    selected_cam_index = config.CAMERA_INDEX  # Default (0)
    
    if len(available_cameras) > 1:
        print("\n==========================================================")
        print(" SELECCIÓN DE CÁMARA")
        print("==========================================================")
        print("Cámaras activas encontradas en tu sistema:")
        for idx in available_cameras:
            is_saved = " [Guardada en sesión anterior]" if saved_cam_index == idx else ""
            print(f"  [{idx}] Cámara index {idx}{is_saved}")
        print("----------------------------------------------------------")
        
        # Elegir la guardada si está activa, de lo contrario la primera de la lista
        default_choice = saved_cam_index if (saved_cam_index is not None and saved_cam_index in available_cameras) else available_cameras[0]
        
        try:
            user_input = input(f"Seleccioná el índice de cámara a usar (Enter para usar {default_choice}): ").strip()
            if user_input == "":
                selected_cam_index = default_choice
            else:
                val = int(user_input)
                if val in available_cameras:
                    selected_cam_index = val
                else:
                    print(f"Índice no válido. Se usará la cámara {default_choice}.")
                    selected_cam_index = default_choice
        except ValueError:
            print(f"Entrada no numérica. Se usará la cámara {default_choice}.")
            selected_cam_index = default_choice
    elif len(available_cameras) == 1:
        selected_cam_index = available_cameras[0]
        print(f"[Main] Única cámara activa detectada: Cámara index {selected_cam_index}.")
    else:
        print(f"[Main] Advertencia: No se detectaron cámaras activas. Intentando abrir índice default ({config.CAMERA_INDEX}).")
        selected_cam_index = config.CAMERA_INDEX

    # Guardar la cámara seleccionada en la configuración
    board_detector.save_camera_index(selected_cam_index)
    
    # 2. Inicializar detector de gestos
    try:
        detector = GestureDetector(max_num_hands=1)
    except RuntimeError as e:
        print(f"\n[ERROR] No se pudo inicializar el detector de gestos: {e}", file=sys.stderr)
        sys.exit(1)
        
    # 3. Inicializar e iniciar el gestor de la cámara elegida
    cam = CameraManager(camera_index=selected_cam_index)
    try:
        cam.start()
    except RuntimeError as e:
        print(f"\n[ERROR] No se pudo inicializar la cámara con índice {selected_cam_index}: {e}", file=sys.stderr)
        detector.close()
        sys.exit(1)
        
    # --- Calibración Inicial de la Pizarra ---
    # Si no tiene una calibración previa guardada, se fuerza la calibración interactiva.
    # Si ya tiene una guardada, abre directamente el video en vivo para evitar doble ventana al inicio.
    # El usuario puede recalibrar presionando la tecla 'c' en caliente en cualquier momento.
    if not board_detector.has_calibration():
        print("[Main] No se encontró calibración previa. Iniciando asistente...")
        success = board_detector.calibrate(cam)
        if not success:
            print("[Main] Calibración inicial cancelada o fallida. El programa finalizará.")
            cam.stop()
            detector.close()
            sys.exit(1)
    else:
        print("[Main] Calibración previa cargada con éxito. Presioná 'c' en la ventana de video para recalibrar.")
        
    # --- Variables de la máquina de estados ---
    # Estados: "NORMAL", "VALIDATING", "COOLDOWN", "WAIT_FOR_RELEASE"
    state = "NORMAL"
    gesture_start_time = 0.0
    last_gesture_seen_time = 0.0
    cooldown_start_time = 0.0
    show_captured_until = 0.0
    
    # Cargar número de capturas inicial desde el historial de la sesión actual
    capture_count = len([m for m in capture_manager.metadata_list if m.get("session_id") == session_id])
    
    prev_time = time.time()
    fps_average = config.TARGET_FPS
    
    print("\n>>> Cámara, detector y calibrador listos.")
    print(">>> Mantené el pulgar arriba por 1.5s para realizar una captura.")
    print(">>> Presioná 'c' para recalibrar las esquinas de la pizarra.")
    print(">>> Presioná la tecla 'q' en la ventana de video para salir.\n")
    
    while True:
        ret, frame = cam.read()
        if not ret or frame is None:
            time.sleep(0.01)
            continue
            
        now = time.time()
        
        # 1. Detectar la mano y reconocer gestos
        hand_results = detector.process_frame(frame)
        is_thumb_up, confidence = detector.check_thumb_up(hand_results)
        
        # 2. Máquina de Estados
        if state == "COOLDOWN":
            # Verificar si finalizó el tiempo de cooldown
            elapsed_cooldown = now - cooldown_start_time
            if elapsed_cooldown >= config.COOLDOWN_DURATION_SEC:
                if is_thumb_up:
                    state = "WAIT_FOR_RELEASE"
                    print("[Estado] Cooldown terminado. Esperando que se baje el pulgar para reactivar.")
                else:
                    state = "NORMAL"
                    print("[Estado] Cooldown terminado. Volviendo a modo Normal.")
                    
        elif state == "WAIT_FOR_RELEASE":
            # Forzar a que el profesor baje el pulgar antes de permitir otra captura
            if not is_thumb_up:
                state = "NORMAL"
                print("[Estado] Gesto liberado. Volviendo a modo Normal.")
                
        elif state == "NORMAL":
            if is_thumb_up:
                state = "VALIDATING"
                gesture_start_time = now
                last_gesture_seen_time = now
                print(f"[Estado] Pulgar detectado (Confianza: {confidence:.2f}). Validando permanencia...")
                
        elif state == "VALIDATING":
            if is_thumb_up:
                last_gesture_seen_time = now
                
                elapsed_hold = now - gesture_start_time
                if elapsed_hold >= config.GESTURE_HOLD_DURATION_SEC:
                    # ¡Captura confirmada!
                    print(f"\n[Gesto Validado] Buscando el mejor fotograma de los últimos {config.BUFFER_DURATION_SEC}s...")
                    
                    # Recuperar fotogramas de los últimos 3 segundos del búfer circular
                    recent_frames = cam.get_recent_frames(config.BUFFER_DURATION_SEC)
                    
                    # Seleccionar el mejor fotograma (más nítido y sin la mano obstruyendo)
                    best_frame, sharpness = capture_manager.select_best_frame(recent_frames, detector)
                    
                    if best_frame is not None:
                        # Corregir perspectiva de la pizarra (recorte y alineación de 4 puntos)
                        warped_board = board_detector.get_board_warp(best_frame)
                        
                        # Mejorar contraste, iluminación y nitidez de la pizarra
                        enhanced_board = ImageProcessor.enhance_image(warped_board)
                        
                        # Guardar capturas en disco y JSON
                        capture_num, orig_file, board_file = capture_manager.save_capture(
                            best_frame, enhanced_board, confidence, sharpness
                        )
                        capture_count = capture_num
                        
                        # Iniciar análisis multimodal asíncrono en un hilo de fondo (no bloqueante)
                        if analyzer is not None:
                            board_path_full = os.path.join(config.CAPTURES_DIR, board_file)
                            analysis_thread = threading.Thread(
                                target=async_analysis_worker,
                                args=(capture_num, board_path_full, capture_manager, analyzer),
                                daemon=True
                            )
                            analysis_thread.start()
                    else:
                        print("[Error] No se pudieron recuperar frames del buffer circular. Guardando frame actual.")
                        capture_num, _, _ = capture_manager.save_capture(frame, frame.copy(), confidence, 0.0)
                        capture_count = capture_num
                        
                    cooldown_start_time = now
                    show_captured_until = now + 2.0  # Mostrar feedback visual durante 2 segundos
                    state = "COOLDOWN"
                    print(f"[Estado] Entrando en Cooldown de {config.COOLDOWN_DURATION_SEC}s...\n")
            else:
                # Si el gesto se pierde momentáneamente, verificamos si supera el tiempo de gracia (0.3s)
                time_since_last_seen = now - last_gesture_seen_time
                if time_since_last_seen > 0.3:
                    state = "NORMAL"
                    print("[Estado] Gesto perdido por más de 0.3s. Reiniciando validación.")
                    
        # 3. Renderizar y dibujar HUD
        display_frame = frame.copy()
        h, w, _ = display_frame.shape
        
        # Delinear la pizarra en pantalla con un marco verde
        display_frame = board_detector.draw_board_outline(display_frame)
        
        # Dibujar puntos de referencia de la mano
        display_frame = detector.draw_landmarks(display_frame, hand_results, is_thumb_up)
        
        # Calcular FPS reales
        current_time = time.time()
        time_diff = current_time - prev_time
        if time_diff > 0:
            fps_instant = 1.0 / time_diff
            fps_average = fps_average * 0.9 + fps_instant * 0.1
        prev_time = current_time
        
        # --- HUD: FPS y Título ---
        cv2.putText(display_frame, f"FPS: {fps_average:.1f}", (20, 40), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2, cv2.LINE_AA)
        cv2.putText(display_frame, "Etapa 6: Calibracion e Imagen Rectificada", (20, 70), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 200, 0), 1, cv2.LINE_AA)
        
        # --- HUD: Contador de capturas ---
        cv2.putText(display_frame, f"Capturas: {capture_count}", (w - 180, 40), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        
        # --- HUD: Estado y barra de progreso ---
        if state == "NORMAL":
            cv2.putText(display_frame, "Buscando gesto de pulgar hacia arriba...", (20, 110), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2, cv2.LINE_AA)
            
        elif state == "VALIDATING":
            elapsed_hold = now - gesture_start_time
            progress = min(elapsed_hold / config.GESTURE_HOLD_DURATION_SEC, 1.0)
            
            # Texto de estado
            cv2.putText(display_frame, f"PULGAR DETECTADO (Validando...)", (20, 110), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2, cv2.LINE_AA)
            
            # Dibujar barra de progreso
            bar_x1, bar_y1 = 50, h - 80
            bar_x2, bar_y2 = w - 50, h - 60
            cv2.rectangle(display_frame, (bar_x1, bar_y1), (bar_x2, bar_y2), (80, 80, 80), -1)
            fill_x2 = int(bar_x1 + progress * (bar_x2 - bar_x1))
            cv2.rectangle(display_frame, (bar_x1, bar_y1), (fill_x2, bar_y2), (0, 255, 0), -1)
            
            cv2.putText(display_frame, f"Progreso: {progress*100:.0f}% ({elapsed_hold:.1f}s / {config.GESTURE_HOLD_DURATION_SEC}s)", 
                        (bar_x1, bar_y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1, cv2.LINE_AA)
            
        elif state == "COOLDOWN":
            remaining = max(0.0, config.COOLDOWN_DURATION_SEC - (now - cooldown_start_time))
            cv2.putText(display_frame, f"COOLDOWN ACTIVO: {remaining:.1f}s", (20, 110), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 100, 0), 2, cv2.LINE_AA)
            
        elif state == "WAIT_FOR_RELEASE":
            cv2.putText(display_frame, "BAJE EL PULGAR PARA REACTIVAR", (20, 110), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 255), 2, cv2.LINE_AA)
            
        # --- HUD: Feedback visual de captura (Marco Verde y "Pizarra guardada") ---
        if now < show_captured_until:
            cv2.rectangle(display_frame, (0, 0), (w, h), (0, 255, 0), 15)
            cv2.putText(display_frame, "PIZARRA GUARDADA", (int(w/2) - 180, int(h/2)), 
                        cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3, cv2.LINE_AA)
            
        # Instrucción para recalibrar y salir
        cv2.putText(display_frame, "Presiona 'c' para recalibrar | 'q' para salir", (20, h - 20), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 1, cv2.LINE_AA)
        
        cv2.imshow("Captura de Pizarra - Stream en Vivo", display_frame)
        
        key = cv2.waitKey(1) & 0xFF
        if key == ord('c'):
            print("[Main] Tecla 'c' presionada. Iniciando calibración de pizarra...")
            board_detector.calibrate(cam)
        elif key == ord('q'):
            print("[Main] Tecla 'q' presionada. Cerrando sistema...")
            break
            
    cam.stop()
    detector.close()
    cv2.destroyAllWindows()
    
    # --- Generación del Reporte PDF Final ---
    print("\n==========================================================")
    print(" COMPILANDO REPORTE PDF FINAL DE LA CLASE")
    print("==========================================================")
    try:
        from pdf_generator import PDFGenerator
        pdf_gen = PDFGenerator()
        pdf_gen.generate_pdf(output_filename="resumen_clase.pdf", session_id=session_id, analyzer=analyzer)
    except Exception as e:
        print(f"[Main] Error durante la compilación del reporte PDF: {e}")
    print("==========================================================\n")
    
    print("[Main] Recursos liberados. Sistema apagado.")

if __name__ == "__main__":
    main()
