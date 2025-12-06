import cv2
import random
import math
import numpy as np
import utils
import time

class FallingObject:
    def __init__(self, pos, radius=30, velocity=(0, 5), obj_type='fruit', fruit_info=None, power_up_info=None):
        self.pos = list(pos)
        self.radius = radius
        self.velocity = list(velocity)
        self.obj_type = obj_type
        self.fruit_info = fruit_info
        self.power_up_info = power_up_info
        self.slice_effect = []
        self.slice_effect_timer = 0
        self.rotation = 0

        if self.obj_type == 'fruit' and fruit_info:
            self.color = fruit_info["color"]
            self.score = fruit_info["score"]
            self.radius = fruit_info["radius"]
        elif self.obj_type == 'power_up' and power_up_info:
            self.color = power_up_info["color"]
            self.effect = power_up_info["effect"]
            self.radius = power_up_info["radius"]
            self.score = 0
        elif self.obj_type == 'bomb':
            self.color = (0, 0, 0)
            self.score = 0
        else:
            self.color = (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))
            self.score = 1

    def update(self):
        self.pos[0] += self.velocity[0]
        self.pos[1] += self.velocity[1]
        if self.obj_type == 'power_up':
            self.rotation += 5
        if self.slice_effect_timer > 0:
            self.slice_effect_timer -= 1
            for particle in self.slice_effect[:]:
                particle[0] += particle[2]
                particle[1] += particle[3]
                particle[4] -= 2
                if particle[4] <= 0:
                    self.slice_effect.remove(particle)

    def draw(self, img):
        center = (int(self.pos[0]), int(self.pos[1]))
        
        if self.obj_type == 'power_up':
            cv2.circle(img, center, self.radius, self.color, cv2.FILLED)
            cv2.circle(img, center, self.radius, (255, 255, 255), 2)
            
            text = ""
            if self.power_up_info["effect"] == "life": text = "+1"
            elif self.power_up_info["effect"] == "points": text = "2X"
            elif self.power_up_info["effect"] == "slow": text = "SL"
            elif self.power_up_info["effect"] == "frenzy": text = "FZ"
            elif self.power_up_info["effect"] == "shield": text = "SH"
            elif self.power_up_info["effect"] == "giant": text = "BIG"
            elif self.power_up_info["effect"] == "blast": text = "BOOM"
            elif self.power_up_info["effect"] == "freeze": text = "ICE"
            
            utils.draw_text_centered(img, text, cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2, center[0], center[1])
            
        elif self.obj_type == 'bomb':
             utils.draw_fruit(img, center, self.radius, "bomb", self.color)
             
        elif self.obj_type == 'fruit' and self.fruit_info:
             utils.draw_fruit(img, center, self.radius, self.fruit_info["name"], self.color)
        else:
             # Fallback
             cv2.circle(img, center, self.radius, self.color, cv2.FILLED)

        for particle in self.slice_effect:
            x, y, _, _, size = particle
            cv2.circle(img, (int(x), int(y)), max(1, int(size)), self.color, cv2.FILLED)

    def create_slice_effect(self):
        self.slice_effect = []
        for _ in range(8):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(2, 8)
            vx, vy = math.cos(angle) * speed, math.sin(angle) * speed
            self.slice_effect.append([self.pos[0], self.pos[1], vx, vy, self.radius/2])
        self.slice_effect_timer = 20

