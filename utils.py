import cv2
import numpy as np
import time
import math
import threading
try:
    import winsound
    SOUND_ENABLED = True
except ImportError:
    SOUND_ENABLED = False

def _beep_worker(freq, duration):
    try:
        if SOUND_ENABLED:
            winsound.Beep(int(freq), int(duration))
    except Exception:
        pass

def play_sound(sound_name):
    """
    Plays a synthesized sound effect using winsound in a separate thread.
    """
    freq = 440
    duration = 100
    
    if sound_name == "slice":
        freq, duration = 600, 50
    elif sound_name == "hit":
        freq, duration = 400, 50
    elif sound_name == "bomb":
        freq, duration = 150, 300
    elif sound_name == "powerup":
        freq, duration = 800, 150
    elif sound_name == "points":
        freq, duration = 1000, 50
    elif sound_name == "game_over":
        freq, duration = 200, 500
    elif sound_name == "jump":
        freq, duration = 500, 50
    elif sound_name == "shield_break":
        freq, duration = 150, 150
    elif sound_name == "freeze_start":
        freq, duration = 2000, 300
    elif sound_name == "nuke_boom":
        freq, duration = 100, 600
    elif sound_name == "frenzy_start":
        freq, duration = 600, 400
    elif sound_name == "flap":
        freq, duration = 300, 30
    elif sound_name == "level_up":
        freq, duration = 1200, 200
    elif sound_name == "combo":
        freq, duration = 1500, 150
    
    t = threading.Thread(target=_beep_worker, args=(freq, duration))
    t.daemon = True
    t.start()

# --- Gesture Utility ---

class GestureManager:
    def __init__(self, detector):
        self.detector = detector
        self.hands = []
        self.img = None
        self.cursor = None
        self.dist_pinch = 100
        self.dist_drag = 100
        self.pinch_info = (0, 0, 0, 0, 0, 0) # x1, y1, x2, y2, cx, cy
        self.drag_info = (0, 0, 0, 0, 0, 0)
        
        self.last_click_time = 0
        self.debounce_delay = 0.3

    def update(self, img, hands):
        self.img = img
        self.hands = hands
        self.cursor = None
        self.dist_pinch = 100
        self.dist_drag = 100

        if self.hands:
            hand = self.hands[0]
            lmList = hand["lmList"]
            if len(lmList) > 12:
                # Cursor is tip of index finger (Landmark 8)
                self.cursor = lmList[8][0:2]
                
                # Pinch: Thumb (4) to Index (8)
                length, info, _ = self.detector.findDistance(lmList[4][0:2], lmList[8][0:2], img=None)
                self.dist_pinch = length
                self.pinch_info = info
                
                # Drag: Index (8) to Middle (12)
                length, info, _ = self.detector.findDistance(lmList[8][0:2], lmList[12][0:2], img=None)
                self.dist_drag = length
                self.drag_info = info

    def get_cursor(self):
        return self.cursor

    def is_clicking(self, threshold=50):
        """Returns True only on the rising edge of a pinch (with debounce)."""
        if self.dist_pinch < threshold:
            if time.time() - self.last_click_time > self.debounce_delay:
                self.last_click_time = time.time()
                return True
        return False

    def is_pinched(self, threshold=50):
        """Returns True as long as the pinch is held (no debounce)."""
        return self.dist_pinch < threshold

    def is_dragging(self, threshold=50):
        return self.dist_drag < threshold

    def draw_cursor(self, img):
        if self.cursor:
            cx, cy = int(self.cursor[0]), int(self.cursor[1])
            
            # Draw a mouse pointer arrow
            # Tip at (cx, cy)
            # Tail points down-right
            pointer_pts = np.array([
                [cx, cy],             # Tip
                [cx + 15, cy + 25],   # Right corner
                [cx + 5, cy + 25],    # Notch right
                [cx, cy + 35],        # Tail bottom
                [cx - 5, cy + 25],    # Notch left
                [cx - 15, cy + 25]    # Left corner
            ], np.int32)
            
            # Simpler Arrow Shape
            pointer_pts = np.array([
                [cx, cy],
                [cx + 20, cy + 10],
                [cx + 10, cy + 15],
                [cx + 15, cy + 30],
                [cx + 10, cy + 32],
                [cx + 5, cy + 17],
                [cx - 5, cy + 25]
            ], np.int32)
            
            # Better Cursor Polygon (Classic Arrow)
            cursor_poly = np.array([
                [cx, cy],             # Tip
                [cx, cy + 25],        # Left edge down
                [cx + 8, cy + 20],    # Inner notch
                [cx + 12, cy + 28],   # Tail part 1
                [cx + 16, cy + 26],   # Tail part 2
                [cx + 12, cy + 18],   # Inner notch
                [cx + 20, cy + 18]    # Right edge
            ], np.int32)

            cv2.fillPoly(img, [cursor_poly], (255, 255, 255)) # White fill
            cv2.polylines(img, [cursor_poly], True, (0, 0, 0), 2) # Black outline

