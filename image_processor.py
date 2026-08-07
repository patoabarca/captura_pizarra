import cv2
import numpy as np

class ImageProcessor:
    """
    Módulo encargado del procesamiento de imágenes:
    - Evaluación de nitidez (varianza del Laplaciano).
    - Mejoras de iluminación, contraste y legibilidad.
    - Transformaciones geométricas (perspectiva y recortes).
    """
    
    @staticmethod
    def calculate_sharpness(frame):
        """
        Calcula la nitidez del fotograma usando la varianza del Laplaciano.
        Un valor más alto generalmente indica una imagen más enfocada y nítida.
        """
        if frame is None:
            return 0.0
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return cv2.Laplacian(gray, cv2.CV_64F).var()

    @staticmethod
    def enhance_image(board_image):
        """
        Aplica un procesamiento moderado para mejorar la iluminación, el contraste
        y la legibilidad de la pizarra, manteniendo colores y dibujos.
        """
        if board_image is None:
            return None
            
        # 1. Corrección de contraste mediante CLAHE (Contrast Limited Adaptive Histogram Equalization)
        # Convertimos a formato LAB para mejorar la luminancia sin alterar los colores
        lab = cv2.cvtColor(board_image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        
        # Aplicar CLAHE en el canal de luminancia (L)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        cl = clahe.apply(l)
        
        # Volver a unir los canales y convertir a BGR
        limg = cv2.merge((cl, a, b))
        enhanced = cv2.cvtColor(limg, cv2.COLOR_LAB2BGR)
        
        # 2. Filtro bilateral suave para reducir el ruido en el fondo blanco de la pizarra
        # pero conservando la definición de los bordes del texto y dibujos
        enhanced = cv2.bilateralFilter(enhanced, d=5, sigmaColor=35, sigmaSpace=35)
        
        return enhanced
