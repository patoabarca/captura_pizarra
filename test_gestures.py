import cv2
import os
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

model_path = "gesture_recognizer.task"
base_options = python.BaseOptions(model_asset_path=model_path)
options = vision.GestureRecognizerOptions(
    base_options=base_options,
    num_hands=1
)
recognizer = vision.GestureRecognizer.create_from_options(options)

cap = cv2.VideoCapture(0)
print("Diagnostic mode started. Make gestures in front of the camera. Press 'q' to quit.")

while True:
    ret, frame = cap.read()
    if not ret:
        break
        
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
    
    result = recognizer.recognize(mp_image)
    
    if result and result.gestures:
        for i, hand_gestures in enumerate(result.gestures):
            for gesture in hand_gestures:
                # Print any gesture that has a score > 0.10
                if gesture.score > 0.10:
                    print(f"Hand {i}: Category: {gesture.category_name}, Score: {gesture.score:.3f}")
                    
    cv2.imshow("Diagnostics", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
recognizer.close()