# --- Drawing Utilities ---

def draw_rounded_rectangle(img, pt1, pt2, color, thickness, radius=10):
    """Draws a rectangle with rounded corners."""
    x1, y1 = pt1
    x2, y2 = pt2
    
    # Ensure radius is not too large
    radius = min(radius, (x2 - x1) // 2 - 1, (y2 - y1) // 2 - 1)
    if radius < 0: radius = 0

    if thickness == -1: # Fill the rounded rectangle
        # Fill the central rectangle part
        cv2.rectangle(img, (x1 + radius, y1), (x2 - radius, y2), color, -1)
        cv2.rectangle(img, (x1, y1 + radius), (x2, y2 - radius), color, -1)
        
        # Fill the four corner circles
        cv2.circle(img, (x1 + radius, y1 + radius), radius, color, -1) # Top-left
        cv2.circle(img, (x2 - radius, y1 + radius), radius, color, -1) # Top-right
        cv2.circle(img, (x1 + radius, y2 - radius), radius, color, -1) # Bottom-left
        cv2.circle(img, (x2 - radius, y2 - radius), radius, color, -1) # Bottom-right
    else: # Draw the outline
        # Draw the four corners
        cv2.ellipse(img, (x1 + radius, y1 + radius), (radius, radius), 180, 0, 90, color, thickness)
        cv2.ellipse(img, (x2 - radius, y1 + radius), (radius, radius), 270, 0, 90, color, thickness)
        cv2.ellipse(img, (x1 + radius, y2 - radius), (radius, radius), 90, 0, 90, color, thickness)
        cv2.ellipse(img, (x2 - radius, y2 - radius), (radius, radius), 0, 0, 90, color, thickness)
        
        # Draw the four connecting lines
        cv2.line(img, (x1 + radius, y1), (x2 - radius, y1), color, thickness)
        cv2.line(img, (x1 + radius, y2), (x2 - radius, y2), color, thickness)
        cv2.line(img, (x1, y1 + radius), (x1, y2 - radius), color, thickness)
        cv2.line(img, (x2, y1 + radius), (x2, y2 - radius), color, thickness)

def draw_text_centered(img, text, font, scale, color, thickness, center_x, center_y, outline_color=(0, 0, 0), outline_thickness=None):
    """Draws text centered at the given coordinates with an outline for better visibility."""
    text_size = cv2.getTextSize(text, font, scale, thickness)[0]
    text_x = int(center_x - text_size[0] // 2)
    text_y = int(center_y + text_size[1] // 2)
    
    if outline_thickness is None:
        outline_thickness = thickness + 3

    # Draw Outline
    if outline_thickness > 0:
        cv2.putText(img, text, (text_x, text_y), font, scale, outline_color, outline_thickness, cv2.LINE_AA)
    # Draw Text
    cv2.putText(img, text, (text_x, text_y), font, scale, color, thickness, cv2.LINE_AA)

def wrap_text_to_lines(text, max_width, font=cv2.FONT_HERSHEY_SIMPLEX, font_scale=1.5, font_thickness=2):
    words = text.split(' ')
    lines = []
    current_line = []
    for word in words:
        test_line = ' '.join(current_line + [word])
        (width, _), _ = cv2.getTextSize(test_line, font, font_scale, font_thickness)
        if width > max_width and current_line:
            lines.append(' '.join(current_line))
            current_line = [word]
        else:
            current_line.append(word)
    if current_line:
        lines.append(' '.join(current_line))
    return lines

def draw_fruit(img, center, radius, fruit_type, color):
    """Draws procedural fruit art."""
    cx, cy = int(center[0]), int(center[1])
    radius = int(radius)
    
    if fruit_type == "bomb":
        # Black body
        cv2.circle(img, (cx, cy), radius, (20, 20, 20), -1)
        # Fuse holder
        cv2.rectangle(img, (cx - 5, cy - radius - 5), (cx + 5, cy - radius + 5), (100, 100, 100), -1)
        # Fuse
        cv2.line(img, (cx, cy - radius), (cx + 10, cy - radius - 15), (150, 150, 150), 2)
        # Spark
        cv2.circle(img, (cx + 10, cy - radius - 15), 3, (0, 165, 255), -1)
        # Shine
        cv2.ellipse(img, (cx - radius//3, cy - radius//3), (radius//4, radius//6), -45, 0, 360, (60, 60, 60), -1)
        
    elif fruit_type == "watermelon":
        # Dark green rind
        cv2.circle(img, (cx, cy), radius, (0, 100, 0), -1)
        # Stripes
        for i in range(3):
            offset = (i - 1) * (radius // 2)
            # Simple stripes using ellipses
            cv2.ellipse(img, (cx + offset, cy), (radius//6, radius), 0, 0, 360, (0, 150, 0), -1)
            
    elif fruit_type == "orange":
        # Orange body
        cv2.circle(img, (cx, cy), radius, (0, 165, 255), -1)
        # Pores (dots)
        for _ in range(5):
            rx = cx + np.random.randint(-radius+5, radius-5)
            ry = cy + np.random.randint(-radius+5, radius-5)
            cv2.circle(img, (rx, ry), 1, (0, 140, 220), -1)
        # Stem
        cv2.circle(img, (cx, cy - radius + 2), 3, (0, 100, 0), -1)
            
    elif fruit_type == "apple":
        # Green/Red body
        cv2.circle(img, (cx, cy), radius, color, -1)
        # Shine
        cv2.ellipse(img, (cx - radius//3, cy - radius//3), (radius//5, radius//8), -45, 0, 360, (255, 255, 255, 100), -1)
        # Stem
        cv2.line(img, (cx, cy - radius + 5), (cx, cy - radius - 10), (139, 69, 19), 3)
        
    elif fruit_type == "banana":
        # Yellow body (approximated with rotated ellipse)
        cv2.ellipse(img, (cx, cy), (radius, radius//2), -45, 0, 360, (0, 255, 255), -1)
        # Ends
        cv2.circle(img, (cx - radius + 10, cy - radius + 20), 4, (0, 100, 0), -1)
        cv2.circle(img, (cx + radius - 10, cy + radius - 20), 4, (139, 69, 19), -1)
        
    elif fruit_type == "strawberry":
        # Red triangular shape
        pts = np.array([[cx, cy + radius], [cx - radius + 5, cy - radius + 10], [cx + radius - 5, cy - radius + 10]], np.int32)
        cv2.fillPoly(img, [pts], (0, 0, 255))
        # Seeds
        for _ in range(5):
            rx = cx + np.random.randint(-radius//2, radius//2)
            ry = cy + np.random.randint(-radius//2, radius//2)
            cv2.circle(img, (rx, ry), 1, (0, 0, 0), -1)
        # Leaves
        cv2.fillPoly(img, [np.array([[cx, cy-radius+10], [cx-10, cy-radius], [cx+10, cy-radius]], np.int32)], (0, 255, 0))

    else:
        # Default generic fruit
        cv2.circle(img, (cx, cy), radius, color, -1)
        cv2.circle(img, (cx - radius//3, cy - radius//3), radius//5, (255, 255, 255), -1) # Shine

def draw_alien(img, center, radius, color):
    """Draws a procedural alien face."""
    cx, cy = int(center[0]), int(center[1])
    radius = int(radius)
    
    # Head
    cv2.circle(img, (cx, cy), radius, color, -1)
    # Border
    cv2.circle(img, (cx, cy), radius, (0, 255, 0), 2)
    
    # Eyes
    eye_radius = radius // 4
    eye_offset_x = radius // 3
    eye_offset_y = radius // 4
    cv2.circle(img, (cx - eye_offset_x, cy - eye_offset_y), eye_radius, (0, 0, 0), -1) # Left Eye
    cv2.circle(img, (cx + eye_offset_x, cy - eye_offset_y), eye_radius, (0, 0, 0), -1) # Right Eye
    
    # Pupils (White reflection)
    cv2.circle(img, (cx - eye_offset_x - 2, cy - eye_offset_y - 2), 2, (255, 255, 255), -1)
    cv2.circle(img, (cx + eye_offset_x - 2, cy - eye_offset_y - 2), 2, (255, 255, 255), -1)
    
    # Antenna
    cv2.line(img, (cx, cy - radius), (cx, cy - radius - 10), (0, 255, 0), 2)
    cv2.circle(img, (cx, cy - radius - 10), 3, color, -1)

def draw_star(img, center, size, color):
    """Draws a filled 5-pointed star."""
    cx, cy = center
    pts = []
    for i in range(5):
        # Outer points
        angle_deg = i * 72 - 18 # Start pointing up
        angle_rad = math.radians(angle_deg)
        ox = int(cx + size * math.cos(angle_rad))
        oy = int(cy + size * math.sin(angle_rad))
        pts.append((ox, oy))
        
        # Inner points
        angle_deg += 36
        angle_rad = math.radians(angle_deg)
        ix = int(cx + (size * 0.4) * math.cos(angle_rad))
        iy = int(cy + (size * 0.4) * math.sin(angle_rad))
        pts.append((ix, iy))
    
    cv2.fillPoly(img, [np.array(pts, np.int32)], color)

def draw_bird(img, center, radius):
    """Draws a flappy bird character."""
    cx, cy = int(center[0]), int(center[1])
    radius = int(radius)
    
    # Body (Yellow)
    cv2.ellipse(img, (cx, cy), (radius, int(radius*0.8)), 0, 0, 360, (0, 255, 255), -1)
    cv2.ellipse(img, (cx, cy), (radius, int(radius*0.8)), 0, 0, 360, (0, 0, 0), 2)
    
    # Eye (White + Black pupil)
    eye_x = cx + radius // 2
    eye_y = cy - radius // 3
    eye_r = radius // 3
    cv2.circle(img, (eye_x, eye_y), eye_r, (255, 255, 255), -1)
    cv2.circle(img, (eye_x, eye_y), eye_r, (0, 0, 0), 2)
    cv2.circle(img, (eye_x + 2, eye_y), 3, (0, 0, 0), -1)
    
    # Beak (Orange)
    beak_pts = np.array([[cx + radius//2, cy], [cx + radius + 10, cy + 5], [cx + radius//2, cy + 10]], np.int32)
    cv2.fillPoly(img, [beak_pts], (0, 100, 255))
    cv2.polylines(img, [beak_pts], True, (0, 0, 0), 2)
    
    # Wing (White)
    cv2.ellipse(img, (cx - 5, cy + 5), (radius//2, radius//3), 0, 0, 360, (240, 240, 240), -1)
    cv2.ellipse(img, (cx - 5, cy + 5), (radius//2, radius//3), 0, 0, 360, (0, 0, 0), 2)

class Button:
    def __init__(self, pos, size, text, color=(50, 50, 50), text_color=(255, 255, 255), radius=10):
        self.pos = pos
        self.size = size
        self.text = text
        self.color = color
        self.original_color = color
        self.hover_color = (min(color[0]+30, 255), min(color[1]+30, 255), min(color[2]+30, 255))
        self.text_color = text_color
        self.radius = radius
        self.triggered_time = 0

    def is_over(self, cursor):
        if not cursor: return False
        cx, cy = cursor
        px, py = self.pos
        w, h = self.size
        return px < cx < px + w and py < cy < py + h

    def trigger_feedback(self, color=(0, 255, 0)):
        """Temporarily changes the button color to provide feedback."""
        self.color = color
        self.triggered_time = time.time()

    def update(self):
        """Resets the color after a short duration."""
        if self.triggered_time > 0 and (time.time() - self.triggered_time) > 0.2:
            self.color = self.original_color
            self.triggered_time = 0

    def draw(self, img, cursor=None):
        self.update()
        is_hovered = self.is_over(cursor)
        # If triggered (flashing), keep the flash color, otherwise check hover
        current_color = self.color if self.triggered_time > 0 else (self.hover_color if is_hovered else self.color)
        
        px, py = self.pos
        w, h = self.size
        
        # Draw background
        draw_rounded_rectangle(img, (px, py), (px + w, py + h), current_color, -1, self.radius)
        
        # Draw border
        draw_rounded_rectangle(img, (px, py), (px + w, py + h), (200, 200, 200), 2, self.radius)
        
        # Draw text
        cx, cy = px + w // 2, py + h // 2
        
        # Determine outline logic
        outline_th = None
        if self.text_color == (0, 0, 0): # Black text
            outline_th = 0 # No outline

        # Handle multi-line text if needed, though centered text is usually single line
        lines = wrap_text_to_lines(self.text, w - 20, cv2.FONT_HERSHEY_DUPLEX, 0.6, 2)
        if len(lines) == 1:
             draw_text_centered(img, self.text, cv2.FONT_HERSHEY_DUPLEX, 0.6, self.text_color, 1, cx, cy, outline_thickness=outline_th)
        else:
             # Simple multi-line centering
             total_height = len(lines) * 25
             y_start = cy - total_height // 2 + 10
             for i, line in enumerate(lines):
                 draw_text_centered(img, line, cv2.FONT_HERSHEY_DUPLEX, 0.6, self.text_color, 1, cx, y_start + i * 25, outline_thickness=outline_th)
