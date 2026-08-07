import os
import json
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, KeepTogether, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
import config

class PDFGenerator:
    """
    Se encarga de compilar las capturas de pizarra, sus transcripciones,
    resúmenes e información de ilegibilidad en un reporte PDF profesional.
    """
    def __init__(self, captures_dir=config.CAPTURES_DIR, metadata_file=config.METADATA_FILE):
        self.captures_dir = captures_dir
        self.metadata_file = metadata_file

    def _get_consolidated_summary(self, metadata, analyzer):
        """
        Envía todos los resúmenes y transcripciones individuales a Gemini
        para generar un resumen final consolidado, eliminando duplicados
        pero preservando conceptos nuevos.
        """
        if not metadata:
            return "No hay capturas disponibles en esta sesión."

        # Si el analizador no está activo o está en modo simulado, hacer consolidación básica
        if analyzer is None or analyzer.client is None:
            print("[PDFGenerator] Analizador de IA no disponible para consolidar. Generando resumen básico...")
            summaries = [f"Captura #{m['numero_captura']}: {m.get('resumen', 'Sin resumen')}" for m in metadata]
            return "Resumen General Unificado (Modo Simulado):\n" + "\n".join(summaries)

        print("[PDFGenerator] Llamando a Gemini para consolidar el resumen general de la clase...")
        
        # Reunir la información de todas las capturas para contextualizar
        session_data = []
        for m in metadata:
            session_data.append(
                f"--- CAPTURA #{m['numero_captura']} ({m['hora']}) ---\n"
                f"Resumen individual: {m.get('resumen', '')}\n"
                f"Transcripción de pizarra: {m.get('transcripcion', '')}\n"
            )
        
        captures_text = "\n".join(session_data)
        
        prompt = (
            "A continuación tenés los resúmenes y transcripciones de las capturas de pizarra tomadas secuencialmente durante una clase.\n"
            "Tu tarea es generar un Resumen General Final e integrador de toda la sesión.\n"
            "REGLAS:\n"
            "1. Consolidá la información: dado que las capturas son consecutivas, gran parte del texto de la pizarra se repite de un frame a otro. Eliminá las redundancias y los conceptos repetidos.\n"
            "2. No omitas información nueva: asegurate de incorporar los nuevos conceptos, dibujos, fórmulas o temas que el profesor fue agregando a medida que avanzaba la clase.\n"
            "3. Estructura del resumen: redactalo con claridad en español utilizando viñetas y títulos si es necesario.\n"
            "4. No inventes nada: limitate estrictamente a lo que se extrae de las pizarras expuestas.\n\n"
            f"DATOS DE LA SESIÓN:\n{captures_text}"
        )
        
        try:
            from google.genai import types
            response = analyzer.client.models.generate_content(
                model=analyzer.model_name,
                contents=[prompt],
                config=types.GenerateContentConfig(
                    temperature=0.2, # Concentración y precisión
                )
            )
            return response.text.strip()
        except Exception as e:
            print(f"[PDFGenerator] Error al generar resumen general consolidado con IA: {e}")
            return "Error al generar el resumen unificado de la clase mediante la API."

    def generate_pdf(self, output_filename="resumen_clase.pdf", session_id=None, analyzer=None):
        """
        Genera el PDF final consolidando las capturas de la sesión especificada
        desde el archivo metadata.json.
        """
        # 1. Leer los metadatos globales
        if not os.path.exists(self.metadata_file):
            print(f"[PDFGenerator] Error: No se encontró el archivo de metadatos {self.metadata_file}")
            return False
            
        with open(self.metadata_file, "r", encoding="utf-8") as f:
            metadata = json.load(f)
            
        # Filtrar capturas pertenecientes a la sesión actual
        if session_id:
            metadata = [m for m in metadata if m.get("session_id") == session_id]
            if output_filename == "resumen_clase.pdf":
                output_filename = f"resumen_clase_{session_id}.pdf"
            
        if not metadata:
            print(f"[PDFGenerator] No hay datos de capturas en metadata.json para la sesión {session_id}.")
            return False
            
        # Ordenar metadatos por número de captura de forma segura
        metadata.sort(key=lambda x: x["numero_captura"])
        
        output_path = os.path.join(self.captures_dir, output_filename)
        print(f"[PDFGenerator] Iniciando compilación de PDF en: {output_path}...")
        
        # 2. Generar el resumen general consolidado
        resumen_general = self._get_consolidated_summary(metadata, analyzer)
        
        # 3. Recopilar advertencias globales de ilegibilidad
        advertencias_globales = []
        for m in metadata:
            ilegibles = m.get("partes_ilegibles", [])
            for il in ilegibles:
                if il and il.strip() and "Error" not in il and "Ninguna" not in il:
                    advertencias_globales.append(f"Captura #{m['numero_captura']}: {il}")
                    
        # 4. Crear estructura del documento PDF
        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=54, leftMargin=54, topMargin=54, bottomMargin=54
        )
        
        story = []
        
        # Estilos premium para ReportLab
        styles = getSampleStyleSheet()
        
        # Paleta de colores
        primary_color = colors.HexColor("#1A365D")   # Azul marino oscuro
        secondary_color = colors.HexColor("#2B6CB0") # Azul intermedio
        text_color = colors.HexColor("#2D3748")      # Gris oscuro para legibilidad
        warning_color = colors.HexColor("#C53030")   # Rojo oscuro de alerta
        
        title_style = ParagraphStyle(
            'DocTitle',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=24,
            leading=28,
            textColor=primary_color,
            spaceAfter=15,
            alignment=TA_CENTER
        )
        
        subtitle_style = ParagraphStyle(
            'DocSubtitle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#718096"),
            spaceAfter=30,
            alignment=TA_CENTER
        )
        
        h1_style = ParagraphStyle(
            'SectionH1',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=16,
            leading=20,
            textColor=primary_color,
            spaceBefore=15,
            spaceAfter=10,
            keepWithNext=True
        )
        
        h2_style = ParagraphStyle(
            'SectionH2',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=12,
            leading=15,
            textColor=secondary_color,
            spaceBefore=10,
            spaceAfter=5,
            keepWithNext=True
        )
        
        body_style = ParagraphStyle(
            'Body',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            leading=14,
            textColor=text_color,
            spaceAfter=8,
            alignment=TA_JUSTIFY
        )
        
        warning_style = ParagraphStyle(
            'Warning',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=9.5,
            leading=13,
            textColor=warning_color,
            spaceAfter=6
        )

        # --- PORTADA / RESUMEN GENERAL ---
        # Título principal
        fecha_clase = datetime.now().strftime("%d de %B de %Y")
        story.append(Paragraph("Resumen de Clase Automático", title_style))
        story.append(Paragraph(f"Generado el {fecha_clase} | Sistema de Captura de Pizarra", subtitle_style))
        story.append(Spacer(1, 10))
        
        # Resumen General
        story.append(Paragraph("Resumen Unificado de la Sesión", h1_style))
        # Formatear saltos de línea para ReportLab
        resumen_html = resumen_general.replace("\n", "<br/>")
        story.append(Paragraph(resumen_html, body_style))
        story.append(Spacer(1, 20))
        
        # Advertencias Globales de Contenido Ilegible
        if advertencias_globales:
            story.append(Paragraph("Advertencias de Contenido Ilegible / Obstruido", h1_style))
            warn_intro = "Durante la clase, se detectaron los siguientes elementos ambiguos, borrosos o potencialmente tapados:"
            story.append(Paragraph(warn_intro, body_style))
            for warn in advertencias_globales:
                story.append(Paragraph(f"• {warn}", warning_style))
            story.append(Spacer(1, 20))
            
        story.append(PageBreak())
        
        # --- DESGLOSE POR CAPTURA ---
        for m in metadata:
            capture_num = m["numero_captura"]
            hora_captura = m["hora"]
            board_img_name = m["archivo_pizarra"]
            board_img_path = os.path.join(self.captures_dir, board_img_name)
            
            # Encabezado de captura
            story.append(Paragraph(f"Captura #{capture_num:02d} (Registrada a las {hora_captura})", h1_style))
            
            # Dibujar imagen de la pizarra si existe
            if os.path.exists(board_img_path):
                # Redimensionamos proporcionalmente a un ancho de 450px para ReportLab
                img_flowable = Image(board_img_path, width=6.25*inch, height=3.5*inch)
                img_flowable.hAlign = 'CENTER'
                story.append(img_flowable)
                story.append(Spacer(1, 12))
            else:
                story.append(Paragraph("[Error: No se encontró el archivo de la pizarra recortada]", warning_style))
                story.append(Spacer(1, 10))
            
            # Resumen de esta pizarra
            story.append(Paragraph("Resumen de la Pizarra", h2_style))
            resumen_part_html = m.get("resumen", "No se procesó resumen para esta captura.").replace("\n", "<br/>")
            story.append(Paragraph(resumen_part_html, body_style))
            story.append(Spacer(1, 10))
            
            # Transcripción estructurada
            story.append(Paragraph("Transcripción de Contenido", h2_style))
            trans_html = m.get("transcripcion", "Sin transcripción.").replace("\n", "<br/>")
            story.append(Paragraph(trans_html, body_style))
            story.append(Spacer(1, 10))
            
            # Ilegibilidades locales
            loc_ilegibles = [il for il in m.get("partes_ilegibles", []) if il and il.strip() and "Ninguna" not in il and "Error" not in il]
            if loc_ilegibles:
                story.append(Paragraph("Advertencias locales:", warning_style))
                for il in loc_ilegibles:
                    story.append(Paragraph(f"  * {il}", warning_style))
            
            # Salto de página para la siguiente captura
            story.append(PageBreak())
            
        # 5. Generar PDF real
        try:
            # Eliminar el último salto de página innecesario
            if story and isinstance(story[-1], PageBreak):
                story.pop()
                
            doc.build(story)
            print(f"[PDFGenerator] PDF final compilado con éxito en '{output_path}'.")
            return True
        except Exception as e:
            print(f"[PDFGenerator] Error crítico al construir el documento PDF: {e}")
            return False