class FruitSlicerApp:
    def __init__(self, play_sound_func):
        self.play_sound = play_sound_func
        self.score = 0
        self.high_score = 0
        self.fruits = []
        self.slice_trail = []
        self.floating_texts = []
        self.lives = 3
        self.game_over = False
        self.game_state = "splash" # "splash", "game"
        
        self.FRUIT_TYPES = [
            {"name": "apple", "color": (50, 200, 50), "score": 1, "radius": 35},
            {"name": "watermelon", "color": (0, 100, 0), "score": 2, "radius": 45},
            {"name": "orange", "color": (0, 165, 255), "score": 2, "radius": 40},
            {"name": "banana", "color": (0, 255, 255), "score": 3, "radius": 35},
            {"name": "cherry", "color": (0, 0, 200), "score": 3, "radius": 25},
            {"name": "strawberry", "color": (200, 0, 50), "score": 4, "radius": 30},
        ]
        self.POWER_UP_TYPES = [
            {"name": "extra_life", "color": (255, 255, 0), "effect": "life", "radius": 30},
            {"name": "double_points", "color": (255, 0, 255), "effect": "points", "radius": 30},
            {"name": "slow_mo", "color": (135, 206, 250), "effect": "slow", "radius": 30},
            {"name": "frenzy", "color": (255, 165, 0), "effect": "frenzy", "radius": 30},
            {"name": "shield", "color": (0, 255, 255), "effect": "shield", "radius": 30},
            {"name": "giant", "color": (128, 0, 128), "effect": "giant", "radius": 30},
            {"name": "blast", "color": (255, 50, 0), "effect": "blast", "radius": 30},
            {"name": "freeze", "color": (0, 200, 255), "effect": "freeze", "radius": 30},
        ]
        
        self.spawn_rate_base = 0.02
        self.velocity_base = 2
        self.frenzy_timer = 0
        self.has_shield = False
        self.shield_timer = 0
        self.giant_timer = 0
        self.freeze_timer = 0
        
        self.start_button_rect = ((550, 600), (730, 660))

    def reset_game(self):
        self.score = 0
        self.fruits = []
        self.slice_trail = []
        self.floating_texts = []
        self.lives = 3
        self.game_over = False
        self.game_state = "game"
        self.frenzy_timer = 0
        self.has_shield = False
        self.shield_timer = 0
        self.giant_timer = 0
        self.freeze_timer = 0
        self.play_sound("slice")

    def run(self, img, hands, cursor, is_click):
        if self.game_state == "splash":
            self.draw_splash_screen(img, cursor, is_click)
        elif self.game_state == "game":
            if self.game_over:
                self.draw_game_over_screen(img, cursor, is_click)
            else:
                self.run_game_logic(img, hands, cursor)
        return img
        
    def draw_splash_screen(self, img, cursor, is_click):
        utils.draw_text_centered(img, "FRUIT SLICER", cv2.FONT_HERSHEY_PLAIN, 5, (255, 165, 0), 5, 640, 200)
        utils.draw_text_centered(img, "Slice the fruits, avoid the bombs!", cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 2, 640, 280)
        utils.draw_text_centered(img, f"HIGH SCORE: {self.high_score}", cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 0), 2, 640, 520)
        
        bx, by = 550, 600
        bw, bh = 180, 60
        
        is_hovered = cursor and bx < cursor[0] < bx+bw and by < cursor[1] < by+bh
        color = (0, 255, 0) if is_hovered else (0, 200, 0)
        
        utils.draw_rounded_rectangle(img, (bx, by), (bx+bw, by+bh), color, -1, 20)
        utils.draw_rounded_rectangle(img, (bx, by), (bx+bw, by+bh), (255, 255, 255), 2, 20)
        utils.draw_text_centered(img, "START", cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 3, bx+bw//2, by+bh//2)

        if is_click and is_hovered:
            self.reset_game()

    def draw_game_over_screen(self, img, cursor, is_click):
        if self.score > self.high_score:
            self.high_score = self.score
            
        utils.draw_text_centered(img, "Game Over", cv2.FONT_HERSHEY_PLAIN, 5, (0, 0, 255), 5, 640, 300)
        utils.draw_text_centered(img, f"Final Score: {self.score}", cv2.FONT_HERSHEY_PLAIN, 3, (255, 255, 255), 3, 640, 380)
        utils.draw_text_centered(img, f"High Score: {self.high_score}", cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 0), 2, 640, 430)
        
        # Restart Button
        bx, by = 520, 500
        bw, bh = 240, 70
        
        is_hovered = cursor and bx < cursor[0] < bx+bw and by < cursor[1] < by+bh
        color = (0, 255, 0) if is_hovered else (0, 200, 0)
        
        utils.draw_rounded_rectangle(img, (bx, by), (bx+bw, by+bh), color, -1, 20)
        utils.draw_rounded_rectangle(img, (bx, by), (bx+bw, by+bh), (255, 255, 255), 2, 20)
        utils.draw_text_centered(img, "RESTART", cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 3, bx+bw//2, by+bh//2)
        
        if is_click and is_hovered:
            self.reset_game()

    def run_game_logic(self, img, hands, cursor):
        # Frenzy Mode Logic
        spawn_multiplier = 1.0
        if self.frenzy_timer > 0:
            self.frenzy_timer -= 1
            spawn_multiplier = 4.0 # Reduced from 8.0 to prevent lag
            # Pulsing Text Animation
            scale = 4 + math.sin(time.time() * 15) * 0.5
            utils.draw_text_centered(img, "FRENZY!", cv2.FONT_HERSHEY_PLAIN, scale, (0, 165, 255), 4, 640, 360)

        # Giant Blade Logic
        slice_thickness = 5
        slice_check_radius = 30 # Default hitbox roughly matches fruit size
        if self.giant_timer > 0:
            self.giant_timer -= 1
            slice_thickness = 20
            slice_check_radius = 100
            utils.draw_text_centered(img, "GIANT BLADE", cv2.FONT_HERSHEY_PLAIN, 2, (128, 0, 128), 2, 640, 450)

        # Freeze Logic
        is_frozen = False
        if self.freeze_timer > 0:
            self.freeze_timer -= 1
            is_frozen = True
            utils.draw_text_centered(img, "FROZEN!", cv2.FONT_HERSHEY_PLAIN, 4, (0, 255, 255), 4, 640, 300)
            
        # Shield Logic
        if self.shield_timer > 0:
            self.shield_timer -= 1
            self.has_shield = True
        else:
            self.has_shield = False

        # Adjusted Difficulty Scaling (Less aggressive spawn rate)
        spawn_rate = min(0.15, self.spawn_rate_base + self.score * 0.002) * spawn_multiplier
        velocity = min(12, self.velocity_base + self.score * 0.2)

        # Spawn Logic (Paused if frozen or too many fruits)
        if not is_frozen and len(self.fruits) < 15:
            if random.random() < spawn_rate:
                start_x = random.randint(100, 1180)
                rand_val = random.random()
                if rand_val < 0.15: # Powerup chance increased slightly
                    power_up_info = random.choice(self.POWER_UP_TYPES)
                    self.fruits.append(FallingObject((start_x, 0), velocity=(0, velocity), obj_type='power_up', power_up_info=power_up_info))
                elif rand_val < 0.35 and self.frenzy_timer == 0: # Fewer bombs during frenzy
                    self.fruits.append(FallingObject((start_x, 0), velocity=(0, velocity), obj_type='bomb'))
                else:
                    fruit_info = random.choice(self.FRUIT_TYPES)
                    self.fruits.append(FallingObject((start_x, 0), velocity=(0, velocity), obj_type='fruit', fruit_info=fruit_info))

        for fruit in self.fruits[:]:
            if not is_frozen:
                fruit.update()
            fruit.draw(img)
            if fruit.pos[1] > 720:
                self.fruits.remove(fruit)

        if cursor:
            self.slice_trail.append(cursor)
            if len(self.slice_trail) > 15:
                self.slice_trail.pop(0)

            if len(self.slice_trail) > 1:
                p1 = self.slice_trail[-2]
                p2 = self.slice_trail[-1]
                for fruit in self.fruits[:]:
                    dist = cv2.pointPolygonTest(np.array([p1, p2, p2], dtype=np.int32), (int(fruit.pos[0]), int(fruit.pos[1])), True)
                    
                    # Hitbox adjustment for Giant Blade
                    hit_threshold = fruit.radius + (slice_check_radius - 30)
                    
                    if abs(dist) < hit_threshold:
                        if fruit.obj_type == 'bomb':
                            if self.has_shield:
                                self.has_shield = False
                                self.play_sound("shield_break") 
                                self.floating_texts.append({'text': 'Shield Broken!', 'pos': [640, 360], 'life': 30, 'color': (0, 255, 255)})
                            else:
                                self.lives -= 1
                                self.play_sound("bomb")
                                if self.lives <= 0:
                                    self.game_over = True
                                    self.play_sound("game_over")
                        else:
                            self.score += fruit.score
                            self.play_sound("slice")
                            
                            # Score popup
                            self.floating_texts.append({'text': f"+{fruit.score}", 'pos': list(fruit.pos), 'life': 20, 'color': (255, 255, 255)})
                            
                            if fruit.obj_type == 'power_up':
                                self.apply_power_up(fruit.power_up_info)
                        fruit.create_slice_effect()
                        if fruit in self.fruits:
                            self.fruits.remove(fruit)
                        break

        if len(self.slice_trail) > 1:
            for i in range(len(self.slice_trail) - 1):
                cv2.line(img, self.slice_trail[i], self.slice_trail[i+1], (255, 255, 153), slice_thickness)
        
        # Update Floating Texts
        for ft in self.floating_texts[:]:
            ft['life'] -= 1
            ft['pos'][1] -= 3 # Move up
            utils.draw_text_centered(img, ft['text'], cv2.FONT_HERSHEY_PLAIN, 2, ft['color'], 2, int(ft['pos'][0]), int(ft['pos'][1]))
            if ft['life'] <= 0:
                self.floating_texts.remove(ft)

        # UI Overlay
        cv2.putText(img, f"Score: {self.score}", (30, 50), cv2.FONT_HERSHEY_PLAIN, 2, (0, 0, 0), 5)
        cv2.putText(img, f"Score: {self.score}", (30, 50), cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 2)
        
        cv2.putText(img, f"Lives: {self.lives}", (30, 90), cv2.FONT_HERSHEY_PLAIN, 2, (0, 0, 0), 5)
        cv2.putText(img, f"Lives: {self.lives}", (30, 90), cv2.FONT_HERSHEY_PLAIN, 2, (0, 255, 0), 2)
        
        if self.shield_timer > 0:
             cv2.putText(img, "SHIELD ACTIVE", (1000, 130), cv2.FONT_HERSHEY_PLAIN, 2, (0, 0, 0), 5)
             cv2.putText(img, "SHIELD ACTIVE", (1000, 130), cv2.FONT_HERSHEY_PLAIN, 2, (0, 255, 255), 2)

    def apply_power_up(self, power_up_info):
        effect = power_up_info["effect"]
        if effect == "life":
            self.lives = min(5, self.lives + 1)
            self.play_sound("powerup")
        elif effect == "points":
            self.score += 5
            self.play_sound("points")
        elif effect == "slow":
            for f in self.fruits:
                f.velocity[1] *= 0.5
            self.play_sound("powerup")
        elif effect == "frenzy":
            self.frenzy_timer = 150 
            self.play_sound("frenzy_start")
        elif effect == "shield":
            self.has_shield = True
            self.shield_timer = 300
            self.play_sound("powerup")
        elif effect == "giant":
            self.giant_timer = 150
            self.play_sound("powerup")
        elif effect == "blast":
            self.fruits.clear() # Wipe screen
            self.score += 50
            self.play_sound("nuke_boom")
        elif effect == "freeze":
            self.freeze_timer = 90 # 3 seconds
            self.play_sound("freeze_start")