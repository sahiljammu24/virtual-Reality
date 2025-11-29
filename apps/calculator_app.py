import cv2
import time
import utils

class CalculatorApp:
    def __init__(self):
        self.equation = ""
        self.result = ""
        
        calc_display_width = 460
        calc_buttons_width = 460
        screen_width = 1280
        
        calc_display_start_x = (screen_width - calc_display_width) // 2
        calc_buttons_start_x = (screen_width - calc_buttons_width) // 2

        # Button grid configuration
        start_x = calc_buttons_start_x
        start_y = 150
        btn_w, btn_h = 100, 100
        gap_x = 120
        gap_y = 120
        
        labels = [
            ["7", "8", "9", "*"],
            ["4", "5", "6", "-"],
            ["1", "2", "3", "+"],
            ["0", ".", "C", "="]
        ]

        self.button_list = []
        for r, row in enumerate(labels):
            for c, label in enumerate(row):
                pos = (start_x + c * gap_x, start_y + r * gap_y)
                self.button_list.append(utils.Button(pos, (btn_w, btn_h), label))
        
        self.calc_display_start_x = calc_display_start_x
        self.calc_display_width = calc_display_width

    def run(self, img, cursor, is_click):
        clicked_this_frame = False
        if is_click:
            for button in self.button_list:
                if button.is_over(cursor):
                    button.trigger_feedback()
                    clicked_this_frame = True
                    if button.text == "C":
                        self.equation = ""
                        self.result = ""
                    elif button.text == "=":
                        try:
                            self.result = str(eval(self.equation))
                        except:
                            self.result = "Error"
                        self.equation = ""
                    else:
                        self.equation += button.text
                    break 

        # Draw calculator display
        utils.draw_rounded_rectangle(img, (self.calc_display_start_x, 50), (self.calc_display_start_x + self.calc_display_width, 150), (30, 30, 30), -1, 15)
        utils.draw_rounded_rectangle(img, (self.calc_display_start_x, 50), (self.calc_display_start_x + self.calc_display_width, 150), (200, 200, 200), 3, 15)
        cv2.putText(img, self.equation, (self.calc_display_start_x + 20, 120), cv2.FONT_HERSHEY_PLAIN, 3, (255, 255, 255), 3)
        cv2.putText(img, self.result, (self.calc_display_start_x + 20, 80), cv2.FONT_HERSHEY_PLAIN, 2, (200, 200, 200), 2)

        # Draw buttons
        for button in self.button_list:
            button.draw(img, cursor)
            
        return img, clicked_this_frame

calculator_app_instance = CalculatorApp()
