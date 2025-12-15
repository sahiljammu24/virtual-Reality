import html
import math
import random
import time

import cv2
import cvzone
import numpy as np
import requests
import serial
from cvzone.HandTrackingModule import HandDetector
from ultralytics import YOLO

import utils
from utils import Theme  # Import Theme
from apps.calculator_app import calculator_app_instance
from apps.drag_app import DragApp
from apps.flappy_hand import FlappyHandApp
from apps.fruit_slicer_app import FruitSlicerApp
from apps.game_menu import GameMenuApp
from apps.object_detection_app import ObjectDetectionApp
from apps.quiz_app import quiz_app_instance
from apps.space_defender import SpaceDefenderApp
from apps.virtual_paint import painter
from apps.graph_app import graph_app_instance
from apps.table_app import table_app_instance
from apps.matrix_calculator import matrix_calculator_instance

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
detector = HandDetector(detectionCon=0.8, maxHands=2)
gesture_manager = utils.GestureManager(detector)

# Initialize YOLO model
try:
    import torch

    if torch.cuda.is_available():
        print(f"CUDA is available! Using GPU: {torch.cuda.get_device_name(0)}")
        torch.backends.cudnn.benchmark = True
        device = 'cuda'
    else:
        print("CUDA not available. Using CPU.")
        device = 'cpu'

    model = YOLO("yolov8l.pt").to(device)
except Exception as e:
    print(f"Error checking CUDA or loading model: {e}. Defaulting to CPU.")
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


# Define applications to display (Name, State Name)
apps_data = [
    # ("Switches", "drag_app"),
    # ("Object Detection", "object_detection"),
    ("Calculator", "calculator"),
    ("Matrix Calc", "matrix_calc"),
    ("AI Quiz", "quiz"),
    # ("Games", "games"),
    ("Virtual Paint", "virtual_paint"),
    ("Graphing", "graph_app"),
]

# Automatically organize apps in a grid (Centered)
home_apps = []
SCREEN_W, SCREEN_H = 1280, 720
APP_W, APP_H = 250, 150
GAP_X, GAP_Y = 50, 50
COLS = 3

# Calculate total grid size
total_rows = (len(apps_data) + COLS - 1) // COLS
grid_w = COLS * APP_W + (COLS - 1) * GAP_X
grid_h = total_rows * APP_H + (total_rows - 1) * GAP_Y

# Calculate start position to center
start_x = (SCREEN_W - grid_w) // 2
start_y = (SCREEN_H - grid_h) // 2 + 80 # Offset down for title

for i, (name, state) in enumerate(apps_data):
    row = i // COLS
    col = i % COLS
    pos_x = start_x + col * (APP_W + GAP_X)
    pos_y = start_y + row * (APP_H + GAP_Y)
    home_apps.append(HomeApp(name, state, (pos_x, pos_y), (APP_W, APP_H)))

# State variables
app_state = "home"
click_threshold = 50
can_toggle_switch = True
back_gesture_start_time = 0
BACK_GESTURE_DURATION = 1.0

# Mouse State
g_mouse_pos = (0, 0)
g_mouse_click = False

# Panning State for Matrix Calc
is_panning = False
pan_start_cursor = (0, 0)
total_pan_x = 0
total_pan_y = 0


def mouse_callback(event, x, y, flags, param):
    global g_mouse_pos, g_mouse_click
    if event == cv2.EVENT_MOUSEMOVE:
        g_mouse_pos = (x, y)
    elif event == cv2.EVENT_LBUTTONDOWN:
        g_mouse_click = True
    elif event == cv2.EVENT_LBUTTONUP:
        g_mouse_click = False


