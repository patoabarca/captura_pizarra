import os
import json
from abc import ABC, abstractmethod
from typing import Dict, Any, List
import PIL.Image
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from datetime import datetime
import config

# Cargar variables de entorno desde .env
load_dotenv()

# --- Definición de la estructura de salida requerida (Pydantic Schema) ---
class BoardAnalysis(BaseModel):
    transcripcion: str = Field(
        description="Transcripción literal y estructurada del texto manuscrito de la pizarra. Conserva títulos, listas, fórmulas, relaciones entre conceptos y símbolos."
    )
    resumen: str = Field(
        description="Un resumen breve y conciso de los temas explicados en la pizarra."
    )
    partes_ilegibles: List[str] = Field(
        description="Lista de palabras, números, fórmulas o zonas de la pizarra que resulten borrosas, tapadas o ilegibles. Si todo es claro, dejar la lista vacía."
    )

# --- Interfaz Abstracta ---
class BaseBoardAnalyzer(ABC):
    """Interfaz abstracta para el analizador de contenido de la pizarra."""
    @abstractmethod
    def analyze_board(self, image_path: str) -> Dict[str, Any]:
        """
        Analiza la imagen de la pizarra y devuelve un diccionario con la estructura:
        {
            "transcripcion": str,
            "resumen": str,
            "partes_ilegibles": list
        }
        """
        pass

# --- Implementación Concreta usando Google Gemini ---
class GeminiBoardAnalyzer(BaseBoardAnalyzer):
    """Implementación del analizador de pizarra utilizando Google Gemini API."""
    def __init__(self, model_name: str = config.GEMINI_MODEL_NAME):
        self.model_name = model_name
        self.api_key = os.environ.get("GEMINI_API_KEY")
        self.client = None
        
        # Inicializar el cliente si hay clave disponible
        if self.api_key and "your_gemini_api_key_here" not in self.api_key:
            try:
                from google import genai
                # genai.Client lee automáticamente GEMINI_API_KEY de os.environ
                self.client = genai.Client()
                print(f"[GeminiBoardAnalyzer] Cliente inicializado con éxito usando el modelo '{self.model_name}'.")
            except Exception as e:
                print(f"[GeminiBoardAnalyzer] Error al inicializar el SDK de Gemini: {e}")
        else:
            print("[GeminiBoardAnalyzer] ADVERTENCIA: No se detectó una clave de API válida de Gemini en .env. "
                  "Se usará el modo simulado (mock).")

    def analyze_board(self, image_path: str) -> Dict[str, Any]:
        """
        Envía la imagen recortada de la pizarra a Gemini para obtener transcripción y resumen estructurado.
        """
        # --- Manejo de Modo Simulado (Fallback si no hay clave de API) ---
        if self.client is None:
            time_str = datetime.now().strftime("%H:%M:%S")
            return {
                "transcripcion": f"[Modo Simulado] Transcripción simulada para la pizarra en '{os.path.basename(image_path)}'. "
                                 "Configura tu GEMINI_API_KEY real en el archivo .env para ver el análisis real.",
                "resumen": "Resumen simulado: La clase explica conceptos clave sobre visión artificial y MediaPipe.",
                "partes_ilegibles": ["Ninguna (Modo Simulado activo)"]
            }
            
        if not os.path.exists(image_path):
            return {
                "transcripcion": f"Error: No se encontró la imagen '{image_path}'",
                "resumen": "Error de análisis.",
                "partes_ilegibles": ["Archivo no encontrado"]
            }
            
        try:
            # Cargar imagen en formato PIL
            img = PIL.Image.open(image_path)
            
            # Definir instrucciones para el modelo (Prompt de sistema)
            prompt = (
                "Sos un asistente académico experto. Tu tarea es analizar la imagen de la pizarra de una clase.\n"
                "1. Transcribí todo el texto manuscrito, fórmulas matemáticas, diagramas y listas. Conservá las relaciones conceptuales.\n"
                "2. Si hay flechas o relaciones, describilas con claridad en la transcripción.\n"
                "3. Escribí un resumen breve de lo expuesto en esta pizarra.\n"
                "4. Si detectás partes borrosas, ilegibles o tapadas, añádelas detalladamente en 'partes_ilegibles'.\n"
                "REGLA CRÍTICA: No inventes nada. Si la pizarra está vacía o un concepto es ambiguo, indicalo tal cual. "
                "No agregues información externa que no esté explícitamente escrita o dibujada en la pizarra."
            )
            
            from google.genai import types
            
            # Llamar a la API de Gemini con salida estructurada JSON
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=[img, prompt],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=BoardAnalysis,
                    temperature=0.1,  # Baja temperatura para evitar alucinaciones
                )
            )
            
            # Parsear respuesta JSON estructurada
            analysis_data = json.loads(response.text)
            return analysis_data
            
        except Exception as e:
            print(f"[GeminiBoardAnalyzer] Error crítico durante el análisis multimodal: {e}")
            return {
                "transcripcion": f"Error durante la transcripción: {str(e)}",
                "resumen": "Error de análisis debido a una excepción en el proveedor.",
                "partes_ilegibles": [f"Error de API: {str(e)}"]
            }
