import cv2
import numpy as np
import time
import os
import mediapipe as mp
import utils
from utils import Theme

class VirtualPainter:
    def __init__(self):
        print("Virtual Painter Initialized...")
        # Drawing Canvas
        self.draw_canvas = np.zeros((720, 1280, 3), np.uint8)
        
        # Colors (BGR format) - Aligned with theme where appropriate
        self.WHITE = (255, 255, 255)
        self.RED = (0, 0, 255)
        self.GREEN = (0, 255, 0)
        self.BLUE = (255, 0, 0)
        self.YELLOW = (0, 255, 255)
        self.PURPLE = (255, 0, 255)
        self.ORANGE = (0, 165, 255)
        self.CYAN = (255, 255, 0)
        self.PINK = (147, 20, 255) # A distinct pink, might not be in theme
        self.ERASER_COLOR = Theme.BACKGROUND # Eraser color matches the background

        # UI Elements and state variables
        self.brush_colors = [self.RED, self.GREEN, self.BLUE, self.YELLOW, self.ORANGE, self.PURPLE, self.CYAN, self.PINK, self.WHITE] 
        self.brush_thickness = 10
        self.eraser_thickness = 50
        self.current_color = self.RED # Default drawing color
        self.is_erasing = False

        self.xp, self.yp = 0, 0 # Previous x, y coordinates for drawing
        
        # --- New Features State ---
        self.undo_stack = []
        self.shape_modes = ["Free", "Line", "Rect", "Circle", "Triangle"]
        self.current_shape_mode = "Free"
        self.shape_start_point = None
        self.was_drawing = False

        # --- Polished UI Positions ---
        self.color_rect_size = 50 # Diameter for circles
        self.color_padding = 10
        self.ui_y_offset = 20
        self.color_y_start = 100

        total_colors_width = len(self.brush_colors) * (self.color_rect_size + self.color_padding) - self.color_padding
        self.color_x_start = 1280 - total_colors_width - self.color_padding # Right align

        # Updated Button Layout (Width 130, Gap 10)
        self.button_width = 130
        self.button_height = 60
        self.button_gap = 15 # Gap between buttons

        # Calculate starting X for buttons to be centered-leftish
        total_button_width = 5 * self.button_width + 4 * self.button_gap
        button_start_x = (1280 - total_button_width) // 2 - 250 # Adjust to be left of center for more balance
        
        self.clear_button_pos = (button_start_x, self.ui_y_offset)
        self.undo_button_pos = (button_start_x + self.button_width + self.button_gap, self.ui_y_offset)
        self.save_button_pos = (button_start_x + 2 * (self.button_width + self.button_gap), self.ui_y_offset)
        self.eraser_button_pos = (button_start_x + 3 * (self.button_width + self.button_gap), self.ui_y_offset)
        self.shape_button_pos = (button_start_x + 4 * (self.button_width + self.button_gap), self.ui_y_offset)
        
        # Helper for hit testing
        self.buttons = {
            "clear": self.clear_button_pos,
            "undo": self.undo_button_pos,
            "save": self.save_button_pos,
            "eraser": self.eraser_button_pos,
            "shape": self.shape_button_pos
        }
        
        # --- Interaction State (Restored) ---
        self.last_click_time = 0
        self.debounce_delay = 0.3 # seconds
        self.hover_start_time = 0
        self.dwell_time = 0.5  # seconds to dwell for a click
        self.last_hovered_item = None
        self.mib_start_time = 0 # Timer for mib gesture
        self.mib_triggered = False

    def _get_finger_up_status(self, hand_landmarks, hand_type):
        """
        Determines which fingers are up.
        hand_landmarks: The landmarks list from cvzone's HandDetector.
        hand_type: "Left" or "Right"
        """
        finger_up = []
        # Thumb
        if hand_type == "Right":
            if hand_landmarks[4][0] > hand_landmarks[3][0]:
                finger_up.append(1)
            else:
                finger_up.append(0)
        else: # Left hand
            if hand_landmarks[4][0] < hand_landmarks[3][0]:
                finger_up.append(1)
            else:
                finger_up.append(0)

        # 4 Fingers
        tip_ids = [8, 12, 16, 20]
        for tip_id in tip_ids:
            if hand_landmarks[tip_id][1] < hand_landmarks[tip_id - 2][1]:
                finger_up.append(1)
            else:
                finger_up.append(0)
        return finger_up

    def draw(self, img, hands):
        # --- GESTURE DETECTION (from previous steps) ---
        if hands:
            hand1 = hands[0]
            lmList = hand1["lmList"]
            hand_type = hand1["type"]
            
            # Raw Coordinates
            raw_x_index_tip, raw_y_index_tip = lmList[8][0:2] # Index Tip
            raw_x_thumb_tip, raw_y_thumb_tip = lmList[4][0:2] # Thumb Tip

            # Cursor Smoothing (Simple Moving Average)
            # Initialize if not set
            if not hasattr(self, 'smooth_x'): self.smooth_x, self.smooth_y = raw_x_index_tip, raw_y_index_tip
            
            alpha = 0.5 # Smoothing factor (0.0 - 1.0, lower is smoother but more lag)
            
            x2, y2 = lmList[12][0:2] # Middle Tip (for triggering, no smoothing needed)
            xt, yt = lmList[4][0:2] # Thumb (original for other calculations like sizing)

            fingers = self._get_finger_up_status(lmList, hand_type)
            current_time = time.time()

            # Calculate midpoint between thumb and index finger when pointing
            if fingers == [0, 1, 0, 0, 0]: # is_pointing
                raw_x_cursor = raw_x_index_tip
                raw_y_cursor = raw_y_index_tip
            else:
                raw_x_cursor = raw_x_index_tip
                raw_y_cursor = raw_y_index_tip

            self.smooth_x = int(self.smooth_x * (1 - alpha) + raw_x_cursor * alpha)
            self.smooth_y = int(self.smooth_y * (1 - alpha) + raw_y_cursor * alpha)
            
            x1, y1 = self.smooth_x, self.smooth_y

            # --- Gesture Definitions ---
            is_pointing = fingers == [0, 1, 0, 0, 0]
            is_drawing = fingers == [0, 1, 1, 0, 0]
            is_sizing = fingers == [1, 1, 0, 0, 0]
            is_clearing = fingers == [0, 1, 0, 0, 1]
            mib = fingers == [0,0,1,0,0]

            if not mib:
                self.mib_start_time = 0
                self.mib_triggered = False

            # --- INTERACTION LOGIC ---
            # Check for end of stroke (Transition from Drawing to anything else)
            if self.was_drawing and not is_drawing:
                self.was_drawing = False
                if self.current_shape_mode != "Free" and self.shape_start_point:
                     sx, sy = self.shape_start_point
                     ex, ey = self.xp, self.yp # Last known drawing position
                     thickness = self.eraser_thickness if self.is_erasing else self.brush_thickness
                     draw_color = self.BLACK if self.is_erasing else self.current_color
                     
                     if self.current_shape_mode == "Rect":
                         cv2.rectangle(self.draw_canvas, (sx, sy), (ex, ey), draw_color, thickness)
                     elif self.current_shape_mode == "Circle":
                         radius = int(np.hypot(ex - sx, ey - sy))
                         cv2.circle(self.draw_canvas, (sx, sy), radius, draw_color, thickness)
                     elif self.current_shape_mode == "Line":
                         cv2.line(self.draw_canvas, (sx, sy), (ex, ey), draw_color, thickness)
                     elif self.current_shape_mode == "Triangle":
                         pts = np.array([[(sx+ex)//2, sy], [sx, ey], [ex, ey]], np.int32)
                         cv2.polylines(self.draw_canvas, [pts], True, draw_color, thickness)

            if is_sizing:
                self.xp, self.yp = 0, 0
                self.last_hovered_item = None
                length_ti = np.hypot(x1 - xt, y1 - yt)
                # Map length to brush/eraser thickness
                self.brush_thickness = int(np.interp(length_ti, [30, 250], [5, 50]))
                self.eraser_thickness = int(np.interp(length_ti, [30, 250], [20, 150]))

                # --- VISUALIZE BRUSH SIZE ---
                thickness = self.eraser_thickness if self.is_erasing else self.brush_thickness
                size_visualization_color = Theme.TEXT_MAIN if self.is_erasing else self.current_color # White for eraser

                if self.is_erasing:
                    cv2.circle(img, (xt, yt), thickness // 2, size_visualization_color, 3)
                else:
                    cv2.circle(img, (xt, yt), thickness // 2, size_visualization_color, cv2.FILLED)

                utils.draw_text_centered(img, str(thickness), cv2.FONT_HERSHEY_SIMPLEX, 1, Theme.TEXT_MAIN, 2, xt, yt - thickness // 2 - 10)

            elif mib:
                if self.mib_start_time == 0:
                    self.mib_start_time = time.time()

                if time.time() - self.mib_start_time < 1.0:
                    utils.draw_text_centered(img, "what the fu*k!...", cv2.FONT_HERSHEY_SIMPLEX, 1.5, Theme.WARNING, 2, 640, 360)
                elif not self.mib_triggered:
                    import webbrowser
                    webbrowser.open("https://www.youtube.com/watch?v=AjezlmZs3aw&rco=1")
                    self.mib_triggered = True

            elif is_clearing:
                self.undo_stack.append(self.draw_canvas.copy())
                self.draw_canvas = np.zeros((720, 1280, 3), np.uint8)
                utils.draw_text_centered(img, "Canvas Cleared!", cv2.FONT_HERSHEY_SIMPLEX, 1.5, Theme.DANGER, 2, 640, 360)

            elif is_pointing:
                self.xp, self.yp = 0, 0

                # --- VISUALIZE BRUSH SIZE (POINTER) ---
                thickness = self.eraser_thickness if self.is_erasing else self.brush_thickness
                cursor_color = Theme.TEXT_MAIN if self.is_erasing else self.current_color # White for eraser

                if self.is_erasing:
                     cv2.circle(img, (x1, y1), thickness // 2, cursor_color, 3)
                else:
                     cv2.circle(img, (x1, y1), thickness // 2, cursor_color, cv2.FILLED)
                     cv2.circle(img, (x1, y1), thickness // 2, Theme.BORDER_ACTIVE, 2)

                utils.draw_text_centered(img, str(thickness), cv2.FONT_HERSHEY_SIMPLEX, 1, Theme.TEXT_MAIN, 2, x1, y1 - thickness // 2 - 10)


                current_hovered_item = None

                # Colors (now circles)
                radius = self.color_rect_size // 2
                for i, color in enumerate(self.brush_colors):
                    cx = self.color_x_start + i * (2 * radius + self.color_padding) + radius
                    cy = self.color_y_start + radius
                    if np.hypot(x1 - cx, y1 - cy) < radius:
                        current_hovered_item = ("color", color)
                        break

                if not current_hovered_item:
                    # Check Buttons (New Generic Logic)
                    for name, pos in self.buttons.items():
                        if pos[0] < x1 < pos[0] + self.button_width and pos[1] < y1 < pos[1] + self.button_height:
                            current_hovered_item = (name,)
                            break

                if current_hovered_item != self.last_hovered_item:
                    self.hover_start_time = current_time
                self.last_hovered_item = current_hovered_item

                if self.last_hovered_item is not None and (current_time - self.hover_start_time > self.dwell_time):
                    item_type = self.last_hovered_item[0]

                    if item_type == "color":
                        self.is_erasing = False
                        self.current_color = self.last_hovered_item[1]
                    elif item_type == "eraser":
                        self.is_erasing = True
                        self.current_shape_mode = "Free" # Reset to Freehand when eraser is selected
                    elif item_type == "clear":
                        self.undo_stack.append(self.draw_canvas.copy())
                        self.draw_canvas = np.zeros((720, 1280, 3), np.uint8)
                        utils.draw_text_centered(img, "Canvas Cleared!", cv2.FONT_HERSHEY_SIMPLEX, 1.5, Theme.DANGER, 2, 640, 360)
                    elif item_type == "save":
                        timestamp = time.strftime("%Y%m%d-%H%M%S")
                        filename = f"virtual_paint_artwork_{timestamp}.png"
                        cv2.imwrite(filename, self.draw_canvas)
                        utils.draw_text_centered(img, "Artwork Saved!", cv2.FONT_HERSHEY_SIMPLEX, 1.5, Theme.SUCCESS, 2, 640, 360)
                    elif item_type == "undo":
                        if self.undo_stack:
                            self.draw_canvas = self.undo_stack.pop()
                    elif item_type == "shape":
                        self.is_erasing = False # Exit eraser mode when changing shape
                        idx = self.shape_modes.index(self.current_shape_mode)
                        self.current_shape_mode = self.shape_modes[(idx + 1) % len(self.shape_modes)]
                        # When changing shape modes:
                        # 2. Set a default thinner brush for shapes
                        self.brush_thickness = 3

                    self.last_hovered_item = None
            elif is_drawing:
                self.last_hovered_item = None
                cx, cy = x1, y1 # Use smoothed index tip for drawing to match pointing

                # Start of Stroke
                if not self.was_drawing:
                    self.undo_stack.append(self.draw_canvas.copy())
                    if len(self.undo_stack) > 10: self.undo_stack.pop(0)
                    self.shape_start_point = (cx, cy)
                    if self.current_shape_mode == "Free":
                        self.xp, self.yp = cx, cy

                self.was_drawing = True

                thickness = self.eraser_thickness if self.is_erasing else self.brush_thickness
                draw_color = self.ERASER_COLOR if self.is_erasing else self.current_color

                # --- VISUALIZE BRUSH SIZE (DRAWING) ---
                if self.is_erasing:
                    cv2.circle(img, (cx, cy), thickness // 2, Theme.TEXT_MAIN, 3)
                else:
                    cv2.circle(img, (cx, cy), thickness // 2, draw_color, cv2.FILLED)

                # Drawing Logic
                if self.current_shape_mode == "Free":
                    if self.xp == 0 and self.yp == 0: self.xp, self.yp = cx, cy
                    cv2.line(self.draw_canvas, (self.xp, self.yp), (cx, cy), draw_color, thickness)
                elif self.current_shape_mode == "Rect":
                    # Draw Preview on img
                    sx, sy = self.shape_start_point
                    cv2.rectangle(img, (sx, sy), (cx, cy), draw_color, thickness)
                elif self.current_shape_mode == "Circle":
                    # Draw Preview on img
                    sx, sy = self.shape_start_point
                    radius = int(np.hypot(cx - sx, cy - sy))
                    cv2.circle(img, (sx, sy), radius, draw_color, thickness)
                elif self.current_shape_mode == "Line":
                    sx, sy = self.shape_start_point
                    cv2.line(img, (sx, sy), (cx, cy), draw_color, thickness)
                elif self.current_shape_mode == "Triangle":
                    sx, sy = self.shape_start_point
                    pts = np.array([[(sx+cx)//2, sy], [sx, cy], [cx, cy]], np.int32)
                    cv2.polylines(img, [pts], True, draw_color, thickness)
                
                self.xp, self.yp = cx, cy
            else:
                self.xp, self.yp = 0, 0
                self.last_hovered_item = None
        else: # No hands detected
            self.last_hovered_item = None

        # --- UI DRAWING (Polished Version) ---
        dwell_progress = 0  
        if self.last_hovered_item is not None:
            dwell_progress = min((time.time() - self.hover_start_time) / self.dwell_time, 1.0)

        # Draw Color Swatches (Circles)
        radius = self.color_rect_size // 2
        for i, color in enumerate(self.brush_colors):
            cx = self.color_x_start + i * (2 * radius + self.color_padding) + radius
            cy = self.color_y_start + radius

            # Draw swatch
            cv2.circle(img, (cx, cy), radius, color, cv2.FILLED)
            border_thickness = 3 if self.current_color == color and not self.is_erasing else 2
            border_color = Theme.PRIMARY if self.current_color == color and not self.is_erasing else Theme.BORDER
            cv2.circle(img, (cx, cy), radius, border_color, border_thickness)

            # Dwell indicator
            if self.last_hovered_item and self.last_hovered_item[0] == "color" and self.last_hovered_item[1] == color and not (self.current_color == color and not self.is_erasing):
                end_angle = -90 + (360 * dwell_progress)
                cv2.ellipse(img, (cx, cy), (radius+5, radius+5), -90, 0, end_angle, Theme.PRIMARY, 4)

        # Draw Buttons (Rounded Rectangles with Icons)
        btn_radius = 15
        for name, pos in self.buttons.items():
            x, y = pos
            w, h = self.button_width, self.button_height
            
            # Background Color
            bg_color = Theme.SURFACE
            if name == "eraser" and self.is_erasing:
                bg_color = Theme.DANGER # Active Eraser
            elif self.last_hovered_item and self.last_hovered_item[0] == name:
                 bg_color = Theme.SURFACE_HOVER

            utils.draw_rounded_rectangle(img, (x, y), (x + w, y + h), bg_color, -1, btn_radius)
            border_color = Theme.PRIMARY if self.last_hovered_item and self.last_hovered_item[0] == name else Theme.BORDER
            utils.draw_rounded_rectangle(img, (x, y), (x + w, y + h), border_color, 2, btn_radius)
            
            # Text Label
            label = name.capitalize()
            if name == "shape":
                label = self.current_shape_mode
                if self.is_erasing:
                    label = "Free" # Show 'Free' if eraser is active
            
            text_color = Theme.TEXT_MAIN
            if name == "eraser" and self.is_erasing:
                text_color = Theme.WHITE # White text for active danger button

            utils.draw_text_centered(img, label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, text_color, 2, x + 45, y + 38)

            # Icons
            ix, iy = x + 10, y + 15 # Icon Start Position
            icon_color = Theme.TEXT_MAIN
            if name == "eraser" and self.is_erasing:
                icon_color = Theme.WHITE

            if name == "clear":
                # Trash can icon
                cv2.rectangle(img, (ix, iy), (ix+20, iy+25), icon_color, 2)
                cv2.line(img, (ix, iy-5), (ix+20, iy-5), icon_color, 2)
                cv2.line(img, (ix+10, iy-5), (ix+10, iy-10), icon_color, 2)
            elif name == "save":
                # Floppy disk icon
                cv2.rectangle(img, (ix, iy), (ix+25, iy+25), icon_color, -1)
                cv2.rectangle(img, (ix+5, iy+15), (ix+20, iy+25), Theme.SURFACE, -1) # Use Theme.SURFACE for inner rectangle
                cv2.rectangle(img, (ix, iy), (ix+25, iy+10), Theme.SURFACE, -1) # Use Theme.SURFACE for inner rectangle
            elif name == "eraser":
                # Eraser icon
                cv2.rectangle(img, (ix, iy), (ix+25, iy+15), icon_color, -1)
                cv2.line(img, (ix, iy+15), (ix+30, iy), icon_color, 2)
            elif name == "undo":
                # Undo Arrow
                cv2.ellipse(img, (ix+15, iy+15), (10, 10), 0, 0, 180, icon_color, 2)
                cv2.line(img, (ix+5, iy+15), (ix+5, iy+25), icon_color, 2)
                cv2.line(img, (ix+5, iy+15), (ix-2, iy+18), icon_color, 2) # Arrowhead
            elif name == "shape":
                # Shape Mode Icon
                if self.current_shape_mode == "Free":
                    pts = np.array([[ix, iy+20], [ix+10, iy], [ix+20, iy+20], [ix+30, iy]], np.int32)
                    cv2.polylines(img, [pts], False, icon_color, 2)
                elif self.current_shape_mode == "Rect":
                    cv2.rectangle(img, (ix, iy+5), (ix+25, iy+25), icon_color, 2)
                elif self.current_shape_mode == "Circle":
                    cv2.circle(img, (ix+12, iy+15), 10, icon_color, 2)
                elif self.current_shape_mode == "Line":
                    cv2.line(img, (ix, iy+25), (ix+25, iy+5), icon_color, 2)
                elif self.current_shape_mode == "Triangle":
                    pts = np.array([[ix+12, iy], [ix, iy+25], [ix+25, iy+25]], np.int32)
                    cv2.polylines(img, [pts], True, icon_color, 2)

        # Dwell indicators for buttons
        if self.last_hovered_item and self.last_hovered_item[0] in self.buttons:
            name = self.last_hovered_item[0]
            pos = self.buttons[name]
            size = (self.button_width, self.button_height)
            draw_anim = True
            
            if name == "eraser" and self.is_erasing: 
                draw_anim = False

            if draw_anim: 
                progress_width = int(size[0] * dwell_progress)
                if progress_width > 0:
                     utils.draw_rounded_rectangle(img, (pos[0], pos[1]+size[1]-10), (pos[0]+progress_width, pos[1]+size[1]), Theme.PRIMARY, -1, 5)

        # Combine canvas and camera feed
        img_gray = cv2.cvtColor(self.draw_canvas, cv2.COLOR_BGR2GRAY)
        _, img_inv = cv2.threshold(img_gray, 50, 255, cv2.THRESH_BINARY_INV)
        img_inv = cv2.cvtColor(img_inv, cv2.COLOR_GRAY2BGR)
        img = cv2.bitwise_and(img, img_inv)
        img = cv2.bitwise_or(img, self.draw_canvas)

        return img

# Create an instance of the painter to be imported by main.py
painter = VirtualPainter()