# Button properties
back_button = utils.Button((20, 20), (150, 60), "Back", style="secondary")
quit_button = utils.Button((1110, 20), (150, 60), "Quit", style="danger")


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
    # Fill background with theme color
    cv2.rectangle(overlay, (0, 0), (1280, 720), Theme.BACKGROUND, -1)
    img = cv2.addWeighted(overlay, 0.85, img, 0.15, 0) # Darker overlay for better contrast

    # --- 1. Title with Glow Effect ---
    title_text = "VIRTUAL REALITY"
    center_x_title = 640
    center_y_title = 80
    
    # Glow layers (Blue/Cyan glow)
    glow_color = (255, 100, 0) # BGR: Blueish
    for thickness in range(15, 5, -3):
        alpha = (20 - thickness) / 20.0
        # We can't do real alpha blending for text easily in CV2 without another overlay, 
        # so we simulate it with thinner lines or just distinct colors.
        # Here we just draw thick lines in a darker shade behind
        utils.draw_text_centered(img, title_text, cv2.FONT_HERSHEY_SIMPLEX, 2.5, (50, 50, 50), thickness, center_x_title, center_y_title)

    # Main Title Text
    utils.draw_text_centered(img, title_text, cv2.FONT_HERSHEY_SIMPLEX, 2.5, Theme.TEXT_MAIN, 3, center_x_title, center_y_title)
    
    # Subtitle / Line
    cv2.line(img, (center_x_title - 200, center_y_title + 25), (center_x_title + 200, center_y_title + 25), Theme.PRIMARY, 2)


    # --- 2. App Grid ---
    for app in home_apps:
        ax, ay = app.pos
        aw, ah = app.size
        is_hovered = cursor and app.is_over(cursor)

        # Calculate dynamic size for hover effect
        scale_offset = 8 if is_hovered else 0
        
        # Center for the card
        cx = ax + aw // 2
        cy = ay + ah // 2

        # Draw Shadow (Offset)
        shadow_offset = 10
        utils.draw_rounded_rectangle(img, (ax + shadow_offset - scale_offset, ay + shadow_offset - scale_offset), 
                                     (ax + aw + shadow_offset + scale_offset, ay + ah + shadow_offset + scale_offset), 
                                     (15, 15, 20), -1, 15)

        # Draw Main Button Body
        bg_color = Theme.SURFACE_HOVER if is_hovered else Theme.SURFACE
        rect_start = (ax - scale_offset, ay - scale_offset)
        rect_end = (ax + aw + scale_offset, ay + ah + scale_offset)

        utils.draw_rounded_rectangle(img, rect_start, rect_end, bg_color, -1, 15)

        # Draw Border
        b_color = Theme.PRIMARY if is_hovered else Theme.BORDER
        utils.draw_rounded_rectangle(img, rect_start, rect_end, b_color, 2, 15)

        icon_size = 30
        icon_y = cy - 25
        
        icon_col = Theme.PRIMARY if is_hovered else Theme.TEXT_DIM

        # Draw Icons
        if app.name == "Switches":
            # Toggle Switch Icon
            sw_w, sw_h = 60, 30
            utils.draw_rounded_rectangle(img, (cx - sw_w // 2, icon_y - sw_h // 2),
                                         (cx + sw_w // 2, icon_y + sw_h // 2), Theme.SECONDARY, -1, 15)
            # Toggle circle
            cv2.circle(img, (cx + 15, icon_y), 12, Theme.SUCCESS, -1)

        elif app.name == "Object Detection":
            # Focus Brackets
            bracket_len = 15
            off = 25
            # Top-Left
            cv2.line(img, (cx - off, icon_y - off), (cx - off + bracket_len, icon_y - off), icon_col, 3)
            cv2.line(img, (cx - off, icon_y - off), (cx - off, icon_y - off + bracket_len), icon_col, 3)
            # Top-Right
            cv2.line(img, (cx + off, icon_y - off), (cx + off - bracket_len, icon_y - off), icon_col, 3)
            cv2.line(img, (cx + off, icon_y - off), (cx + off, icon_y - off + bracket_len), icon_col, 3)
            # Bottom-Left
            cv2.line(img, (cx - off, icon_y + off), (cx - off + bracket_len, icon_y + off), icon_col, 3)
            cv2.line(img, (cx - off, icon_y + off), (cx - off, icon_y + off - bracket_len), icon_col, 3)
            # Bottom-Right
            cv2.line(img, (cx + off, icon_y + off), (cx + off - bracket_len, icon_y + off), icon_col, 3)
            cv2.line(img, (cx + off, icon_y + off), (cx + off, icon_y + off - bracket_len), icon_col, 3)
            # Eye dot
            cv2.circle(img, (cx, icon_y), 5, icon_col, -1)

        elif app.name == "Calculator":
            # Calculator Keypad Icon
            kp_w, kp_h = 40, 50
            utils.draw_rounded_rectangle(img, (cx - kp_w//2, icon_y - kp_h//2), (cx + kp_w//2, icon_y + kp_h//2), icon_col, 1, 5)
            # Keys
            for r in range(3):
                for c in range(2):
                    kx = cx - 10 + c * 20
                    ky = icon_y - 10 + r * 15
                    cv2.rectangle(img, (kx - 5, ky - 3), (kx + 5, ky + 3), icon_col, -1)

        elif app.name == "Matrix Calc":
             # Bracket Left
             cv2.line(img, (cx - 25, icon_y - 20), (cx - 35, icon_y - 20), icon_col, 2) # Top
             cv2.line(img, (cx - 35, icon_y - 20), (cx - 35, icon_y + 20), icon_col, 2) # Side
             cv2.line(img, (cx - 25, icon_y + 20), (cx - 35, icon_y + 20), icon_col, 2) # Bottom
             
             # Bracket Right
             cv2.line(img, (cx + 25, icon_y - 20), (cx + 35, icon_y - 20), icon_col, 2) 
             cv2.line(img, (cx + 35, icon_y - 20), (cx + 35, icon_y + 20), icon_col, 2) 
             cv2.line(img, (cx + 25, icon_y + 20), (cx + 35, icon_y + 20), icon_col, 2)

             # Dots (Rows/Cols)
             for i in [-10, 10]:
                 for j in [-10, 10]:
                     cv2.circle(img, (cx + i, icon_y + j), 3, icon_col, -1)

        elif app.name == "AI Quiz":
            utils.draw_text_centered(img, "?", cv2.FONT_HERSHEY_SIMPLEX, 2.5, icon_col, 4, cx, icon_y + 10)

        elif app.name == "Games":
            # D-Pad Icon
            bar_w, bar_h = 18, 50
            # Vertical
            utils.draw_rounded_rectangle(img, (cx - bar_w // 2, icon_y - bar_h // 2),
                                         (cx + bar_w // 2, icon_y + bar_h // 2), icon_col, -1, 5)
            # Horizontal
            utils.draw_rounded_rectangle(img, (cx - bar_h // 2, icon_y - bar_w // 2),
                                         (cx + bar_h // 2, icon_y + bar_w // 2), icon_col, -1, 5)
            # Center dot
            cv2.circle(img, (cx, icon_y), 4, Theme.BACKGROUND, -1)

        elif app.name == "Virtual Paint":
            # Brush Icon
            cv2.line(img, (cx - 15, icon_y + 15), (cx + 10, icon_y - 10), icon_col, 6) # Handle
            cv2.circle(img, (cx + 15, icon_y - 15), 8, (0, 100, 255), -1) # Tip color
            cv2.circle(img, (cx + 15, icon_y - 15), 8, icon_col, 2) # Tip outline

        elif app.name == "Graphing":
            # Draw Sine Wave Icon
            start_x_g = cx - 20
            end_x_g = cx + 20
            points = []
            for ix in range(start_x_g, end_x_g):
                norm_x = (ix - cx) / 10.0
                iy = int(icon_y - math.sin(norm_x) * 15)
                points.append((ix, iy))
            
            for i in range(len(points) - 1):
                cv2.line(img, points[i], points[i+1], icon_col, 2)
                
            # Axes
            cv2.line(img, (cx - 20, icon_y), (cx + 20, icon_y), Theme.SECONDARY, 1)
            cv2.line(img, (cx, icon_y - 15), (cx, icon_y + 15), Theme.SECONDARY, 1)

        # App Name
        text_y = ay + ah - 35 + scale_offset
        utils.draw_text_centered(img, app.name, cv2.FONT_HERSHEY_DUPLEX, 0.8, Theme.TEXT_MAIN, 1, cx, text_y)

    # --- 3. Bottom Bar & Footer ---
    # Footer Background Bar
    footer_h = 40
    overlay_footer = img.copy()
    cv2.rectangle(overlay_footer, (0, 720 - footer_h), (1280, 720), (10, 10, 10), -1)
    img = cv2.addWeighted(overlay_footer, 0.6, img, 0.4, 0)
    
    # Footer Text
    utils.draw_text_centered(img, "Created by Sahil Jammu", cv2.FONT_HERSHEY_PLAIN, 1.2, (150, 150, 150), 1, 640, 720 - footer_h // 2)

    # --- 4. Pulsing Instruction Text ---
    # Pulse alpha using sine wave
    pulse = (math.sin(time.time() * 8) + 1) / 2 # 0.0 to 1.0
    
    # Interpolate color (DIM -> SUCCESS)
    c1 = Theme.TEXT_DIM
    c2 = Theme.SUCCESS
    
    # Simple linear interpolation for color
    r = int(c1[0] * (1 - pulse) + c2[0] * pulse)
    g = int(c1[1] * (1 - pulse) + c2[1] * pulse)
    b = int(c1[2] * (1 - pulse) + c2[2] * pulse)
    pulse_color = (r, g, b)

    if cursor:
        utils.draw_text_centered(img, "Pinch to Select", cv2.FONT_HERSHEY_SIMPLEX, 1.0, pulse_color, 2, 640, 660)
    else:
        utils.draw_text_centered(img, "Raise Hand to Start", cv2.FONT_HERSHEY_SIMPLEX, 1.0, pulse_color, 2, 640, 660)

    return img


# Initialize Window
cv2.namedWindow("Virtual Home", cv2.WND_PROP_FULLSCREEN)
cv2.setWindowProperty("Virtual Home", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
cv2.setMouseCallback("Virtual Home", mouse_callback)

# 2. Main Loop
while True:
    success, img = cap.read()
    if not success: continue

    img = cv2.flip(img, 1)
    hands, img = detector.findHands(img, flipType=False)

    # --- Easy Navigation Gesture (Thumb Closed, 4 Fingers Open) ---
    home_gesture_active = False
    home_gesture_progress = 0
    home_hand_center = (0, 0)

    if hands:
        hand = hands[0]
        fingers = detector.fingersUp(hand)

        if fingers == [0, 1, 0, 0, 1]:
            if back_gesture_start_time == 0:
                back_gesture_start_time = time.time()

            elapsed = time.time() - back_gesture_start_time
            progress = min(elapsed / BACK_GESTURE_DURATION, 1.0)
            
            # Store state for drawing later
            home_gesture_active = True
            home_gesture_progress = progress
            home_hand_center = hand['center']

            if progress >= 1.0:
                app_state = "home"
                back_gesture_start_time = 0
                # Reset specific states if needed
                game_menu_instance.reset()
        else:
            back_gesture_start_time = 0
    else:
        back_gesture_start_time = 0
    # ------------------------------------------------------

    gesture_manager.update(img, hands)
    cursor = gesture_manager.get_cursor()
    dist_pinch = gesture_manager.primary_dist_pinch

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
                    if app.state_name == "games": game_menu_instance.reset()
                    break
    else:  # If in any app
        if back_button.is_over(cursor) and gesture_manager.is_clicking(click_threshold):
            app_state = "home"

    # 3. Drawing and App Logic
    if app_state == "home":
        img = draw_home_screen(img, cursor, home_apps)
    elif app_state == "drag_app":
        dist_drag = gesture_manager.primary_dist_drag
        img = drag_app_instance.run(img, hands, cursor, dist_pinch, dist_drag, click_threshold)
    elif app_state == "object_detection":
        img = object_detection_app.run(img)
    elif app_state == "calculator":
        is_click = gesture_manager.is_clicking(click_threshold)
        is_hand_held = gesture_manager.is_pinched(click_threshold)
        img, action = calculator_app_instance.run(img, cursor, is_click, mouse_pos=g_mouse_pos, mouse_click=g_mouse_click,
                                             is_hand_held=is_hand_held)
        if action == "graph_app":
            app_state = "graph_app"
            # Transfer equation to graph app
            eq_to_graph = calculator_app_instance.equation
            if not eq_to_graph:
                eq_to_graph = calculator_app_instance.result
            graph_app_instance.set_equation(eq_to_graph)
        
        elif action == "table_app":
            # Calculate first if needed
            calculator_app_instance.evaluate_expression()
            res = calculator_app_instance.result
            
            # Check for errors
            error_msgs = ["Error", "Infinity", "Div by Zero", "Invalid Format", "Unknown Func", "Too Large", "Math Error", "Empty Args", "True", "False", "Int Req"]
            if res and res not in error_msgs:
                table_app_instance.set_number(res)
                app_state = "table_app"
            
    elif app_state == "matrix_calc":
        is_click = gesture_manager.is_clicking(click_threshold)
        is_hand_held = gesture_manager.is_pinched(click_threshold)

        img, _ = matrix_calculator_instance.run(img, cursor, is_click, mouse_pos=g_mouse_pos, mouse_click=g_mouse_click,
                                                is_hand_held=is_hand_held)

        
        
    elif app_state == "quiz":
        is_click = gesture_manager.is_clicking(click_threshold)
        img, _ = quiz_app_instance.run(img, cursor, is_click)
    elif app_state == "games":
        is_click = gesture_manager.is_clicking(click_threshold)
        img = game_menu_instance.run(img, hands, cursor, is_click)
    elif app_state == "virtual_paint":
        img = painter.draw(img, hands)
    elif app_state == "graph_app":
        is_click = gesture_manager.is_clicking(click_threshold)
        is_pinched = gesture_manager.is_pinched(click_threshold)
        img = graph_app_instance.run(img, cursor, is_click, is_pinched, hands)
    elif app_state == "table_app":
        is_click = gesture_manager.is_clicking(click_threshold)
        is_pinched = gesture_manager.is_pinched(click_threshold)
        img, action = table_app_instance.run(img, cursor, is_click, is_pinched)
        
        if action == "back_to_calc":
            app_state = "calculator"

    # Draw Back & Quit Buttons
    if app_state not in ["home", "games", "table_app"]:
        back_button.draw(img, cursor)

    if app_state != "graph_app" and app_state != "table_app":
        quit_button.draw(img, cursor)

    # Draw Home Gesture Feedback (After App, Before Cursor)
    if home_gesture_active:
        cx, cy = home_hand_center
        # Draw loading arc
        cv2.ellipse(img, (cx, cy), (40, 40), -90, 0, int(360 * home_gesture_progress), Theme.PRIMARY, 4)
        utils.draw_text_centered(img, "HOME", cv2.FONT_HERSHEY_PLAIN, 1.5, Theme.TEXT_MAIN, 2, cx, cy - 50)

    # Draw custom cursor
    if app_state != "virtual_paint" and (app_state != "games" or game_menu_instance.state == "menu"):
        gesture_manager.draw_cursor(img)

    # Final display
    cv2.namedWindow("Virtual Home", cv2.WND_PROP_FULLSCREEN)
    cv2.setWindowProperty("Virtual Home", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    cv2.imshow("Virtual Home", img)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break
