import cv2
from cvzone.HandTrackingModule import HandDetector
from ultralytics import YOLO
import cvzone
import math
import serial
import time
import requests
import random
import html
import numpy as np
from apps.virtual_paint import painter
from apps.drag_app import DragApp
from apps.object_detection_app import ObjectDetectionApp
from apps.calculator_app import calculator_app_instance
from apps.quiz_app import quiz_app_instance
from apps.fruit_slicer_app import FruitSlicerApp
from apps.space_defender import SpaceDefenderApp
from apps.flappy_hand import FlappyHandApp
from apps.game_menu import GameMenuApp
import utils

# ------------------- ARDUINO CONFIGURATION -------------------
SERIAL_PORT = 'COM3'
BAUD_RATE = 9600
# -------------------------------------------------------------

# 1. Initialization
cap = cv2.VideoCapture(1)
cap.set(3, 1280)
cap.set(4, 720)

# Initialize Serial Communication
try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    print(f"Successfully connected to Arduino on {SERIAL_PORT}")
    time.sleep(2)
except serial.SerialException as e:
    print(f"Error: Could not open serial port {SERIAL_PORT}. {e}")
    print("Running without Arduino communication. Please check the port.")
    ser = None

# Initialize App Instances
drag_app_instance = DragApp(ser)
fruit_slicer_app_instance = FruitSlicerApp(utils.play_sound)
space_defender_app_instance = SpaceDefenderApp(utils.play_sound)
flappy_hand_app_instance = FlappyHandApp(utils.play_sound)
game_menu_instance = GameMenuApp(fruit_slicer_app_instance, space_defender_app_instance, flappy_hand_app_instance)


# Initialize the Hand Detector
detector = HandDetector(detectionCon=0.8, maxHands=1)
gesture_manager = utils.GestureManager(detector)

# Initialize YOLO model
try:
    model = YOLO("yolov8l.pt").to('cuda')
except Exception as e:
    print(f"CUDA not available, using CPU for YOLO model. Error: {e}")
    model = YOLO("yolov8l.pt").to('cpu')

classNames = ["person", "bicycle", "car", "motorbike", "aeroplane", "bus", "train", "truck", "boat",
              "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat",
              "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella",
              "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball", "kite", "baseball bat",
              "baseball glove", "skateboard", "surfboard", "tennis racket", "bottle", "wine glass", "cup",
              "fork", "knife", "spoon", "bowl", "banana", "apple", "sandwich", "orange", "broccoli",
              "carrot", "hot dog", "pizza", "donut", "cake", "chair", "sofa", "pottedplant", "bed",
              "diningtable", "toilet", "tvmonitor", "laptop", "mouse", "remote", "keyboard", "cell phone",
              "microwave", "oven", "toaster", "sink", "refrigerator", "book", "clock", "vase", "scissors",
              "teddy bear", "hair drier", "pen"]

# Generate a color palette for object classes
np.random.seed(42)
colors = np.random.randint(0, 255, size=(len(classNames), 3), dtype="uint8")

# Create App instances that require model data
object_detection_app = ObjectDetectionApp(model, classNames, colors)


# A class to represent an application on the home screen
class HomeApp:
    def __init__(self, name, state_name, pos, size=(250, 150)):
        self.name = name
        self.state_name = state_name
        self.pos = pos
        self.size = size

    def is_over(self, cursor):
        if not cursor: return False
        px, py = self.pos
        w, h = self.size
        cx, cy = cursor
        return px < cx < px + w and py < cy < py + h

# Define applications for the home screen
home_apps = [
    HomeApp("Switches", "drag_app", (215, 150)),
    HomeApp("Object Detection", "object_detection", (515, 150)),
    HomeApp("Calculator", "calculator", (815, 150)),
    HomeApp("AI Quiz", "quiz", (215, 330)),
    HomeApp("Games", "games", (515, 330)),
    HomeApp("Virtual Paint", "virtual_paint", (815, 330)),
]

