import cv2
import utils
from utils import Theme

class GameMenuApp:
    def __init__(self, fruit_slicer, space_defender, flappy_hand):
        self.fruit_slicer = fruit_slicer
        self.space_defender = space_defender
        self.flappy_hand = flappy_hand
        self.state = "menu" # 'menu', 'fruit_slicer', 'space_defender', 'flappy_hand'
        
        # Dimensions
        self.btn_w, self.btn_h = 280, 220
        self.gap = 50
        
        # Calculate centering
        total_w = 3 * self.btn_w + 2 * self.gap
        start_x = (1280 - total_w) // 2
        start_y = 250
        
        self.menu_buttons = [
            {"name": "Fruit Slicer", "id": "fruit_slicer", "pos": (start_x, start_y)},
            {"name": "Space Defender", "id": "space_defender", "pos": (start_x + self.btn_w + self.gap, start_y)},
            {"name": "Flappy Hand", "id": "flappy_hand", "pos": (start_x + 2 * (self.btn_w + self.gap), start_y)}
        ]

    def reset(self):
        self.state = "menu"

    def run(self, img, hands, cursor, is_click):
        if self.state == "menu":
            return self.draw_menu(img, cursor, is_click)
        elif self.state == "fruit_slicer":
            img = self.fruit_slicer.run(img, hands, cursor, is_click)
            self.draw_back_to_menu(img, cursor, is_click)
            return img
        elif self.state == "space_defender":
            img = self.space_defender.run(img, hands, cursor, is_click)
            self.draw_back_to_menu(img, cursor, is_click)
            return img
        elif self.state == "flappy_hand":
            img = self.flappy_hand.run(img, hands, cursor, is_click)
            self.draw_back_to_menu(img, cursor, is_click)
            return img
        return img

    def draw_menu(self, img, cursor, is_click):
        # Draw Background
        cv2.rectangle(img, (0, 0), (1280, 720), Theme.BACKGROUND, -1)
        
        utils.draw_text_centered(img, "GAME MENU", cv2.FONT_HERSHEY_SIMPLEX, 3, (0, 0, 0), 4, 644, 154) # Shadow
        utils.draw_text_centered(img, "GAME MENU", cv2.FONT_HERSHEY_SIMPLEX, 3, Theme.TEXT_MAIN, 4, 640, 150)
        
        for btn in self.menu_buttons:
            x, y = btn["pos"]
            w, h = self.btn_w, self.btn_h
            
            is_hovered = cursor and x < cursor[0] < x + w and y < cursor[1] < y + h
            
            bg_color = Theme.SURFACE_HOVER if is_hovered else Theme.SURFACE
            border_color = Theme.PRIMARY if is_hovered else Theme.BORDER
            
            # Shadow
            utils.draw_rounded_rectangle(img, (x+8, y+8), (x+w+8, y+h+8), (10, 10, 10), -1, 20)
            
            # Body
            utils.draw_rounded_rectangle(img, (x, y), (x+w, y+h), bg_color, -1, 20)
            utils.draw_rounded_rectangle(img, (x, y), (x+w, y+h), border_color, 2, 20)
            
            # Draw Icon
            cx, cy = x + w // 2, y + 90
            if btn["id"] == "fruit_slicer":
                utils.draw_fruit(img, (cx, cy), 50, "watermelon", (0, 150, 0))
            elif btn["id"] == "space_defender":
                utils.draw_alien(img, (cx, cy), 50, (0, 255, 0))
            elif btn["id"] == "flappy_hand":
                utils.draw_bird(img, (cx, cy), 40)
            
            utils.draw_text_centered(img, btn["name"], cv2.FONT_HERSHEY_DUPLEX, 1, Theme.TEXT_MAIN, 2, x + w // 2, y + h - 40)
            
            if is_click and is_hovered:
                self.state = btn["id"]
                if btn["id"] == "fruit_slicer": self.fruit_slicer.reset_game()
                if btn["id"] == "space_defender": self.space_defender.reset_game()
                if btn["id"] == "flappy_hand": self.flappy_hand.reset_game()
                
        return img

    def draw_back_to_menu(self, img, cursor, is_click):
        # Small button top-right to go back to Game Menu
        bx, by = 1100, 20 # Moved to right to match main app style (Quit is at 1110)
        bw, bh = 160, 60
        
        is_hovered = cursor and bx < cursor[0] < bx + bw and by < cursor[1] < by + bh
        
        color = Theme.SURFACE_HOVER if is_hovered else Theme.SURFACE
        border = Theme.BORDER_ACTIVE if is_hovered else Theme.BORDER
        
        utils.draw_rounded_rectangle(img, (bx, by), (bx+bw, by+bh), color, -1, 10)
        utils.draw_rounded_rectangle(img, (bx, by), (bx+bw, by+bh), border, 2, 10)
        utils.draw_text_centered(img, "< Menu", cv2.FONT_HERSHEY_SIMPLEX, 0.8, Theme.TEXT_MAIN, 2, bx + bw//2, by + bh//2)
        
        if is_click and is_hovered:
            self.state = "menu"