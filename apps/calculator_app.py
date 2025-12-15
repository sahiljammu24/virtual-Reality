import cv2
import time
import math
import sys
import os
import re
import random
from decimal import Decimal, getcontext
from mpmath import mp

# Set the precision
mp.dps = 50005  # 50000 digits plus padding

# Calculate and print pi
pi_value = mp.pi

# Increase integer string conversion limit for large numbers
sys.set_int_max_str_digits(50005)
# Set Decimal precision
getcontext().prec = 50005

# Add the parent directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import utils
from utils import Theme # Import Theme
import cvzone  # Added for HandDetector
from cvzone.HandTrackingModule import HandDetector  # Added for HandDetector


class CalculatorApp:
    def __init__(self):
        self.equation = ""
        self.result = ""
        self.last_result = 0.0
        self.prev_mouse_click = False  # Debounce state

        # Scroll state
        self.scroll_offset = 0
        self.prev_cursor_y = 0
        self.is_dragging = False
        self.last_scroll_time = 0  # For hold-to-scroll

        # Dimensions
        self.btn_w = 100
        self.btn_h = 70
        self.gap = 20 # Increased gap for floating look

        cols = 7
        rows = 5

        self.calc_width = cols * self.btn_w + (cols - 1) * self.gap + 40  # padding
        screen_width = 1280
        self.start_x = (screen_width - self.calc_width) // 2
        self.start_y = 200 

        self.display_rect = (self.start_x, 40, self.calc_width, 150)

        # UI Colors (BGR)
        self.col_display_bg = (25, 25, 30) 
        self.col_display_border = (60, 60, 70)
        self.col_text_display = (240, 240, 245)
        
        self.col_btn_num = (45, 45, 55)      # Slightly Darker Grey for cards
        self.col_btn_op = (0, 100, 200)      # Richer Blue
        self.col_btn_func = (65, 65, 75)     # Medium Grey
        self.col_btn_danger = (50, 50, 180)  # Deep Red
        self.col_btn_equal = (50, 140, 30)   # Deep Green
        self.col_btn_misc = (90, 90, 100)    # Lighter Grey

        # Layout: Standard + Sci + Logic
        labels = [
            ["C", "DEL", "(", ")", "/", "Info", "Graph"],
            ["7", "8", "9", "*", "sqrt", "log", "x"],
            ["4", "5", "6", "-", "^", "sin", "Table"],
            ["1", "2", "3", "+", "pi", "cos"],
            ["0", ".", "%", "=", "e", "tan"]
        ]

        self.button_list = []
        for r, row in enumerate(labels):
            for c, label in enumerate(row):
                if not label: continue
                x = self.start_x + 20 + c * (self.btn_w + self.gap)
                y = self.start_y + r * (self.btn_h + self.gap)

                # Color Logic
                color = self.col_btn_num
                if label in ["C", "DEL"]:
                    color = self.col_btn_danger
                elif label in ["Graph", "Table", "Info"]:
                    color = self.col_btn_misc
                elif label in ["/", "*", "-", "+", "^", "sqrt", "%", "x"]:
                    color = self.col_btn_op
                elif label in ["(", ")", "pi", "e", "log", "in", "sin", "cos", "tan"]:
                    color = self.col_btn_func
                elif label == "=":
                    color = self.col_btn_equal
                else:
                    color = self.col_btn_num

                # Add a larger radius for the floating card look
                self.button_list.append(utils.Button((x, y), (self.btn_w, self.btn_h), label, color=color, text_color=self.col_text_display, radius=15))

        # Scroll Buttons (Discreetly placed)
        scroll_btn_w = 40
        scroll_btn_h = 60
        scroll_btn_x = self.start_x + self.calc_width - scroll_btn_w - 5
        disp_y = self.display_rect[1]
        disp_h = self.display_rect[3]

        # Use symbols or icons for scroll
        self.btn_up = utils.Button((scroll_btn_x, disp_y + 10), (scroll_btn_w, scroll_btn_h), "^", color=self.col_btn_func, text_color=self.col_text_display)
        self.btn_down = utils.Button((scroll_btn_x, disp_y + disp_h - scroll_btn_h - 10), (scroll_btn_w, scroll_btn_h), "v", color=self.col_btn_func, text_color=self.col_text_display)

        # Math Scope for Eval - Decimal Compatible
        self.math_scope = {
            "log": lambda x: Decimal(x).log10(),
            "ln": lambda x: Decimal(x).ln(),
            "sqrt": lambda x: Decimal(x).sqrt(),
            "sin": lambda x: math.sin(float(x)),  # Fallback to float for trig
            "cos": lambda x: math.cos(float(x)),
            "tan": lambda x: math.tan(float(x)),
            "pi": pi_value,
            "e": Decimal(
                '2.718281828459045235360287471352662497757247093699959574966967627724076630353547594571382178525166427427466391932003059921817413596629043572900334295260595630738132328627943490763233829880753195251019011573834187930702154089149934884167509244761460668082264800168477411853742345442437107539077744992069551702761838606260813959952966904646794692742411320739943444473855562090454319614772328876403062635939279932596542848554226171766993'),
            "Decimal": Decimal
        }

    def run(self, img, cursor, is_click, mouse_pos=None, mouse_click=False, is_hand_held=False):
        # Determine active input source
        active_cursor = cursor
        active_click = is_click

        if mouse_pos:
            if mouse_click:
                # Mouse is clicking - prioritize mouse
                active_cursor = mouse_pos
                if not self.prev_mouse_click:
                    active_click = True  # Rising edge
                else:
                    active_click = False  # Held down
            elif cursor is None:
                # No hand detected, but mouse is present - use mouse for hover
                active_cursor = mouse_pos
            # Else: Hand is present and mouse is not clicking -> Use Hand (default)

        self.prev_mouse_click = mouse_click

        # Geometry
        x, y, w, h = self.display_rect
        display_inner_x = x
        display_inner_y = y
        display_inner_w = w
        display_inner_h = h

        # Scroll Interaction
        # Check for hold (continuous click)
        is_holding = is_hand_held or (mouse_pos and mouse_click)

        if active_cursor and is_holding:
            cx, cy = active_cursor

            # Check if inside display
            is_inside = (display_inner_x < cx < display_inner_x + display_inner_w) and \
                        (display_inner_y < cy < display_inner_y + display_inner_h)

            if self.is_dragging:
                # Continue dragging even if we wander out, as long as we hold
                dy = cy - self.prev_cursor_y
                self.scroll_offset -= dy
                self.prev_cursor_y = cy

                # Disable button clicking if dragging
                active_click = False
            elif is_inside:
                # Start dragging
                self.is_dragging = True
                self.prev_cursor_y = cy

                # Consume the click so we don't trigger anything else (though unlikely inside display)
                active_click = False
        else:
            self.is_dragging = False

        # Hold to Scroll (Up/Down Buttons)
        if active_cursor and is_holding:
            current_time = time.time()
            if current_time - self.last_scroll_time > 0.05:  # Rapid scroll speed
                if self.btn_up.is_over(active_cursor):
                    self.btn_up.trigger_feedback()
                    self.scroll_offset -= 80
                    self.last_scroll_time = current_time
                elif self.btn_down.is_over(active_cursor):
                    self.btn_down.trigger_feedback()
                    self.scroll_offset += 80
                    self.last_scroll_time = current_time

        clicked_this_frame = None
        if active_click:
            for button in self.button_list:
                if button.is_over(active_cursor):
                    button.trigger_feedback()
                    
                    txt = button.text
                    clicked_this_frame = "clicked"

                    if txt == "C":
                        self.equation = ""
                        self.result = ""
                        self.scroll_offset = 0
                    elif txt == "Graph":
                        clicked_this_frame = "graph_app"
                    elif txt == "Table":
                        clicked_this_frame = "table_app"
                    elif txt == "DEL":
                        if self.equation.endswith("**"):
                            self.equation = self.equation[:-2]
                        elif self.equation.endswith("pi"):
                            self.equation = self.equation[:-2]
                        elif self.equation.endswith("e"):
                            self.equation = self.equation[:-1]  # 'e' is one char
                        elif self.equation.endswith("sqrt("):
                            self.equation = self.equation[:-5]
                        elif self.equation.endswith("log("):
                            self.equation = self.equation[:-4]
                        elif self.equation.endswith("ln(") or self.equation.endswith("sin(") or self.equation.endswith(
                                "cos(") or self.equation.endswith("tan(") or self.equation.endswith("in("):
                            self.equation = self.equation[:-3]
                        else:
                            self.equation = self.equation[:-1]
                    elif txt == "=":
                        self.evaluate_expression()
                        self.scroll_offset = 0
                    elif txt in ["log", "in", "sqrt", "sin", "cos", "tan"]:
                        func_name = txt if txt != "in" else "ln"
                        if self.equation and self.equation[-1] in "0123456789)ie":
                            self.equation += "*"
                        self.equation += func_name + "("
                    elif txt == "^":
                        # Support Ans for power operator
                        if self.result and not self.equation:
                            if self.result not in ["Error", "Infinity", "Div by Zero", "Invalid Format", "Unknown Func",
                                                   "Too Large", "Math Error", "Empty Args", "True", "False", "Int Req"]:
                                self.equation = str(self.result)
                                self.result = ""

                        if self.equation and self.equation[-1] not in ["+", "-", "*", "/", "(", "%"]:
                            self.equation += "**"
                    elif txt == "(":
                        if self.equation and self.equation[-1] in "0123456789)ie":
                            self.equation += "*"
                        self.equation += txt
                    elif txt in ["pi", "e", "x"]:
                        if self.equation and self.equation[-1] in "0123456789)iex":
                            self.equation += "*"
                        self.equation += txt
                    elif txt == "Info":
                        self.evaluate_expression()
                        current_errors = ["Error", "Infinity", "Div by Zero", "Invalid Format", "Unknown Func",
                                          "Too Large", "Math Error", "Empty Args", "True", "False", "Int Req"]
                        if self.result and self.result not in current_errors:
                            try:
                                val_dec = Decimal(self.result)
                                if val_dec % 1 == 0:
                                    parts = []
                                    if val_dec > 0:
                                        parts.append("Pos")
                                    elif val_dec < 0:
                                        parts.append("Neg")
                                    else:
                                        parts.append("Zero")

                                    if val_dec % 2 == 0:
                                        parts.append("Even")
                                    else:
                                        parts.append("Odd")

                                    # Prime/Comp (No Limit)
                                    val_int = int(val_dec)
                                    if val_int > 1:
                                        if self.check_prime(val_int):
                                            parts.append("Prime")
                                        else:
                                            parts.append("Comp")

                                    self.result = ", ".join(parts)
                                else:
                                    self.result = "Int Req"
                            except Exception:
                                self.result = "Error"
                    else:
                        error_msgs = ["Div by Zero", "Invalid Format", "Unknown Func", "Too Large", "Math Error",
                                      "Error", "Empty Args", "True", "False", "Int Req"]
                        if self.result:
                            if self.result not in error_msgs and txt in ["+", "-", "*", "/", "%"]:
                                self.equation = str(self.result)
                            else:
                                self.equation = ""
                            self.result = ""
                        eq = self.equation
                        is_op = txt in ["+", "-", "*", "/", "%"]
                        if is_op:
                            if not eq:
                                if txt == "-": self.equation += txt
                            else:
                                last = eq[-1]
                                if last in ["+", "-", "*", "/", "%"]:
                                    if txt == "-" and last in ["*", "/"]:
                                        self.equation += txt
                                    else:
                                        self.equation = eq[:-1] + txt
                                elif last == "(":
                                    if txt == "-": self.equation += txt
                                else:
                                    self.equation += txt
                        elif txt == ".":
                            separators = ["+", "-", "*", "/", "%", "(", ")"]
                            temp_eq = eq
                            for sep in separators:
                                temp_eq = temp_eq.replace(sep, " ")
                            last_segment = temp_eq.split(" ")[-1]
                            if "." not in last_segment:
                                self.equation += txt
                        else:
                            if txt.isdigit() and eq and eq[-1] in ")ie":
                                self.equation += "*"
                            self.equation += txt
                    break

        # --- Draw UI ---
        
        # 1. Main Background Panel
        pad = 20
        body_h = 5 * (self.btn_h + self.gap) + pad * 2
        
        # Main Panel
        utils.draw_rounded_rectangle(img, (x, y), (x + w, self.start_y + body_h), Theme.BACKGROUND, -1, 20)
        
        # 2. Display Area
        # Display Background
        utils.draw_rounded_rectangle(img, (display_inner_x, display_inner_y),
                                     (display_inner_x + display_inner_w, display_inner_y + display_inner_h),
                                     self.col_display_bg, -1, 15)
        # Display Border
        utils.draw_rounded_rectangle(img, (display_inner_x, display_inner_y),
                                     (display_inner_x + display_inner_w, display_inner_y + display_inner_h),
                                     self.col_display_border, 2, 15)

        # Right Align Text
        font_eq = cv2.FONT_HERSHEY_SIMPLEX

        # Format Equation
        raw_eq_str = self.equation.replace("**", "^")

        # Unified Display Logic
        final_text = self.result if self.result else (raw_eq_str if raw_eq_str else "0")

        if self.result:
            final_text = self.format_number_system(final_text)
        elif raw_eq_str and any(op in raw_eq_str for op in "+-*/^"):
            pass
        else:
            final_text = self.format_number_system(final_text)

        font_eq = cv2.FONT_HERSHEY_SIMPLEX
        max_text_w = display_inner_w - 70
        text_color = self.col_text_display

        # Multi-stage scaling for single line
        final_scale = None
        final_thick = 2

        for try_scale, try_thick in [(3.0, 3), (2.5, 2), (1.8, 2)]:
            size_try = cv2.getTextSize(final_text, font_eq, try_scale, try_thick)[0]
            if size_try[0] <= max_text_w:
                final_scale = try_scale
                final_thick = try_thick
                break

        force_wrap = len(final_text) > 30

        if final_scale is not None and not force_wrap:
            size_single = cv2.getTextSize(final_text, font_eq, final_scale, final_thick)[0]
            text_x = display_inner_x + display_inner_w - size_single[0] - 60
            text_y = display_inner_y + 110
            cv2.putText(img, final_text, (text_x, text_y), font_eq, final_scale, text_color, final_thick, cv2.LINE_AA)
        else:
            # Wrap & Scale Logic
            length = len(final_text)
            if length > 120:
                scale_wrap, thick_wrap = 0.7, 1
            elif length > 80:
                scale_wrap, thick_wrap = 0.9, 1
            elif length > 50:
                scale_wrap, thick_wrap = 1.1, 2
            elif length > 25:
                scale_wrap, thick_wrap = 1.4, 2
            else:
                scale_wrap, thick_wrap = 1.8, 2

            (w_ex, h_ex), b_ex = cv2.getTextSize("0", font_eq, scale_wrap, thick_wrap)
            line_height = h_ex + b_ex + 10

            wrapped_lines = []
            
            # Split by explicit newlines first
            explicit_lines = final_text.split('\n')
            
            for logical_line in explicit_lines:
                current_line = ""
                if not logical_line:
                    wrapped_lines.append("")
                    continue
                    
                for char in logical_line:
                    test_line = current_line + char
                    w_test = cv2.getTextSize(test_line, font_eq, scale_wrap, thick_wrap)[0][0]
                    if w_test > max_text_w:
                        wrapped_lines.append(current_line)
                        current_line = char
                    else:
                        current_line = test_line
                wrapped_lines.append(current_line)

            # Scroll & Rendering
            total_text_h = len(wrapped_lines) * line_height
            max_scroll = max(0, total_text_h - display_inner_h + 20)

            # Clamp scroll
            self.scroll_offset = max(0, min(self.scroll_offset, max_scroll))

            # Render lines
            start_draw_y = display_inner_y + 40  # Top padding

            for i, line in enumerate(wrapped_lines):
                line_y = start_draw_y + i * line_height - self.scroll_offset

                # Draw only if visible (strict clipping)
                text_top = line_y - h_ex
                text_bottom = line_y + b_ex

                if (text_bottom > display_inner_y + 5) and (
                        text_top < display_inner_y + display_inner_h - 5): # 5px buffer
                    size_l = cv2.getTextSize(line, font_eq, scale_wrap, thick_wrap)[0]
                    tx = display_inner_x + display_inner_w - size_l[0] - 60
                    cv2.putText(img, line, (tx, int(line_y)), font_eq, scale_wrap, text_color, thick_wrap, cv2.LINE_AA)

            # Draw Scrollbar
            if max_scroll > 0:
                bar_x = display_inner_x + display_inner_w - 8
                bar_w_dim = 6
                ratio = display_inner_h / max(total_text_h + 40, display_inner_h)
                bar_h_dim = max(30, int(display_inner_h * ratio))
                scroll_ratio = self.scroll_offset / max_scroll if max_scroll > 0 else 0
                available_bar_travel = display_inner_h - bar_h_dim - 10
                bar_y = display_inner_y + 5 + int(scroll_ratio * available_bar_travel)

                # Modern rounded scrollbar
                utils.draw_rounded_rectangle(img, (bar_x, bar_y), (bar_x + bar_w_dim, bar_y + bar_h_dim), (100, 100, 110), -1, 3)

        # Draw Length Indicator (if needed)
        if final_text:
            clean_text = re.sub(r'\D', '', final_text)
            actual_length = len(clean_text)

            if actual_length > 15: # Only show if length is significant
                if actual_length > 50000:
                    len_text = f"Digits: 50000+"
                else:
                    len_text = f"Digits: {actual_length}"

                utils.draw_text_centered(img, len_text, font_eq, 0.7, (150, 150, 160), 1, x + w//2, self.start_y + body_h + 20)

        # Draw buttons
        for button in self.button_list:
            button.draw(img, active_cursor)

        self.btn_up.draw(img, active_cursor)
        self.btn_down.draw(img, active_cursor)

        return img, clicked_this_frame

    def evaluate_expression(self):
        try:
            # Basic cleanup
            expr = self.equation
            if not expr: return

            # Auto-close parentheses
            open_count = expr.count('(')
            close_count = expr.count(')')
            if open_count > close_count:
                expr += ')' * (open_count - close_count)

            # Fix implicit multiplication? e.g. 2(3) -> 2*(3). Maybe too complex for now.

            # Wrap numbers in Decimal for high precision
            # Use regex to find integer or float numbers and wrap them
            # Careful not to wrap numbers already inside strings if any (unlikely here)
            # Pattern matches digits optionally followed by .digits
            expr_decimal = re.sub(r'(?<![a-zA-Z_])(\d+(\.\d*)?)', r"Decimal('\1')", expr)

            # Safe Eval with updated scope
            res = eval(expr_decimal, {"__builtins__": None}, self.math_scope)

            # Format result
            # Decimal objects convert nicely to string
            if isinstance(res, (float, Decimal)):
                # Check if integer value
                if res % 1 == 0:
                    self.result = str(int(res))
                    self.last_result = int(res)
                else:
                    self.result = str(res)  # Show full precision
                    self.last_result = res
            else:
                self.result = str(res)
                self.last_result = res

            self.equation = ""  # Clear equation to show result cleanly

        except ZeroDivisionError:
            self.result = "Infinity"
        except SyntaxError:
            self.result = "Invalid Format"
        except NameError:
            self.result = "Unknown Func"
        except OverflowError:
            self.result = "Too Large"
        except ValueError:
            self.result = "Math Error"
        except TypeError:
            self.result = "Empty Args"
        except Exception as e:
            print(f"Calc Error: {e}")
            self.result = "Error"

    def check_prime(self, n, k=5):
        if n <= 1: return False
        if n <= 3: return True
        if n % 2 == 0: return False

        # Find r and d such that n - 1 = 2^r * d
        r, d = 0, n - 1
        while d % 2 == 0:
            r += 1
            d //= 2

        for _ in range(k):
            a = random.randint(2, n - 2)
            x = pow(a, d, n)
            if x == 1 or x == n - 1:
                continue
            for _ in range(r - 1):
                x = pow(x, 2, n)
                if x == n - 1:
                    break
            else:
                return False
        return True

    def format_number_system(self, n_str):
        try:
            float(n_str)
            if "." in n_str:
                integer_part, decimal_part = n_str.split(".")
            else:
                integer_part, decimal_part = n_str, ""
            sign = ""
            if integer_part.startswith("-"):
                sign = "-"
                integer_part = integer_part[1:]
            if not integer_part.isdigit(): return n_str
            if len(integer_part) <= 3:
                formatted_int = integer_part
            else:
                last3 = integer_part[-3:]
                rest = integer_part[:-3]
                groups = []
                while rest:
                    groups.append(rest[-2:])
                    rest = rest[:-2]
                groups.reverse()
                formatted_int = ",".join(groups) + "," + last3
            result = sign + formatted_int
            if decimal_part: result += "." + decimal_part
            return result
        except ValueError:
            return n_str
        except Exception:
            return n_str


calculator_app_instance = CalculatorApp()


def draw_custom_cursor(img, cursor_pos, index_tip_pos, thumb_tip_pos):
    cx, cy = int(cursor_pos[0]), int(cursor_pos[1])
    x1, y1 = index_tip_pos
    x2, y2 = thumb_tip_pos
    cv2.circle(img, (x1, y1), 8, (0, 0, 0), -1, cv2.LINE_AA)
    cv2.circle(img, (x1, y1), 8, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.circle(img, (x1, y1), 3, (255, 255, 255), -1, cv2.LINE_AA)
    cv2.circle(img, (x2, y2), 8, (0, 0, 0), -1, cv2.LINE_AA)
    cv2.circle(img, (x2, y2), 8, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.circle(img, (x2, y2), 3, (255, 255, 255), -1, cv2.LINE_AA)
    cross_size = 12
    cv2.circle(img, (cx, cy), 5, (0, 0, 0), -1, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), 3, (255, 255, 255), -1, cv2.LINE_AA)
    cv2.line(img, (cx - cross_size, cy), (cx + cross_size, cy), (0, 0, 0), 6, cv2.LINE_AA)
    cv2.line(img, (cx, cy - cross_size), (cx, cy + cross_size), (0, 0, 0), 6, cv2.LINE_AA)
    cv2.line(img, (cx - cross_size, cy), (cx + cross_size, cy), (255, 255, 255), 2, cv2.LINE_AA)
    cv2.line(img, (cx, cy - cross_size), (cx, cy + cross_size), (255, 255, 255), 2, cv2.LINE_AA)