# State variables
app_state = "home"
click_threshold = 50
can_toggle_switch = True
back_gesture_start_time = 0
BACK_GESTURE_DURATION = 1.0

# Button properties
back_button = utils.Button((940, 20), (150, 60), "Back", color=(200, 200, 200), text_color=(0, 0, 0))
quit_button = utils.Button((1110, 20), (150, 60), "Quit", color=(0, 0, 150), text_color=(255, 255, 255))

def is_cursor_over(cursor, pos, size):
    if not cursor: return False
    px, py = pos
    w, h = size
    cx, cy = cursor
    return px < cx < px + w and py < cy < py + h

def draw_home_screen(img, cursor, home_apps):
    """Draws the home screen UI."""
    # Modern Dark Overlay (Cyber/Space Theme)
    overlay = img.copy()
    # BGR: Light black (dark grey) background tint
    cv2.rectangle(overlay, (0, 0), (1280, 720), (30, 30, 30), -1) 
    img = cv2.addWeighted(overlay, 0.7, img, 0.3, 0)
    
    # Title with Shadow
    title_text = "VIRTUAL REALITY"
    # Shadow
    utils.draw_text_centered(img, title_text, cv2.FONT_HERSHEY_SIMPLEX, 3, (0, 0, 0), 4, 644, 84)
    # Main Text
    utils.draw_text_centered(img, title_text, cv2.FONT_HERSHEY_SIMPLEX, 3, (255, 255, 255), 4, 640, 80)

    BUTTON_COLOR = (60, 60, 60)
    BUTTON_HOVER_COLOR = (80, 80, 90)
    BORDER_COLOR = (120, 120, 120)
    BORDER_HOVER_COLOR = (255, 255, 0) # Cyan
    ICON_COLOR = (255, 255, 255)
    TEXT_COLOR = (220, 220, 220)

    for app in home_apps:
        ax, ay = app.pos
        aw, ah = app.size
        is_hovered = cursor and app.is_over(cursor)
        
        # Calculate dynamic size for hover effect
        scale_offset = 4 if is_hovered else 0
        
        # Draw Shadow (Offset)
        utils.draw_rounded_rectangle(img, (ax + 8, ay + 8), (ax + aw + 8, ay + ah + 8), (10, 10, 10), -1, 15)

        # Draw Main Button Body
        bg_color = BUTTON_HOVER_COLOR if is_hovered else BUTTON_COLOR
        rect_start = (ax - scale_offset, ay - scale_offset)
        rect_end = (ax + aw + scale_offset, ay + ah + scale_offset)
        
        utils.draw_rounded_rectangle(img, rect_start, rect_end, bg_color, -1, 15)
        
        # Draw Border
        b_color = BORDER_HOVER_COLOR if is_hovered else BORDER_COLOR
        utils.draw_rounded_rectangle(img, rect_start, rect_end, b_color, 2, 15)
        
        center_x, center_y = ax + aw // 2, ay + ah // 2
        icon_size = 30
        icon_y = center_y - 25

        # Draw Icons
        if app.name == "Switches":
            # Toggle Switch Icon
            sw_w, sw_h = 60, 30
            utils.draw_rounded_rectangle(img, (center_x - sw_w//2, icon_y - sw_h//2), (center_x + sw_w//2, icon_y + sw_h//2), (100, 100, 100), -1, 15)
            # Toggle circle
            cv2.circle(img, (center_x + 15, icon_y), 12, (0, 255, 0), -1)
            
        elif app.name == "Object Detection":
            # Focus Brackets
            bracket_len = 15
            off = 25
            # Top-Left
            cv2.line(img, (center_x - off, icon_y - off), (center_x - off + bracket_len, icon_y - off), ICON_COLOR, 3)
            cv2.line(img, (center_x - off, icon_y - off), (center_x - off, icon_y - off + bracket_len), ICON_COLOR, 3)
            # Top-Right
            cv2.line(img, (center_x + off, icon_y - off), (center_x + off - bracket_len, icon_y - off), ICON_COLOR, 3)
            cv2.line(img, (center_x + off, icon_y - off), (center_x + off, icon_y - off + bracket_len), ICON_COLOR, 3)
            # Bottom-Left
            cv2.line(img, (center_x - off, icon_y + off), (center_x - off + bracket_len, icon_y + off), ICON_COLOR, 3)
            cv2.line(img, (center_x - off, icon_y + off), (center_x - off, icon_y + off - bracket_len), ICON_COLOR, 3)
            # Bottom-Right
            cv2.line(img, (center_x + off, icon_y + off), (center_x + off - bracket_len, icon_y + off), ICON_COLOR, 3)
            cv2.line(img, (center_x + off, icon_y + off), (center_x + off, icon_y + off - bracket_len), ICON_COLOR, 3)
            # Eye dot
            cv2.circle(img, (center_x, icon_y), 5, ICON_COLOR, -1)

        elif app.name == "Calculator":
            # 2x2 Grid
            grid_sz = 12
            gap = 4
            for i in [-1, 1]:
                for j in [-1, 1]:
                    cx_g = center_x + i * (grid_sz // 2 + gap)
                    cy_g = icon_y + j * (grid_sz // 2 + gap)
                    cv2.rectangle(img, (int(cx_g - grid_sz//2), int(cy_g - grid_sz//2)), (int(cx_g + grid_sz//2), int(cy_g + grid_sz//2)), ICON_COLOR, -1)

        elif app.name == "AI Quiz":
            utils.draw_text_centered(img, "?", cv2.FONT_HERSHEY_SIMPLEX, 2.5, ICON_COLOR, 4, center_x, icon_y + 10)

        elif app.name == "Games":
            # D-Pad Icon
            bar_w, bar_h = 18, 50
            # Vertical
            utils.draw_rounded_rectangle(img, (center_x - bar_w//2, icon_y - bar_h//2), (center_x + bar_w//2, icon_y + bar_h//2), ICON_COLOR, -1, 5)
            # Horizontal
            utils.draw_rounded_rectangle(img, (center_x - bar_h//2, icon_y - bar_w//2), (center_x + bar_h//2, icon_y + bar_w//2), ICON_COLOR, -1, 5)
            # Center dot
            cv2.circle(img, (center_x, icon_y), 4, (50, 50, 50), -1)

        elif app.name == "Virtual Paint":
            # Palette
            cv2.ellipse(img, (center_x, icon_y + 5), (30, 20), 0, 0, 360, ICON_COLOR, -1)
            # Paint spots
            cv2.circle(img, (center_x - 12, icon_y - 2), 5, (0, 0, 255), -1)
            cv2.circle(img, (center_x + 5, icon_y - 5), 5, (0, 255, 0), -1)
            cv2.circle(img, (center_x + 15, icon_y + 10), 5, (255, 0, 0), -1)
            # Thumb hole
            cv2.circle(img, (center_x - 15, icon_y + 10), 4, (40, 20, 40), -1) # Match bg

        # App Name
        text_y = ay + ah - 30 + scale_offset
        utils.draw_text_centered(img, app.name, cv2.FONT_HERSHEY_DUPLEX, 0.9, TEXT_COLOR, 1, center_x, text_y)

    # Bottom Instruction
    if cursor:
        utils.draw_text_centered(img, "Pinch to Select", cv2.FONT_HERSHEY_PLAIN, 2, (200, 255, 200), 2, 640, 680)
    else:
        utils.draw_text_centered(img, "Raise Hand to Start", cv2.FONT_HERSHEY_PLAIN, 2, (150, 150, 200), 2, 640, 680)
        
    return img

# 2. Main Loop
while True:
    success, img = cap.read()
    if not success: continue
    
    img = cv2.flip(img, 1)
    hands, img = detector.findHands(img, flipType=False)
    
    # --- Easy Navigation Gesture (Call Me / Shaka OR Open Hand) ---
    if hands:
        hand = hands[0]
        fingers = detector.fingersUp(hand)
        # Thumb and Pinky UP ([1, 0, 0, 0, 1]) OR Open Hand ([1, 1, 1, 1, 1])
        if fingers == [1, 0, 0, 0, 1] or fingers == [1, 1, 1, 1, 1]:
            if back_gesture_start_time == 0:
                back_gesture_start_time = time.time()
            
            elapsed = time.time() - back_gesture_start_time
            progress = min(elapsed / BACK_GESTURE_DURATION, 1.0)
            
            # Visual Feedback
            cx, cy = hand['center']
            # Draw loading arc
            cv2.ellipse(img, (cx, cy), (40, 40), -90, 0, int(360 * progress), (0, 255, 255), 4)
            utils.draw_text_centered(img, "HOME", cv2.FONT_HERSHEY_PLAIN, 1.5, (255, 255, 255), 2, cx, cy - 50)
            
            if progress >= 1.0:
                app_state = "home"
                back_gesture_start_time = 0
                # Optional: Reset specific states if needed
                game_menu_instance.reset()
        else:
            back_gesture_start_time = 0
    else:
        back_gesture_start_time = 0
    # ------------------------------------------------------
    
    gesture_manager.update(img, hands)
    cursor = gesture_manager.get_cursor()
    dist_pinch = gesture_manager.dist_pinch
    
    # Check quit button
    if quit_button.is_over(cursor) and gesture_manager.is_clicking(click_threshold):
        break
            
    # App Switching Logic
    if app_state == "home":
        if gesture_manager.is_clicking(click_threshold):
            for app in home_apps:
                if app.is_over(cursor):
                    app_state = app.state_name
                    # Reset states for apps that need it
                    if app.state_name == "quiz": quiz_app_instance.get_new_question()
                    if app.state_name == "games": game_menu_instance.reset()
                    break
    else: # If in any app
        if back_button.is_over(cursor) and gesture_manager.is_clicking(click_threshold):
            app_state = "home"

    # 3. Drawing and App Logic
    if app_state == "home":
        img = draw_home_screen(img, cursor, home_apps)
    elif app_state == "drag_app":
        dist_drag = gesture_manager.dist_drag
        img = drag_app_instance.run(img, hands, cursor, dist_pinch, dist_drag, click_threshold)
    elif app_state == "object_detection":
        img = object_detection_app.run(img)
    elif app_state == "calculator":
        is_click = gesture_manager.is_clicking(click_threshold)
        img, _ = calculator_app_instance.run(img, cursor, is_click)
    elif app_state == "quiz":
        is_click = gesture_manager.is_clicking(click_threshold)
        img, _ = quiz_app_instance.run(img, cursor, is_click)
    elif app_state == "games":
        is_click = gesture_manager.is_clicking(click_threshold)
        img = game_menu_instance.run(img, hands, cursor, is_click)
    elif app_state == "virtual_paint":
        img = painter.draw(img, hands)

    # Draw Back & Quit Buttons
    if app_state != "home":
        back_button.draw(img, cursor)

    quit_button.draw(img, cursor)
    
    # Draw custom cursor
    if app_state != "virtual_paint" and (app_state != "games" or game_menu_instance.state == "menu"):
        gesture_manager.draw_cursor(img)

    # Final display
    cv2.namedWindow("Virtual Home", cv2.WND_PROP_FULLSCREEN)
    cv2.setWindowProperty("Virtual Home", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    cv2.putText(img, "Create by Sahil Jammu!", (10, 700), cv2.FONT_HERSHEY_PLAIN, 2, (0, 0, 0), 5)
    cv2.putText(img, "Create by Sahil Jammu!", (10, 700), cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 2)
    cv2.imshow("Virtual Home", img)
    if cv2.waitKey(1) & 0xFF == ord('q'): 
        break
