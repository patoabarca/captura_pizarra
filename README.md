# Sistema de Registro y Resumen de Clases (Captura de Pizarra)

Este sistema modular de visión artificial en Python permite a un docente registrar y resumir el contenido expuesto en una pizarra física de clase utilizando gestos manuales frente a una cámara web (sin necesidad de tocar la computadora ni emitir comandos de voz).

---

## 🚀 Características Clave

1. **Selección Inteligente de Cámara**: Detecta automáticamente las cámaras activas al iniciar y permite elegir cuál usar (útil para cámaras externas USB). Recuerda tu elección para futuras clases.
2. **Calibración Interactiva de la Pizarra**: Permite trazar las 4 esquinas de la pizarra para aplicar corrección de perspectiva homográfica (`warpPerspective`). Si la pizarra ya está configurada, el sistema arranca directo para no molestar, pudiendo recalibrarse tocando la tecla **`c`** en caliente.
3. **Reconocimiento Robusto de Gestos**: Implementa **MediaPipe 1.0.0+** (Gesture Recognizer) para detectar la pose del pulgar hacia arriba (`Thumb_Up`).
   * **Tiempo de retención de 1.5 segundos** con indicador visual en pantalla (barra de progreso HUD).
   * **Filtro de tolerancia de 0.3s** para evitar pérdidas de detección debido a oclusión temporal o ruido lumínico.
   * **Cooldown automático de 5 segundos** tras cada captura para evitar capturas repetidas accidentalmente.
   * **Bloqueo hasta liberación**: Obliga a bajar la mano antes de habilitar la siguiente captura.
4. **Desobstrucción de Mano (Búfer Circular)**: Al confirmarse el gesto, el sistema examina un búfer circular de los últimos **3.0 segundos**. Filtra los frames donde la mano u objeto del docente interfiere en la pizarra y escoge el frame más nítido (evaluado con la varianza del Laplaciano).
5. **Mejora Digital de Pizarras**: Aplica ecualización CLAHE adaptativa en el canal de luminosidad LAB y filtros bilaterales para reducir ruido blanco de fondo, aumentando drásticamente la legibilidad de textos escritos y fórmulas.
6. **Análisis Multimodal con Gemini**: Envía de forma asíncrona (en un hilo en segundo plano para no congelar la cámara en vivo) la imagen a la API de **Gemini 2.5 Flash** para transcribir literalmente el contenido y resumir la pizarra.
7. **Reporte Académico en PDF**: Compila un reporte profesional en PDF usando **ReportLab** que contiene un **Resumen General Unificado** (Gemini consolida y deduplica conceptos repetidos en capturas consecutivas), advertencias de partes ilegibles y páginas desglosadas por captura con su respectiva imagen, transcripción y resumen.

---

## 🛠️ Requisitos de Instalación

El sistema está optimizado para funcionar en **Windows** con **Python 3.13** y requiere **MediaPipe 1.0.0+**.

1. Clonar o abrir la carpeta del proyecto:
   ```powershell
   cd "c:\Users\Asus\Documents\Diplomatura IA\captura_pizarra"
   ```
2. Instalar los requisitos declarados:
   ```powershell
   pip install -r requirements.txt
   ```
3. Configurar tu clave de API de Gemini en el archivo `.env`:
   * Abre [.env](file:///c:/Users/Asus/Documents/Diplomatura%20IA/captura_pizarra/.env) en tu editor.
   * Edita la línea: `GEMINI_API_KEY="TU_CLAVE_DE_API_REAL"`
   * *Nota*: Si no se configura una clave real, el sistema funcionará en un **Modo Simulado (Mock)** seguro que permite probar la aplicación sin colapsar.

---

## ⚙️ Estructura del Proyecto

* [main.py](file:///c:/Users/Asus/Documents/Diplomatura%20IA/captura_pizarra/main.py): Lazo de control principal, máquina de estados finitos y dibujo del HUD (interfaz de usuario).
* [camera_manager.py](file:///c:/Users/Asus/Documents/Diplomatura%20IA/captura_pizarra/camera_manager.py): Hilo independiente para capturar frames de la cámara sin lag y deque para el búfer circular.
* [gesture_detector.py](file:///c:/Users/Asus/Documents/Diplomatura%20IA/captura_pizarra/gesture_detector.py): Configuración de MediaPipe, dibujado de landmarks y clasificación de poses.
* [board_detector.py](file:///c:/Users/Asus/Documents/Diplomatura%20IA/captura_pizarra/board_detector.py): Manejo de esquinas de pizarra, homografía y persistencia en `board_config.json`.
* [image_processor.py](file:///c:/Users/Asus/Documents/Diplomatura%20IA/captura_pizarra/image_processor.py): Métodos estáticos para cálculo de nitidez y realce digital (CLAHE + Bilateral).
* [capture_manager.py](file:///c:/Users/Asus/Documents/Diplomatura%20IA/captura_pizarra/capture_manager.py): Algoritmo de desobstrucción, guardado en disco y logs en `metadata.json`.
* [content_analyzer.py](file:///c:/Users/Asus/Documents/Diplomatura%20IA/captura_pizarra/content_analyzer.py): Analizador de contenido con interfaz abstracta e integración estructurada de Gemini API.
* [pdf_generator.py](file:///c:/Users/Asus/Documents/Diplomatura%20IA/captura_pizarra/pdf_generator.py): Compilación de imágenes y síntesis consolidada por IA en el documento PDF de salida.
* [config.py](file:///c:/Users/Asus/Documents/Diplomatura%20IA/captura_pizarra/config.py): Variables de entorno globales y parámetros configurables de umbrales.

---

## 📖 Instrucciones de Uso

1. **Iniciar el programa**:
   ```powershell
   python main.py
   ```
2. **Seleccionar Entrada**: Si tienes más de una cámara, introduce el número correspondiente de la lista (ej: `0` para notebook, `1` para externa USB) y dale `Enter`.
3. **Calibrar Pizarra**:
   * Si es la primera vez que se inicia, la imagen se congelará. Haz clic consecutivo en las 4 esquinas de tu pizarra en sentido horario: **Superior-Izquierda**, **Superior-Derecha**, **Inferior-Derecha**, **Inferior-Izquierda**.
   * Si ya estaba configurada, la ventana en vivo se abrirá directamente con la pizarra delineada por un **polígono verde**. Presiona **`c`** en la ventana si quieres recalibrar.
4. **Hacer Captura**:
   * Párate frente a la cámara y haz el gesto de **pulgar hacia arriba**.
   * Verás que la barra de progreso del HUD comienza a llenarse en verde. Mantené el gesto durante 1.5 segundos.
   * Una vez validado, se pintará un marco verde grueso con el texto `"PIZARRA GUARDADA"` y se entrará en cooldown de 5 segundos.
   * **¡Baja el pulgar!** El sistema no reactivará la detección hasta que no quites el gesto de la escena.
5. **Revisar Proceso**: El hilo de fondo enviará la pizarra limpia de manos a Gemini. Verás el progreso del análisis en la consola sin interferir con el feed de video.
6. **Compilar Reporte Final**: Presiona la tecla **`q`** en la ventana de video. El sistema se cerrará, liberará la cámara y compilará automáticamente las capturas y resúmenes de la clase en:
   * **`captures/resumen_clase.pdf`**

---

## ⌨️ Atajos de Teclado
* **`c`**: Recalibrar las 4 esquinas de la pizarra.
* **`q`**: Finalizar clase y generar reporte PDF.
