import cv2
import time
import math
import utils

class CalculatorApp:
    def __init__(self):
        self.equation = ""
        self.result = ""
        self.last_result = 0.0
        
        # Dimensions
        self.btn_w = 100
        self.btn_h = 70
        self.gap = 15
        
        cols = 5
        rows = 5
        
        self.calc_width = cols * self.btn_w + (cols - 1) * self.gap + 40 # padding
        screen_width = 1280
        self.start_x = (screen_width - self.calc_width) // 2
        self.start_y = 200
        
        self.display_rect = (self.start_x, 40, self.calc_width, 150)

        # Layout: Standard + Basic Sci (No Trig)
        # Row 0: Clear/Del/Parens/Div
        # Row 1: Num/Mult/Sqrt
        # Row 2: Num/Sub/Pow
        # Row 3: Num/Add/Pi
        # Row 4: Num/Mod/Eq/E
        
        labels = [
            ["C", "DEL", "(", ")", "/"],
            ["7", "8", "9", "*", "sqrt"],
            ["4", "5", "6", "-", "^"],
            ["1", "2", "3", "+", "pi"],
            ["0", ".", "%", "=", "e"]
        ]

        self.button_list = []
        for r, row in enumerate(labels):
            for c, label in enumerate(row):
                x = self.start_x + 20 + c * (self.btn_w + self.gap)
                y = self.start_y + r * (self.btn_h + self.gap)
                
                # Color Logic (BGR)
                if label in ["C", "DEL"]:
                    color = (50, 50, 200) # Red
                elif label == "=":
                    color = (0, 200, 0) # Green
                elif label in ["/", "*", "-", "+", "(", ")", "^", "sqrt", "%"]:
                    if label in ["sqrt", "^"]:
                        color = (100, 100, 0) # Cyan/Teal (Scientific)
                    else:
                        color = (0, 140, 255) # Orange (Operators)
                elif label in ["pi", "e"]:
                     color = (100, 50, 100) # Purple
                else:
                    color = (60, 60, 60) # Dark Grey (Numbers)
                
                self.button_list.append(utils.Button((x, y), (self.btn_w, self.btn_h), label, color=color))

        # Math Scope for Eval
        self.math_scope = {
            "log": math.log10,
            "ln": math.log,
            "sqrt": math.sqrt,
            "pi": math.pi,
            "e": math.e
        }

    def run(self, img, cursor, is_click):
        clicked_this_frame = False
        if is_click:
            for button in self.button_list:
                if button.is_over(cursor):
                    button.trigger_feedback()
                    clicked_this_frame = True
                    
                    txt = button.text
                    
                    if txt == "C":
                        self.equation = ""
                        self.result = ""
                    elif txt == "DEL":
                        self.equation = self.equation[:-1]
                    elif txt == "=":
                        self.evaluate_expression()
                    elif txt in ["log", "ln", "sqrt"]:
                        self.equation += txt + "("
                    elif txt == "^":
                        self.equation += "**"
                    else:
                        # Logic to handle auto-clearing result if typing new number (but not op)
                        # Simple version: just append.
                        if self.result and self.result not in ["Error", "DivByZero"] and txt in ["+", "-", "*", "/", "**", "%"]:
                             self.equation = str(self.result) + txt # Use previous result only explicitly if operator is pressed
                             self.result = ""
                        elif self.result: # If typing number/func after result, clear result
                             self.result = ""
                             self.equation += txt
                        else:
                             self.equation += txt
                    break 

        # Draw calculator background
        pad = 20
        x, y, w, h = self.display_rect
        body_h = 5 * (self.btn_h + self.gap) + pad * 2
        utils.draw_rounded_rectangle(img, (x, y), (x + w, self.start_y + body_h), (30, 30, 30), -1, 20)
        utils.draw_rounded_rectangle(img, (x, y), (x + w, self.start_y + body_h), (100, 100, 100), 2, 20)

        # Draw Display Screen
        display_inner_x = x + 15
        display_inner_y = y + 15
        display_inner_w = w - 30
        display_inner_h = h - 30
        utils.draw_rounded_rectangle(img, (display_inner_x, display_inner_y), (display_inner_x + display_inner_w, display_inner_y + display_inner_h), (230, 240, 230), -1, 10)
        
        # Right Align Text
        font_eq = cv2.FONT_HERSHEY_SIMPLEX
        
        # Format Equation (Show readable)
        display_eq = self.equation.replace("**", "^")
        
        # 1. Equation Text (Small, Top)
        scale_eq = 1.2
        thick_eq = 2
        size_eq = cv2.getTextSize(display_eq, font_eq, scale_eq, thick_eq)[0]
        # Limit width logic could go here (truncate left if too long)
        text_x_eq = display_inner_x + display_inner_w - size_eq[0] - 15
        text_y_eq = display_inner_y + 50
        
        if display_eq:
            cv2.putText(img, display_eq, (text_x_eq, text_y_eq), font_eq, scale_eq, (100, 100, 100), thick_eq, cv2.LINE_AA)

        # 2. Result Text (Big, Bottom)
        display_res = self.result if self.result else (display_eq if display_eq else "0")
        if self.result: display_res = self.result # Keep result persistent until cleared or typed over
        elif not self.equation: display_res = "0"
        else: display_res = "" # While typing, equation is main focus, result is empty until calc
        
        # Actually, let's show equation at top, and current input/result at bottom.
        # If no result, show equation at bottom too?
        main_text = display_res if display_res else display_eq
        if not main_text: main_text = "0"

        scale_res = 2.0
        thick_res = 3
        size_res = cv2.getTextSize(main_text, font_eq, scale_res, thick_res)[0]
        text_x_res = display_inner_x + display_inner_w - size_res[0] - 15
        text_y_res = display_inner_y + 110
        
        # Draw outlines for visibility
        cv2.putText(img, main_text, (text_x_res, text_y_res), font_eq, scale_res, (0, 0, 0), thick_res+3, cv2.LINE_AA) # Outline (Black on light bg? maybe unnecessary, but requested for app generally)
        # Actually display is light, text is black. Outline should be white or skipped?
        # User requested "improve visibility do not blend". On light screen (230,240,230), black text is high contrast.
        # Let's skip outline on the light display to look like a clean LCD, or use thin grey outline.
        # cv2.putText(img, main_text, (text_x_res, text_y_res), font_eq, scale_res, (200, 200, 200), thick_res+2, cv2.LINE_AA) 
        cv2.putText(img, main_text, (text_x_res, text_y_res), font_eq, scale_res, (0, 0, 0), thick_res, cv2.LINE_AA)

        # Draw buttons
        for button in self.button_list:
            button.draw(img, cursor)
            
        return img, clicked_this_frame

    def evaluate_expression(self):
        try:
            # Basic cleanup
            expr = self.equation
            # Fix implicit multiplication? e.g. 2(3) -> 2*(3). Maybe too complex for now.
            
            # Safe Eval
            res = eval(expr, {"__builtins__": None}, self.math_scope)
            
            # Format result
            if isinstance(res, float):
                if res.is_integer():
                    self.result = str(int(res))
                    self.last_result = int(res)
                else:
                    self.result = f"{res:.4f}" # Limit decimals
                    self.last_result = res
            else:
                self.result = str(res)
                self.last_result = res
                
            self.equation = "" # Clear equation to show result cleanly
            
        except ZeroDivisionError:
            self.result = "DivByZero"
        except SyntaxError:
            self.result = "SyntaxErr"
        except Exception as e:
            print(f"Calc Error: {e}")
            self.result = "Error"

calculator_app_instance = CalculatorApp()
