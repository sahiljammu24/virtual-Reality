import cv2
import utils

class GameMenuApp:
    def __init__(self, fruit_slicer, space_defender, flappy_hand):
        self.fruit_slicer = fruit_slicer
        self.space_defender = space_defender
        self.flappy_hand = flappy_hand
        self.state = "menu" # 'menu', 'fruit_slicer', 'space_defender', 'flappy_hand'
        
        self.menu_buttons = [
            {"name": "Fruit Slicer", "id": "fruit_slicer", "pos": (150, 250)},
            {"name": "Space Defender", "id": "space_defender", "pos": (500, 250)},
            {"name": "Flappy Hand", "id": "flappy_hand", "pos": (850, 250)}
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
        utils.draw_text_centered(img, "GAME MENU", cv2.FONT_HERSHEY_SIMPLEX, 3, (255, 255, 255), 4, 640, 150)
        
        for btn in self.menu_buttons:
            x, y = btn["pos"]
            w, h = 280, 220
            
            is_hovered = cursor and x < cursor[0] < x + w and y < cursor[1] < y + h
            color = (80, 80, 80) if not is_hovered else (120, 120, 120)
            
            utils.draw_rounded_rectangle(img, (x, y), (x+w, y+h), color, -1, 20)
            utils.draw_rounded_rectangle(img, (x, y), (x+w, y+h), (200, 200, 200), 2, 20)
            
            # Draw Icon
            cx, cy = x + w // 2, y + 90
            if btn["id"] == "fruit_slicer":
                utils.draw_fruit(img, (cx, cy), 50, "watermelon", (0, 150, 0))
            elif btn["id"] == "space_defender":
                utils.draw_alien(img, (cx, cy), 50, (0, 255, 0))
            elif btn["id"] == "flappy_hand":
                utils.draw_bird(img, (cx, cy), 40)
            
            utils.draw_text_centered(img, btn["name"], cv2.FONT_HERSHEY_DUPLEX, 1, (255, 255, 255), 2, x + w // 2, y + h - 40)
            
            if is_click and is_hovered:
                self.state = btn["id"]
                if btn["id"] == "fruit_slicer": self.fruit_slicer.reset_game()
                if btn["id"] == "space_defender": self.space_defender.reset_game()
                if btn["id"] == "flappy_hand": self.flappy_hand.reset_game()
                
        return img

    def draw_back_to_menu(self, img, cursor, is_click):
        # Small button top-right to go back to Game Menu
        bx, by = 770, 20
        bw, bh = 160, 60
        
        is_hovered = cursor and bx < cursor[0] < bx + bw and by < cursor[1] < by + bh
        color = (50, 50, 50) if not is_hovered else (100, 100, 100)
        
        utils.draw_rounded_rectangle(img, (bx, by), (bx+bw, by+bh), color, -1, 10)
        utils.draw_rounded_rectangle(img, (bx, by), (bx+bw, by+bh), (200, 200, 200), 2, 10)
        utils.draw_text_centered(img, "< Menu", cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, bx + bw//2, by + bh//2)
        
        if is_click and is_hovered:
            self.state = "menu"