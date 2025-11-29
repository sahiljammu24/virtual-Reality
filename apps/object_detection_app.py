import cv2
import cvzone
import math

class ObjectDetectionApp:
    def __init__(self, model, classNames, colors):
        self.model = model
        self.classNames = classNames
        self.colors = colors

    def run(self, img):
        results = self.model(img, stream=True)
        for r in results:
            boxes = r.boxes
            for box in boxes:
                # Bounding Box
                x1, y1, x2, y2 = box.xyxy[0]
                x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
                w, h = x2 - x1, y2 - y1
                
                # Confidence and Class Name
                conf = math.ceil((box.conf[0] * 100)) / 100
                cls = int(box.cls[0])

                if cls < len(self.classNames):
                    className = self.classNames[cls]
                    color = tuple(map(int, self.colors[cls]))

                    cvzone.cornerRect(img, (x1, y1, w, h), colorC=color)
                    cvzone.putTextRect(img, f'{className} {conf}', (max(0, x1), max(35, y1)),
                                       scale=1, thickness=2, colorT=(255,255,255), colorR=color, colorB=color)
                else:
                    color = (128, 128, 128)
                    cvzone.cornerRect(img, (x1, y1, w, h), colorC=color)
                    cvzone.putTextRect(img, f'Unknown {conf}', (max(0, x1), max(35, y1)),
                                       scale=1, thickness=2, colorT=(255,255,255), colorR=color, colorB=color)
        return img

# This instance will be created in main.py, where the model is loaded.
# object_detection_app_instance = ObjectDetectionApp(model, classNames, colors)
