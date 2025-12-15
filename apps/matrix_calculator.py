import cv2
import numpy as np
import sys
import os
import random

# Add the parent directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import utils

class MatrixCalculatorApp:
    def __init__(self):
        self.state = "SETUP" # SETUP, INPUT_A, INPUT_B, RESULT
        self.matrix_a_rows = 4
        self.matrix_a_cols = 4
        self.matrix_b_rows = 4
        self.matrix_b_cols = 4
        
        self.matrix_a = np.zeros((self.matrix_a_rows, self.matrix_a_cols))
        self.matrix_b = np.zeros((self.matrix_b_rows, self.matrix_b_cols))
        self.result_matrix = None
        
        self.active_matrix = "A" # "A" or "B"
        self.selected_cell = None # (row, col)
        
        # Random Burst State
        self.random_burst_count = 0
        self.last_burst_time = 0
        
        # UI Colors
        self.col_bg = (20, 20, 25) # Ignored for main bg now
        self.col_panel = (35, 35, 40)
        self.col_panel_border = (50, 50, 55)
        self.col_accent = (0, 120, 220)
        self.col_text = (220, 220, 220)
        
        self.gap = 10
        self.numpad_value = ""

        # Pan Offset
        self.pan_offset_x = 0
        self.pan_offset_y = 0

        # Scrollbar state
        self.scrollbar_y = 160
        self.scrollbar_h = 100
        self.is_dragging = False
        self.drag_offset_y = 0

        # Horizontal Scrollbar state
        self.scrollbar_x = 40
        self.scrollbar_w = 100
        self.is_dragging_h = False
        self.drag_offset_x = 0

        # Panning State
        self.is_panning = False
        self.pan_active = False
        self.pan_start_cursor = None
        self.pan_start_offset_x = 0
        self.pan_start_offset_y = 0
        
        # Inertia / Momentum
        self.velocity_x = 0
        self.velocity_y = 0
        self.friction = 0.9
        self.last_cursor_pos = None
        
        # Persistent Scroll States
        self.scroll_states = {
            "A": {"pan_x": 0, "pan_y": 0, "sy": 160, "sx": 40},
            "B": {"pan_x": 0, "pan_y": 0, "sy": 160, "sx": 40},
            "RESULT": {"pan_x": 0, "pan_y": 0, "sy": 160, "sx": 40}
        }
        
        self.create_buttons()
        
    def create_buttons(self):
        # 1. Top Navigation Bar
        nav_y = 15
        nav_w = 160
        nav_h = 50
        # Center the 4 buttons
        total_nav_w = 4 * nav_w + 3 * 10
        start_nav_x = (1280 - total_nav_w) // 2
        
        self.btn_setup = utils.Button((start_nav_x, nav_y), (nav_w, nav_h), "Setup", color=(50, 50, 60))
        self.btn_input_a = utils.Button((start_nav_x + nav_w + 10, nav_y), (nav_w, nav_h), "Matrix A", color=(50, 50, 60))
        self.btn_input_b = utils.Button((start_nav_x + 2 * (nav_w + 10), nav_y), (nav_w, nav_h), "Matrix B", color=(50, 50, 60))
        self.btn_calc = utils.Button((start_nav_x + 3 * (nav_w + 10), nav_y), (nav_w, nav_h), "Result", color=(0, 100, 50))
        
        # 2. Setup Screen Controls
        # Matrix A (Left Panel)
        # Positions updated to match draw_setup
        self.btn_a_r_plus = utils.Button((310, 270), (50, 50), "+", color=(60, 60, 70))
        self.btn_a_r_minus = utils.Button((120, 270), (50, 50), "-", color=(60, 60, 70))
        self.btn_a_c_plus = utils.Button((310, 365), (50, 50), "+", color=(60, 60, 70))
        self.btn_a_c_minus = utils.Button((120, 365), (50, 50), "-", color=(60, 60, 70))
        
        # Matrix B (Right Panel)
        self.btn_b_r_plus = utils.Button((700, 270), (50, 50), "+", color=(60, 60, 70))
        self.btn_b_r_minus = utils.Button((510, 270), (50, 50), "-", color=(60, 60, 70))
        self.btn_b_c_plus = utils.Button((700, 365), (50, 50), "+", color=(60, 60, 70))
        self.btn_b_c_minus = utils.Button((510, 365), (50, 50), "-", color=(60, 60, 70))
        
        # Swap (Center)
        self.btn_swap = utils.Button((340, 460), (180, 60), "Swap A <-> B", color=(180, 100, 0))
        
        # 3. Input Screen Controls (Right Sidebar)
        # Top of Sidebar
        self.btn_clear_mat = utils.Button((900, 110), (100, 50), "Clear", color=(180, 60, 60))
        self.btn_identity = utils.Button((1010, 110), (100, 50), "Identity", color=(50, 100, 180))
        self.btn_random = utils.Button((1120, 110), (100, 50), "Random", color=(100, 50, 180))
        
        # 4. Result Screen Controls (Bottom of Left Panel)
        self.btn_copy_to_a = utils.Button((60, 620), (180, 50), "Copy to A", color=(0, 80, 160))
        self.btn_copy_to_b = utils.Button((260, 620), (180, 50), "Copy to B", color=(0, 80, 160))

        # 5. Operations List (Right Sidebar for both Setup and Result)
        ops = ["A + B", "A - B", "A * B", "Det(A)", "Inv(A)", "Trans(A)", "Rank(A)", "Trace(A)"]
        self.op_buttons = []
        start_op_x = 880
        start_op_y = 200
        for i, op in enumerate(ops):
            col = i % 2
            row = i // 2
            bx = start_op_x + col * 175
            by = start_op_y + row * 80
            self.op_buttons.append(utils.Button((bx, by), (165, 70), op, color=(0, 90, 180)))

        # 6. Numpad (Input Screen - Right Sidebar)
        self.numpad_buttons = []
        pad_keys = [
            ["7", "8", "9", "DEL"],
            ["4", "5", "6", "C"],
            ["1", "2", "3", "-"],
            ["0", ".", "Ent"]
        ]
        start_nx = 890
        start_ny = 250
        nw, nh = 75, 75
        ngap = 15
        
        for r, row in enumerate(pad_keys):
            for c, key in enumerate(row):
                bx = start_nx + c * (nw + ngap)
                by = start_ny + r * (nh + ngap)
                w = nw
                
                if key == "Ent": w = nw * 2 + ngap
                elif key == "0": pass 
                elif key == "." and row[0] == "0": pass
                
                if key == "Ent":
                     self.numpad_buttons.append(utils.Button((bx, by), (w, nh), key, color=(0, 160, 0)))
                     break 
                
                color = (50, 50, 55)
                if key in ["DEL", "C"]: color = (160, 50, 50)
                if key == "-": color = (80, 80, 100)
                
                self.numpad_buttons.append(utils.Button((bx, by), (w, nh), key, color=color))

    def save_scroll_state(self, key):
        if key in self.scroll_states:
            self.scroll_states[key] = {
                "pan_x": self.pan_offset_x,
                "pan_y": self.pan_offset_y,
                "sy": self.scrollbar_y,
                "sx": self.scrollbar_x
            }

    def load_scroll_state(self, key):
        if key in self.scroll_states:
            s = self.scroll_states[key]
            self.pan_offset_x = s["pan_x"]
            self.pan_offset_y = s["pan_y"]
            self.scrollbar_y = s["sy"]
            self.scrollbar_x = s["sx"]
        else:
            # Default reset if unknown state
            self.pan_offset_x = 0
            self.pan_offset_y = 0
            self.scrollbar_y = 160
            self.scrollbar_x = 40

    def update_matrix_dims(self):
        new_a = np.zeros((self.matrix_a_rows, self.matrix_a_cols))
        min_r = min(self.matrix_a.shape[0], self.matrix_a_rows)
        min_c = min(self.matrix_a.shape[1], self.matrix_a_cols)
        new_a[:min_r, :min_c] = self.matrix_a[:min_r, :min_c]
        self.matrix_a = new_a
        
        new_b = np.zeros((self.matrix_b_rows, self.matrix_b_cols))
        min_r = min(self.matrix_b.shape[0], self.matrix_b_rows)
        min_c = min(self.matrix_b.shape[1], self.matrix_b_cols)
        new_b[:min_r, :min_c] = self.matrix_b[:min_r, :min_c]
        self.matrix_b = new_b

    def get_grid_metrics(self, matrix, max_w, max_h):
        rows, cols = matrix.shape
        c_size_w = (max_w - (cols - 1) * self.gap) // cols
        c_size_h = (max_h - (rows - 1) * self.gap) // rows
        optimal_size = min(c_size_w, c_size_h)
        optimal_size = min(85, max(45, optimal_size))
        
        grid_w = cols * optimal_size + (cols - 1) * self.gap
        grid_h = rows * optimal_size + (rows - 1) * self.gap
        
        return grid_w, grid_h, optimal_size

    def draw_panel(self, img, x, y, w, h):
        """Helper to draw a UI panel/card with transparency."""
        sub_img = img[y:y+h, x:x+w]
        white_rect = np.full(sub_img.shape, self.col_panel, dtype=np.uint8)
        
        # Blend: 0.85 opacity (less transparent) for better visibility of text
        res = cv2.addWeighted(sub_img, 0.15, white_rect, 0.85, 1.0)
        img[y:y+h, x:x+w] = res
        
        utils.draw_rounded_rectangle(img, (x, y), (x + w, y + h), self.col_panel_border, 1, 15)

    def run(self, img, cursor, is_click, mouse_pos=None, mouse_click=False, is_hand_held=False):
        # self.pan_offset_x, self.pan_offset_y = pan_offset
        active_cursor = mouse_pos if (mouse_pos and mouse_click) else (cursor if cursor else mouse_pos)
        active_click = mouse_click or is_click
        clicked_action = None

        active_matrix_ref = None
        
        # Default / Fallback
        panel_top = 160
        panel_left = 40
        panel_width = 780
        max_w = 700
        max_h = 480

        if self.state == "INPUT_A": 
            active_matrix_ref = self.matrix_a
            panel_top = 170
            panel_left = 80
            panel_width = 700
            max_w = 700
            max_h = 480
        elif self.state == "INPUT_B": 
            active_matrix_ref = self.matrix_b
            panel_top = 170
            panel_left = 80
            panel_width = 700
            max_w = 700
            max_h = 480
        elif self.state == "RESULT" and self.result_matrix is not None and not isinstance(self.result_matrix, str):
            active_matrix_ref = self.result_matrix
            max_h = 420
            # Result uses slightly different metrics currently
            panel_top = 160
            panel_left = 80 # Matches draw_result start_x offset
            panel_width = 740 # Matches draw_result viewport width

        is_holding = active_click or is_hand_held

        if active_matrix_ref is not None:
            grid_w, grid_h, _ = self.get_grid_metrics(active_matrix_ref, max_w, max_h)

            # 1. Handle Vertical Scrollbar Drag
            if self.is_dragging:
                if is_holding and active_cursor:
                    new_scrollbar_y = active_cursor[1] - self.drag_offset_y
                    new_scrollbar_y = max(panel_top, min(new_scrollbar_y, panel_top + max_h - self.scrollbar_h))
                    self.scrollbar_y = new_scrollbar_y

                    if grid_h > max_h:
                        scrollable_range = grid_h - max_h
                        handle_move_range = max_h - self.scrollbar_h
                        if handle_move_range > 0:
                            scroll_ratio = (self.scrollbar_y - panel_top) / handle_move_range
                            self.pan_offset_y = -int(scroll_ratio * scrollable_range)
                else:
                    self.is_dragging = False

            # 2. Handle Horizontal Scrollbar Drag
            elif self.is_dragging_h:
                if is_holding and active_cursor:
                    new_scrollbar_x = active_cursor[0] - self.drag_offset_x
                    new_scrollbar_x = max(panel_left, min(new_scrollbar_x, panel_left + panel_width - self.scrollbar_w))
                    self.scrollbar_x = new_scrollbar_x

                    if grid_w > max_w:
                        scrollable_range = grid_w - max_w
                        handle_move_range = panel_width - self.scrollbar_w
                        if handle_move_range > 0:
                            scroll_ratio = (self.scrollbar_x - panel_left) / handle_move_range
                            self.pan_offset_x = -int(scroll_ratio * scrollable_range)
                else:
                    self.is_dragging_h = False

            # 3. Handle Direct Panning (Drag on Grid)
            else:
                if is_holding and active_cursor:
                    cx, cy = active_cursor
                    # Check if inside Grid Area (Approximate)
                    in_grid_area = (40 < cx < 820) and (160 < cy < 160 + max_h)
                    
                    if self.is_panning:
                        dx = cx - self.pan_start_cursor[0]
                        dy = cy - self.pan_start_cursor[1]
                        
                        if not self.pan_active:
                            if (dx*dx + dy*dy) > 25:
                                self.pan_active = True
                                # Reset start cursor to avoid jump
                                self.pan_start_cursor = active_cursor
                                dx, dy = 0, 0

                        if self.pan_active:
                            self.pan_offset_x = self.pan_start_offset_x + dx
                            self.pan_offset_y = self.pan_start_offset_y + dy
                            
                            # Calculate Velocity
                            if self.last_cursor_pos:
                                self.velocity_x = cx - self.last_cursor_pos[0]
                                self.velocity_y = cy - self.last_cursor_pos[1]
                            
                            self.last_cursor_pos = active_cursor

                    elif in_grid_area:
                        self.is_panning = True
                        self.pan_active = False
                        self.pan_start_cursor = active_cursor
                        self.pan_start_offset_x = self.pan_offset_x
                        self.pan_start_offset_y = self.pan_offset_y
                        self.velocity_x = 0
                        self.velocity_y = 0
                        self.last_cursor_pos = active_cursor
                else:
                    self.is_panning = False
                    self.pan_active = False
                    self.last_cursor_pos = None

                # Update Velocity / Inertia (Always run)
                if not self.is_panning and (abs(self.velocity_x) > 0.5 or abs(self.velocity_y) > 0.5):
                    self.pan_offset_x += self.velocity_x
                    self.pan_offset_y += self.velocity_y
                    self.velocity_x *= self.friction
                    self.velocity_y *= self.friction
                elif not self.is_panning:
                    self.velocity_x = 0
                    self.velocity_y = 0

            # Clamp and Sync Scrollbars (Shared Logic)
            if grid_w > max_w:
                 min_pan_x = -(grid_w - max_w)
                 self.pan_offset_x = max(min_pan_x, min(0, self.pan_offset_x))
                 
                 scrollable_range = grid_w - max_w
                 handle_move_range = panel_width - self.scrollbar_w
                 if scrollable_range > 0:
                    scroll_ratio = -self.pan_offset_x / scrollable_range
                    self.scrollbar_x = panel_left + scroll_ratio * handle_move_range
            else:
                 self.pan_offset_x = 0

            if grid_h > max_h:
                 min_pan_y = -(grid_h - max_h)
                 self.pan_offset_y = max(min_pan_y, min(0, self.pan_offset_y))
                 
                 scrollable_range = grid_h - max_h
                 handle_move_range = max_h - self.scrollbar_h
                 if scrollable_range > 0:
                    scroll_ratio = -self.pan_offset_y / scrollable_range
                    self.scrollbar_y = panel_top + scroll_ratio * handle_move_range
            else:
                 self.pan_offset_y = 0
        
        # Process Random Burst
        if self.random_burst_count > 0:
            import time
            current_time = time.time()
            if current_time - self.last_burst_time > 0.08: # 80ms delay
                self.set_random(self.active_matrix)
                self.random_burst_count -= 1
                self.last_burst_time = current_time
        
        # 1. Main Background - TRANSPARENT (Do not fill)
        # cv2.rectangle(img, (0,0), (1280, 720), self.col_bg, -1)
        
        # 2. Top Navigation Bar Background - Semi-Transparent
        overlay = img.copy()
        cv2.rectangle(overlay, (0, 0), (1280, 85), (25, 25, 30), -1)
        cv2.addWeighted(overlay, 0.8, img, 0.2, 0, img)
        
        cv2.line(img, (0, 85), (1280, 85), (40, 40, 45), 1)
        
        nav_buttons = [self.btn_setup, self.btn_input_a, self.btn_input_b, self.btn_calc]
        for btn in nav_buttons:
            is_active = False
            if (btn.text == "Setup" and self.state == "SETUP") or \
               (btn.text == "Matrix A" and self.state == "INPUT_A") or \
               (btn.text == "Matrix B" and self.state == "INPUT_B") or \
               (btn.text == "Result" and self.state == "RESULT"):
                is_active = True

            if active_click and btn.is_over(active_cursor):
                btn.trigger_feedback()
                
                # Save current state
                current_key = None
                if self.state == "INPUT_A": current_key = "A"
                elif self.state == "INPUT_B": current_key = "B"
                elif self.state == "RESULT": current_key = "RESULT"
                if current_key: self.save_scroll_state(current_key)

                if btn.text == "Setup": self.state = "SETUP"
                elif btn.text == "Matrix A":
                    self.state = "INPUT_A"
                    self.active_matrix = "A"
                elif btn.text == "Matrix B":
                    self.state = "INPUT_B"
                    self.active_matrix = "B"
                elif btn.text == "Result": self.state = "RESULT"
                self.selected_cell = None
                
                # Load new state
                new_key = None
                if self.state == "INPUT_A": new_key = "A"
                elif self.state == "INPUT_B": new_key = "B"
                elif self.state == "RESULT": new_key = "RESULT"
                self.load_scroll_state(new_key)
            
            if is_active:
                btn.color = self.col_accent
                btn.text_color = (255, 255, 255)
                # Active Tab Indicator
                x, y = btn.pos
                w, h = btn.size
                cv2.rectangle(img, (x + 10, y + h + 8), (x + w - 10, y + h + 12), self.col_accent, -1)
            else:
                btn.color = (40, 40, 45)
                btn.text_color = (180, 180, 180)
                
            btn.draw(img, active_cursor)

        # 3. Content Area
        if self.state == "SETUP":
            self.draw_setup(img, active_cursor, active_click)
        elif self.state == "INPUT_A":
            self.draw_input(img, self.matrix_a, "", active_cursor, active_click)
        elif self.state == "INPUT_B":
            self.draw_input(img, self.matrix_b, "", active_cursor, active_click)
        elif self.state == "RESULT":
            self.draw_result(img, active_cursor, active_click)
            
        return img, clicked_action

    def draw_setup(self, img, cursor, is_click):
        # Panel: Configuration
        self.draw_panel(img, 40, 100, 780, 580)
        utils.draw_text_centered(img, "CONFIGURATION", cv2.FONT_HERSHEY_DUPLEX, 1.0, (100, 200, 255), 1, 430, 135)
        
        # Matrix A Config Card
        cx_a = 235
        # Background for A
        utils.draw_rounded_rectangle(img, (60, 160), (410, 440), (40, 40, 45), -1, 15)
        utils.draw_rounded_rectangle(img, (60, 160), (410, 440), (0, 100, 200), 2, 15)
        
        utils.draw_text_centered(img, "MATRIX A", cv2.FONT_HERSHEY_DUPLEX, 1.0, (255, 200, 100), 2, cx_a, 200)
        
        # Row Config
        utils.draw_text_centered(img, "Rows", cv2.FONT_HERSHEY_PLAIN, 1.4, (180, 180, 180), 1, cx_a, 260)
        utils.draw_text_centered(img, str(self.matrix_a_rows), cv2.FONT_HERSHEY_DUPLEX, 1.2, (255, 255, 255), 2, cx_a, 295)
        
        # Col Config
        utils.draw_text_centered(img, "Cols", cv2.FONT_HERSHEY_PLAIN, 1.4, (180, 180, 180), 1, cx_a, 355)
        utils.draw_text_centered(img, str(self.matrix_a_cols), cv2.FONT_HERSHEY_DUPLEX, 1.2, (255, 255, 255), 2, cx_a, 390)
        
        self.btn_a_r_minus.pos = (120, 270)
        self.btn_a_r_plus.pos = (310, 270)
        self.btn_a_c_minus.pos = (120, 365)
        self.btn_a_c_plus.pos = (310, 365)

        setup_btns_a = [self.btn_a_r_plus, self.btn_a_r_minus, self.btn_a_c_plus, self.btn_a_c_minus]
        for btn in setup_btns_a:
            if is_click and btn.is_over(cursor):
                btn.trigger_feedback()
                if btn == self.btn_a_r_plus: self.matrix_a_rows = min(50, self.matrix_a_rows + 1)
                elif btn == self.btn_a_r_minus: self.matrix_a_rows = max(1, self.matrix_a_rows - 1)
                elif btn == self.btn_a_c_plus: self.matrix_a_cols = min(50, self.matrix_a_cols + 1)
                elif btn == self.btn_a_c_minus: self.matrix_a_cols = max(1, self.matrix_a_cols - 1)
                self.update_matrix_dims()
            btn.draw(img, cursor)

        # Matrix B Config Card
        cx_b = 625
        # Background for B
        utils.draw_rounded_rectangle(img, (450, 160), (800, 440), (40, 40, 45), -1, 15)
        utils.draw_rounded_rectangle(img, (450, 160), (800, 440), (0, 100, 200), 2, 15)
        
        utils.draw_text_centered(img, "MATRIX B", cv2.FONT_HERSHEY_DUPLEX, 1.0, (100, 200, 255), 2, cx_b, 200)
        
        # Row Config
        utils.draw_text_centered(img, "Rows", cv2.FONT_HERSHEY_PLAIN, 1.4, (180, 180, 180), 1, cx_b, 260)
        utils.draw_text_centered(img, str(self.matrix_b_rows), cv2.FONT_HERSHEY_DUPLEX, 1.2, (255, 255, 255), 2, cx_b, 295)
        
        # Col Config
        utils.draw_text_centered(img, "Cols", cv2.FONT_HERSHEY_PLAIN, 1.4, (180, 180, 180), 1, cx_b, 355)
        utils.draw_text_centered(img, str(self.matrix_b_cols), cv2.FONT_HERSHEY_DUPLEX, 1.2, (255, 255, 255), 2, cx_b, 390)
        
        self.btn_b_r_minus.pos = (510, 270)
        self.btn_b_r_plus.pos = (700, 270)
        self.btn_b_c_minus.pos = (510, 365)
        self.btn_b_c_plus.pos = (700, 365)
        
        setup_btns_b = [self.btn_b_r_plus, self.btn_b_r_minus, self.btn_b_c_plus, self.btn_b_c_minus]
        for btn in setup_btns_b:
            if is_click and btn.is_over(cursor):
                btn.trigger_feedback()
                if btn == self.btn_b_r_plus: self.matrix_b_rows = min(50, self.matrix_b_rows + 1)
                elif btn == self.btn_b_r_minus: self.matrix_b_rows = max(1, self.matrix_b_rows - 1)
                elif btn == self.btn_b_c_plus: self.matrix_b_cols = min(50, self.matrix_b_cols + 1)
                elif btn == self.btn_b_c_minus: self.matrix_b_cols = max(1, self.matrix_b_cols - 1)
                self.update_matrix_dims()
            btn.draw(img, cursor)
        
        # Swap Button
        self.btn_swap.pos = (340, 460) 
        if is_click and self.btn_swap.is_over(cursor):
             self.btn_swap.trigger_feedback()
             self.swap_matrices()
        self.btn_swap.draw(img, cursor)

        # Panel: Operations
        self.draw_panel(img, 850, 100, 390, 580)
        utils.draw_text_centered(img, "OPERATIONS", cv2.FONT_HERSHEY_DUPLEX, 1.0, (100, 255, 100), 1, 1045, 140)

        for btn in self.op_buttons:
            if is_click and btn.is_over(cursor):
                btn.trigger_feedback()
                self.perform_operation(btn.text)
                self.state = "RESULT"
                self.load_scroll_state("RESUiLT")
            btn.draw(img, cursor)

    def draw_input(self, img, matrix, title, cursor, is_click):
        # Panel: Matrix Grid
        self.draw_panel(img, 40, 100, 780, 580)
        utils.draw_text_centered(img, title.upper(), cv2.FONT_HERSHEY_DUPLEX, 1.0, (100, 200, 255), 1, 430, 135)
        
        rows, cols = matrix.shape
        
        # Determine Cell Size
        max_w = 700 
        max_h = 480 
        
        c_size_w = (max_w - (cols - 1) * self.gap) // cols
        c_size_h = (max_h - (rows - 1) * self.gap) // rows
        optimal_size = min(c_size_w, c_size_h)
        optimal_size = min(85, max(45, optimal_size)) 
        
        grid_w = cols * optimal_size + (cols - 1) * self.gap
        grid_h = rows * optimal_size + (rows - 1) * self.gap
        
        # Calculate Start Positions
        grid_start_offset_x = 80
        grid_start_offset_y = 170

        # Handle Panning limits
        if grid_w > max_w:
             min_pan_x = -(grid_w - max_w)
             self.pan_offset_x = max(min_pan_x, min(0, self.pan_offset_x))
             start_x = int(grid_start_offset_x + self.pan_offset_x)
        else:
             self.pan_offset_x = 0
             start_x = int(grid_start_offset_x + (max_w - grid_w) // 2)

        if grid_h > max_h:
            min_pan_y = -(grid_h - max_h)
            self.pan_offset_y = max(min_pan_y, min(0, self.pan_offset_y))
            start_y = int(grid_start_offset_y + self.pan_offset_y)
        else:
            self.pan_offset_y = 0
            start_y = int(grid_start_offset_y + (max_h - grid_h) // 2)
        
        # --- Draw Frame Background (Viewport Area) ---
        cv2.rectangle(img, (80, 170), (80 + 700, 170 + 480), (30, 30, 35), -1)
        cv2.rectangle(img, (80, 170), (80 + 700, 170 + 480), (60, 60, 70), 1)

        # --- Draw Header Backgrounds (Sticky) ---
        # Corner (Top-Left)
        cv2.rectangle(img, (40, 130), (80, 170), (45, 45, 50), -1)
        cv2.line(img, (40, 130), (80, 170), (70, 70, 80), 1) # Diagonal visual
        cv2.rectangle(img, (40, 130), (80, 170), (70, 70, 80), 1)
        
        # Row Header Background (Left Strip)
        cv2.rectangle(img, (40, 170), (80, 170 + max_h), (35, 35, 40), -1)
        cv2.line(img, (80, 170), (80, 170 + max_h), (70, 70, 80), 1)
        cv2.line(img, (40, 170), (40, 170 + max_h), (70, 70, 80), 1)

        # Col Header Background (Top Strip)
        cv2.rectangle(img, (80, 130), (80 + 700, 170), (35, 35, 40), -1)
        cv2.line(img, (80, 170), (80 + 700, 170), (70, 70, 80), 1)
        cv2.line(img, (80, 130), (80 + 700, 130), (70, 70, 80), 1)

        # Vertical scrollbar
        if grid_h > max_h:
            track_x = 40 + 780 - 20
            track_y = grid_start_offset_y
            track_h = max_h
            
            # Draw Track
            cv2.rectangle(img, (track_x, track_y), (track_x + 10, track_y + track_h), (20, 20, 25), -1)

            self.scrollbar_h = max(30, (max_h / grid_h) * track_h)
            
            # Handle Drag Start
            if not self.is_dragging and is_click and cursor:
                cx, cy = cursor
                if track_x < cx < track_x + 15 and self.scrollbar_y < cy < self.scrollbar_y + self.scrollbar_h:
                    self.is_dragging = True
                    self.drag_offset_y = cy - self.scrollbar_y

            # Draw Handle
            scrollable_range = grid_h - max_h
            handle_move_range = max_h - self.scrollbar_h
            if scrollable_range > 0:
                 scroll_ratio = -self.pan_offset_y / scrollable_range
                 self.scrollbar_y = track_y + scroll_ratio * handle_move_range
            
            utils.draw_rounded_rectangle(img, (track_x, int(self.scrollbar_y)), (track_x + 10, int(self.scrollbar_y + self.scrollbar_h)), (100, 100, 120), -1, 4)

        # Horizontal Scrollbar
        if grid_w > max_w:
            track_y = 100 + 580 - 20
            track_x = grid_start_offset_x
            track_w = max_w

            # Draw Track
            cv2.rectangle(img, (track_x, track_y), (track_x + track_w, track_y + 10), (20, 20, 25), -1)

            self.scrollbar_w = max(30, (max_w / grid_w) * track_w)

            # Handle Drag Start
            if not self.is_dragging_h and is_click and cursor:
                cx, cy = cursor
                if track_y < cy < track_y + 15 and self.scrollbar_x < cx < self.scrollbar_x + self.scrollbar_w:
                    self.is_dragging_h = True
                    self.drag_offset_x = cx - self.scrollbar_x

            # Draw Handle
            scrollable_range = grid_w - max_w
            handle_move_range = max_w - self.scrollbar_w
            if scrollable_range > 0:
                 scroll_ratio = -self.pan_offset_x / scrollable_range
                 self.scrollbar_x = track_x + scroll_ratio * handle_move_range

            utils.draw_rounded_rectangle(img, (int(self.scrollbar_x), track_y), (int(self.scrollbar_x + self.scrollbar_w), track_y + 10), (100, 100, 120), -1, 4)
        
        # Draw Grid Cells & Headers
        vp_x, vp_y = 80, 170
        vp_w, vp_h = 700, max_h # Frame width
        grid_view = img[vp_y:vp_y+vp_h, vp_x:vp_x+vp_w]

        # Draw Axis Labels (Column Numbers) - Sticky Top
        for c in range(cols):
            bx = start_x + c * (optimal_size + self.gap)
            center_x = bx + optimal_size // 2
            
            # Check visibility
            if 80 < center_x < 80 + max_w:
                # Highlight if column is part of selected cell
                col_color = (180, 180, 180)
                if self.selected_cell and self.selected_cell[1] == c:
                    col_color = (0, 200, 255)
                    # Highlight background in header
                    cv2.rectangle(img, (bx, 135), (bx+optimal_size, 165), (50, 50, 60), -1)
                
                utils.draw_text_centered(img, str(c), cv2.FONT_HERSHEY_PLAIN, 1, col_color, 1, center_x, 155)

        # Draw Axis Labels (Row Numbers) - Sticky Left
        for r in range(rows):
            by = start_y + r * (optimal_size + self.gap)
            center_y = by + optimal_size // 2
            
            # Check visibility
            if 170 < center_y < 170 + max_h:
                # Highlight if row is part of selected cell
                row_color = (180, 180, 180)
                if self.selected_cell and self.selected_cell[0] == r:
                    row_color = (0, 200, 255)
                    cv2.rectangle(img, (45, by), (75, by+optimal_size), (50, 50, 60), -1)

                utils.draw_text_centered(img, str(r), cv2.FONT_HERSHEY_PLAIN, 1, row_color, 1, 60, center_y)

        for r in range(rows):
            for c in range(cols):
                bx = start_x + c * (optimal_size + self.gap)
                by = start_y + r * (optimal_size + self.gap)

                # Hit Testing uses GLOBAL coordinates
                is_selected = self.selected_cell == (r, c)
                
                if is_selected:
                    color = (0, 80, 160) # Brighter blue for selection
                    border_color = (100, 200, 255)
                    border_thick = 2
                else:
                    color = (40, 40, 45) # Slightly lighter background for cells
                    border_color = (60, 60, 70)
                    border_thick = 1
                
                if not self.pan_active and is_click and cursor:
                    cx, cy = cursor
                    if bx < cx < bx + optimal_size and by < cy < by + optimal_size:
                        # Only select if visible (roughly)
                        if 80 < cx < 80 + max_w and 170 < cy < 170 + max_h:
                            self.selected_cell = (r, c)
                            self.numpad_value = ""
                
                # Drawing uses LOCAL coordinates relative to viewport
                lbx = bx - vp_x
                lby = by - vp_y

                # Optimization: Skip if strictly outside viewport
                if lbx > vp_w or lbx + optimal_size < 0: continue
                if lby > vp_h or lby + optimal_size < 0: continue

                utils.draw_rounded_rectangle(grid_view, (lbx, lby), (lbx + optimal_size, lby + optimal_size), color, -1, 8)
                utils.draw_rounded_rectangle(grid_view, (lbx, lby), (lbx + optimal_size, lby + optimal_size), border_color, border_thick, 8)
                
                val = matrix[r, c]
                val_str = f"{val:.2f}".rstrip('0').rstrip('.')
                if val_str == "-0": val_str = "0"
                if val_str == "": val_str = "0"
                
                font_scale = 0.5 if optimal_size < 55 else 0.7
                utils.draw_text_centered(grid_view, val_str, cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), 1, lbx + optimal_size//2, lby + optimal_size//2)

        # Panel: Controls & Numpad
        self.draw_panel(img, 850, 100, 390, 580)
        
        # Tools
        if is_click and self.btn_clear_mat.is_over(cursor):
             self.btn_clear_mat.trigger_feedback()
             self.clear_matrix(self.active_matrix)
        self.btn_clear_mat.draw(img, cursor)
        
        if is_click and self.btn_identity.is_over(cursor):
             self.btn_identity.trigger_feedback()
             self.set_identity(self.active_matrix)
        self.btn_identity.draw(img, cursor)
        
        if is_click and self.btn_random.is_over(cursor):
             self.btn_random.trigger_feedback()
             self.random_burst_count = 7 # Trigger 7 times
             self.set_random(self.active_matrix) # First one immediate
        self.btn_random.draw(img, cursor)

        # Input Buffer
        buffer_area_x = 890
        buffer_area_y = 190
        utils.draw_rounded_rectangle(img, (buffer_area_x, buffer_area_y), (buffer_area_x + 350, buffer_area_y + 50), (25, 25, 30), -1, 10)
        utils.draw_rounded_rectangle(img, (buffer_area_x, buffer_area_y), (buffer_area_x + 350, buffer_area_y + 50), (80, 80, 90), 1, 10)
        
        disp_text = self.numpad_value + "|" if self.selected_cell else "Select Cell"
        text_col = (0, 255, 255) if self.selected_cell else (100, 100, 100)
        utils.draw_text_centered(img, disp_text, cv2.FONT_HERSHEY_DUPLEX, 0.9, text_col, 1, buffer_area_x + 175, buffer_area_y + 25)

        # Numpad
        self.draw_numpad(img, cursor, is_click)

    def draw_numpad(self, img, cursor, is_click):
        for btn in self.numpad_buttons:
            if is_click and btn.is_over(cursor):
                btn.trigger_feedback()
                txt = btn.text
                if txt.isdigit() or txt == ".":
                    self.numpad_value += txt
                elif txt == "-":
                    if self.numpad_value.startswith("-"):
                        self.numpad_value = self.numpad_value[1:]
                    else:
                        self.numpad_value = "-" + self.numpad_value
                elif txt == "DEL":
                    self.numpad_value = self.numpad_value[:-1]
                elif txt == "C":
                    self.numpad_value = ""
                elif txt == "Ent":
                    if self.numpad_value and self.selected_cell:
                        try:
                            val = float(self.numpad_value)
                            r, c = self.selected_cell
                            if self.state == "INPUT_A":
                                self.matrix_a[r, c] = val
                            else:
                                self.matrix_b[r, c] = val
                            self.numpad_value = ""
                            cols = self.matrix_a.shape[1] if self.state == "INPUT_A" else self.matrix_b.shape[1]
                            rows = self.matrix_a.shape[0] if self.state == "INPUT_A" else self.matrix_b.shape[0]
                            next_c = c + 1
                            next_r = r
                            if next_c >= cols:
                                next_c = 0
                                next_r += 1
                            if next_r < rows:
                                self.selected_cell = (next_r, next_c)
                        except ValueError:
                            pass
            btn.draw(img, cursor)

    def draw_result(self, img, cursor, is_click):
        # Panel: Result Matrix
        self.draw_panel(img, 40, 100, 780, 580)
        utils.draw_text_centered(img, "", cv2.FONT_HERSHEY_DUPLEX, 1.0, (100, 200, 255), 1, 430, 135)
        
        # Copy Buttons - Adjusted positions
        self.btn_copy_to_a.pos = (60, 620)
        self.btn_copy_to_b.pos = (260, 620)

        if is_click and self.btn_copy_to_a.is_over(cursor):
             self.btn_copy_to_a.trigger_feedback()
             self.copy_result_to("A")
        self.btn_copy_to_a.draw(img, cursor)
        
        if is_click and self.btn_copy_to_b.is_over(cursor):
             self.btn_copy_to_b.trigger_feedback()
             self.copy_result_to("B")
        self.btn_copy_to_b.draw(img, cursor)

        # Panel: Operations
        self.draw_panel(img, 850, 100, 390, 580)
        utils.draw_text_centered(img, "OPERATIONS", cv2.FONT_HERSHEY_DUPLEX, 1.0, (100, 255, 100), 1, 1045, 140)

        # Operations buttons
        for btn in self.op_buttons:
            if is_click and btn.is_over(cursor):
                btn.trigger_feedback()
                self.perform_operation(btn.text)
            btn.draw(img, cursor)

        if self.result_matrix is None:
            utils.draw_text_centered(img, "No Result Calculated", cv2.FONT_HERSHEY_SIMPLEX, 1.0, (100, 100, 255), 2, 430, 390)
            return

        if isinstance(self.result_matrix, str):
             utils.draw_text_centered(img, f"ERROR: {self.result_matrix}", cv2.FONT_HERSHEY_SIMPLEX, 1.0, (50, 50, 255), 2, 430, 390)
             return

        # Render Result Matrix
        rows, cols = self.result_matrix.shape
        max_w = 700
        max_h = 420
        
        c_size_w = (max_w - (cols - 1) * self.gap) // cols
        c_size_h = (max_h - (rows - 1) * self.gap) // rows
        optimal_size = min(c_size_w, c_size_h)
        optimal_size = min(85, max(45, optimal_size))
        
        grid_w = cols * optimal_size + (cols - 1) * self.gap
        grid_h = rows * optimal_size + (rows - 1) * self.gap
        
        # Calculate Start Positions
        grid_start_offset_x = 80
        grid_start_offset_y = 170

        # Handle Panning limits
        if grid_w > max_w:
             min_pan_x = -(grid_w - max_w)
             self.pan_offset_x = max(min_pan_x, min(0, self.pan_offset_x))
             start_x = int(grid_start_offset_x + self.pan_offset_x)
        else:
             self.pan_offset_x = 0
             start_x = int(grid_start_offset_x + (max_w - grid_w) // 2)

        if grid_h > max_h:
            min_pan_y = -(grid_h - max_h)
            self.pan_offset_y = max(min_pan_y, min(0, self.pan_offset_y))
            start_y = int(grid_start_offset_y + self.pan_offset_y)
        else:
            self.pan_offset_y = 0
            start_y = int(grid_start_offset_y + (max_h - grid_h) // 2)

        # --- Draw Frame Background (Viewport Area) ---
        # Darker background for the matrix content area
        cv2.rectangle(img, (80, 170), (80 + 700, 170 + 420), (30, 30, 35), -1)
        # Frame Border
        cv2.rectangle(img, (80, 170), (80 + 700, 170 + 420), (60, 60, 70), 1)

        # --- Draw Header Backgrounds (Sticky) ---
        # Corner (Top-Left)
        cv2.rectangle(img, (40, 130), (80, 170), (45, 45, 50), -1)
        cv2.line(img, (40, 130), (80, 170), (70, 70, 80), 1)
        cv2.rectangle(img, (40, 130), (80, 170), (70, 70, 80), 1)
        
        # Row Header Background (Left Strip)
        cv2.rectangle(img, (40, 170), (80, 170 + max_h), (35, 35, 40), -1)
        cv2.line(img, (80, 170), (80, 170 + max_h), (70, 70, 80), 1)
        cv2.line(img, (40, 170), (40, 170 + max_h), (70, 70, 80), 1)

        # Col Header Background (Top Strip)
        cv2.rectangle(img, (80, 130), (80 + 700, 170), (35, 35, 40), -1)
        cv2.line(img, (80, 170), (80 + 700, 170), (70, 70, 80), 1)
        cv2.line(img, (80, 130), (80 + 700, 130), (70, 70, 80), 1)

        # Vertical scrollbar
        if grid_h > max_h:
            track_x = 40 + 780 - 20
            track_y = grid_start_offset_y
            track_h = max_h
            # Track
            cv2.rectangle(img, (track_x, track_y), (track_x + 10, track_y + track_h), (20, 20, 25), -1)
            
            self.scrollbar_h = max(30, (max_h / grid_h) * track_h)
            if not self.is_dragging and is_click and cursor:
                cx, cy = cursor
                if track_x < cx < track_x + 15 and self.scrollbar_y < cy < self.scrollbar_y + self.scrollbar_h:
                    self.is_dragging = True
                    self.drag_offset_y = cy - self.scrollbar_y
            
            scrollable_range = grid_h - max_h
            handle_move_range = max_h - self.scrollbar_h
            if scrollable_range > 0:
                 scroll_ratio = -self.pan_offset_y / scrollable_range
                 self.scrollbar_y = track_y + scroll_ratio * handle_move_range
            
            # Handle
            utils.draw_rounded_rectangle(img, (track_x, int(self.scrollbar_y)), (track_x + 10, int(self.scrollbar_y + self.scrollbar_h)), (100, 100, 120), -1, 4)

        # Horizontal Scrollbar
        if grid_w > max_w:
            track_y = 100 + 580 - 20
            track_x = grid_start_offset_x
            track_w = max_w
            # Track
            cv2.rectangle(img, (track_x, track_y), (track_x + track_w, track_y + 10), (20, 20, 25), -1)
            
            self.scrollbar_w = max(30, (max_w / grid_w) * track_w)
            if not self.is_dragging_h and is_click and cursor:
                cx, cy = cursor
                if track_y < cy < track_y + 15 and self.scrollbar_x < cx < self.scrollbar_x + self.scrollbar_w:
                    self.is_dragging_h = True
                    self.drag_offset_x = cx - self.scrollbar_x
            
            scrollable_range = grid_w - max_w
            handle_move_range = max_w - self.scrollbar_w
            if scrollable_range > 0:
                 scroll_ratio = -self.pan_offset_x / scrollable_range
                 self.scrollbar_x = track_x + scroll_ratio * handle_move_range
            
            # Handle
            utils.draw_rounded_rectangle(img, (int(self.scrollbar_x), track_y), (int(self.scrollbar_x + self.scrollbar_w), track_y + 10), (100, 100, 120), -1, 4)

        # --- Draw Grid Viewport ---
        vp_x, vp_y = 80, 170
        vp_w, vp_h = 740, max_h
        grid_view = img[vp_y:vp_y+vp_h, vp_x:vp_x+vp_w]
        
        # Draw Axis Labels (Column Numbers)
        for c in range(cols):
            bx = start_x + c * (optimal_size + self.gap)
            center_x = bx + optimal_size // 2
            
            if 80 < center_x < 80 + max_w:
                 # Header BG
                 cv2.rectangle(img, (bx, 135), (bx + optimal_size, 165), (50, 50, 60), -1, cv2.LINE_AA)
                 utils.draw_text_centered(img, str(c), cv2.FONT_HERSHEY_PLAIN, 1, (200, 200, 200), 1, center_x, 155)

        # Draw Axis Labels (Row Numbers)
        for r in range(rows):
            by = start_y + r * (optimal_size + self.gap)
            center_y = by + optimal_size // 2
            
            if 160 < center_y < 160 + max_h:
                 utils.draw_text_centered(img, str(r), cv2.FONT_HERSHEY_PLAIN, 1, (200, 200, 200), 1, 60, center_y)
        
        # Draw Cells
        for r in range(rows):
            for c in range(cols):
                bx = start_x + c * (optimal_size + self.gap)
                by = start_y + r * (optimal_size + self.gap)
                
                lbx = bx - vp_x
                lby = by - vp_y

                if lbx > vp_w or lbx + optimal_size < 0: continue
                if lby > vp_h or lby + optimal_size < 0: continue
                
                utils.draw_rounded_rectangle(grid_view, (lbx, lby), (lbx + optimal_size, lby + optimal_size), (40, 50, 60), -1, 8)
                utils.draw_rounded_rectangle(grid_view, (lbx, lby), (lbx + optimal_size, lby + optimal_size), (100, 150, 200), 1, 8)
                
                val = self.result_matrix[r, c]
                val_str = f"{val:.2f}".rstrip('0').rstrip('.')
                if val_str == "": val_str = "0"
                if val_str == "-0": val_str = "0"
                
                font_scale = 0.5 if optimal_size < 55 else 0.7
                utils.draw_text_centered(grid_view, val_str, cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), 1, lbx + optimal_size//2, lby + optimal_size//2)

    def swap_matrices(self):
        self.matrix_a, self.matrix_b = self.matrix_b, self.matrix_a
        self.matrix_a_rows, self.matrix_b_rows = self.matrix_b_rows, self.matrix_a_rows
        self.matrix_a_cols, self.matrix_b_cols = self.matrix_b_cols, self.matrix_a_cols
        
    def clear_matrix(self, target):
        if target == "A": self.matrix_a = np.zeros((self.matrix_a_rows, self.matrix_a_cols))
        else: self.matrix_b = np.zeros((self.matrix_b_rows, self.matrix_b_cols))

    def set_identity(self, target):
        if target == "A": self.matrix_a = np.eye(self.matrix_a_rows, self.matrix_a_cols)
        else: self.matrix_b = np.eye(self.matrix_b_rows, self.matrix_b_cols)
             
    def set_random(self, target):
        if target == "A": self.matrix_a = np.random.randint(-9, 10, size=(self.matrix_a_rows, self.matrix_a_cols)).astype(float)
        else: self.matrix_b = np.random.randint(-9, 10, size=(self.matrix_b_rows, self.matrix_b_cols)).astype(float)

    def copy_result_to(self, target):
        if self.result_matrix is None or isinstance(self.result_matrix, str): return
        rows, cols = self.result_matrix.shape
        if target == "A":
            self.matrix_a_rows, self.matrix_a_cols = rows, cols
            self.matrix_a = self.result_matrix.copy()
        else:
            self.matrix_b_rows, self.matrix_b_cols = rows, cols
            self.matrix_b = self.result_matrix.copy()

    def perform_operation(self, op):
        try:
            if op == "A + B":
                if self.matrix_a.shape != self.matrix_b.shape: self.result_matrix = "Dimension Mismatch"
                else: self.result_matrix = self.matrix_a + self.matrix_b
            elif op == "A - B":
                if self.matrix_a.shape != self.matrix_b.shape: self.result_matrix = "Dimension Mismatch"
                else: self.result_matrix = self.matrix_a - self.matrix_b
            elif op == "A * B":
                if self.matrix_a.shape[1] != self.matrix_b.shape[0]: self.result_matrix = "Cols A != Rows B"
                else: self.result_matrix = np.dot(self.matrix_a, self.matrix_b)
            elif op == "Det(A)":
                if self.matrix_a.shape[0] != self.matrix_a.shape[1]: self.result_matrix = "Not Square"
                else: self.result_matrix = np.array([[np.linalg.det(self.matrix_a)]])
            elif op == "Inv(A)":
                if self.matrix_a.shape[0] != self.matrix_a.shape[1]: self.result_matrix = "Not Square"
                else:
                    try: self.result_matrix = np.linalg.inv(self.matrix_a)
                    except np.linalg.LinAlgError: self.result_matrix = "Singular Matrix"
            elif op == "Trans(A)": self.result_matrix = self.matrix_a.T
            elif op == "Rank(A)": self.result_matrix = np.array([[np.linalg.matrix_rank(self.matrix_a)]])
            elif op == "Trace(A)": self.result_matrix = np.array([[np.trace(self.matrix_a)]])
        except Exception as e:
            self.result_matrix = f"Error: {str(e)}"

matrix_calculator_instance = MatrixCalculatorApp()