import cv2
import utils

class TableApp:
    def __init__(self):
        self.data = ""
        self.scroll_y = 0
        self.prev_cursor_y = 0
        self.is_dragging = False
        self.lines = []
        
        # Dimensions
        self.screen_w = 1280
        self.screen_h = 720
        self.content_area = (100, 100, 1080, 520) # x, y, w, h
        
        self.btn_back_calc = utils.Button((20, 20), (200, 60), "Back to Calc", color=(200, 200, 200), text_color=(0, 0, 0))
        
    def set_number(self, number_str):
        try:
            val = float(number_str)
            # Check if integer
            if val.is_integer():
                val = int(val)
            
            lines = []
            lines.append(f"Multiplication Table for {val}")
            lines.append("-" * 30)
            
            for i in range(1, 11): # 1 to 10
                res = val * i
                if isinstance(res, float) and res.is_integer():
                    res = int(res)
                
                # Format nicely
                line = f"{val}  x  {i}  =  {res}"
                lines.append(line)
            
            # Extend to 20 for scrolling demo/utility? No, 1 to 10 is standard.
            # Maybe add some more stats or powers?
            lines.append("")
            lines.append("-" * 30)
            lines.append(f"Square: {val} ^ 2 = {val**2}")
            lines.append(f"Cube:   {val} ^ 3 = {val**3}")
            if val != 0:
                lines.append(f"Reciprocal: 1/{val} = {1/val:.4f}")
            
            self.lines = lines
            self.scroll_y = 0
            
        except ValueError:
            self.lines = ["Invalid Number"]

    def run(self, img, cursor, is_click, is_held):
        # Draw Background
        cv2.rectangle(img, (0, 0), (1280, 720), (40, 40, 45), -1)
        
        # Draw Panel
        cx, cy, cw, ch = self.content_area
        utils.draw_rounded_rectangle(img, (cx, cy), (cx+cw, cy+ch), (30, 30, 35), -1, 20)
        utils.draw_rounded_rectangle(img, (cx, cy), (cx+cw, cy+ch), (100, 100, 100), 2, 20)
        
        # Handle Scrolling
        if cursor and is_held:
            cur_x, cur_y = cursor
            if cx < cur_x < cx+cw and cy < cur_y < cy+ch:
                if not self.is_dragging:
                    self.is_dragging = True
                    self.prev_cursor_y = cur_y
                else:
                    dy = cur_y - self.prev_cursor_y
                    self.scroll_y -= dy # Invert drag
                    self.prev_cursor_y = cur_y
        else:
            self.is_dragging = False
            
        # Render Text
        font = cv2.FONT_HERSHEY_DUPLEX
        scale = 1.0
        thick = 2
        line_h = 50
        text_color = (220, 220, 220)
        
        total_h = len(self.lines) * line_h
        max_scroll = max(0, total_h - ch + 40)
        self.scroll_y = max(0, min(self.scroll_y, max_scroll))
        
        start_y = cy + 50
        
        for i, line in enumerate(self.lines):
            y_pos = int(start_y + i * line_h - self.scroll_y)
            
            # Clipping
            if y_pos < cy + 20 or y_pos > cy + ch - 10:
                continue
                
            # Header color
            col = text_color
            if i == 0: col = (100, 255, 100) # Green Header
            
            cv2.putText(img, line, (cx + 50, y_pos), font, scale, col, thick, cv2.LINE_AA)

        # Draw Scrollbar
        if max_scroll > 0:
            bar_x = cx + cw - 15
            bar_w = 8
            
            ratio = ch / (total_h + 40)
            bar_h = max(30, int(ch * ratio))
            
            scroll_pct = self.scroll_y / max_scroll
            avail_h = ch - bar_h - 20
            bar_y = cy + 10 + int(scroll_pct * avail_h)
            
            cv2.rectangle(img, (bar_x, bar_y), (bar_x+bar_w, bar_y+bar_h), (150, 150, 150), -1)

        # Title/Instruction
        utils.draw_text_centered(img, "Table View", cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 2, 640, 60)
        
        # Check Button
        if cursor and is_click and self.btn_back_calc.is_over(cursor):
            self.btn_back_calc.trigger_feedback()
            return img, "back_to_calc"
            
        self.btn_back_calc.draw(img, cursor)
        
        return img, None

table_app_instance = TableApp()
