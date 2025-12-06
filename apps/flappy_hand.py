import cv2
import random
import utils
import time
import math

class FlappyHandApp:
    def __init__(self, play_sound_func):
        self.play_sound = play_sound_func
        self.score = 0
        self.game_state = "start"
        self.bird_pos = [200, 360] # x, y
        self.bird_radius = 25
        self.pipes = []
        self.collectibles = []
        self.pipe_width = 80
        self.pipe_gap = 250
        self.pipe_speed = 5
        self.spawn_timer = 0
        self.last_time = time.time()
        self.high_score = 0
        self.invincible_timer = 0
        self.tiny_timer = 0
        self.floating_texts = []
        self.last_bird_y = 360

    def reset_game(self):
        self.score = 0
        self.game_state = "game"
        self.bird_pos = [200, 360]
        self.pipes = []
        self.collectibles = []
        self.floating_texts = []
        self.spawn_timer = 0
        self.pipe_speed = 5
        self.invincible_timer = 0
        self.tiny_timer = 0
        self.last_bird_y = 360

    def run(self, img, hands, cursor, is_click):
        if self.game_state == "start":
            self.draw_start_screen(img, cursor, is_click)
        elif self.game_state == "game":
            self.run_game_logic(img, cursor)
        elif self.game_state == "game_over":
            self.draw_game_over_screen(img, cursor, is_click)
        return img

    def draw_start_screen(self, img, cursor, is_click):
        utils.draw_text_centered(img, "FLAPPY HAND", cv2.FONT_HERSHEY_PLAIN, 5, (0, 200, 255), 5, 640, 200)
        utils.draw_text_centered(img, "Control the bird with your hand height!", cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 2, 640, 300)
        
        bx, by = 540, 500
        bw, bh = 200, 80
        is_hovered = cursor and bx < cursor[0] < bx + bw and by < cursor[1] < by + bh
        
        color = (0, 200, 0) if not is_hovered else (0, 255, 0)
        utils.draw_rounded_rectangle(img, (bx, by), (bx + bw, by + bh), color, -1, 20)
        utils.draw_text_centered(img, "START", cv2.FONT_HERSHEY_PLAIN, 3, (255, 255, 255), 3, bx + bw//2, by + bh//2)
        
        if is_click and is_hovered:
            self.reset_game()

    def draw_game_over_screen(self, img, cursor, is_click):
        utils.draw_text_centered(img, "CRASHED!", cv2.FONT_HERSHEY_PLAIN, 5, (0, 0, 255), 5, 640, 300)
        utils.draw_text_centered(img, f"Score: {self.score}", cv2.FONT_HERSHEY_PLAIN, 3, (255, 255, 255), 3, 640, 400)
        utils.draw_text_centered(img, f"High Score: {self.high_score}", cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 0), 2, 640, 450)
        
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

    def run_game_logic(self, img, cursor):
        # Powerup Timers
        if self.invincible_timer > 0: self.invincible_timer -= 1
        if self.tiny_timer > 0: self.tiny_timer -= 1

        # Determine Radius
        self.bird_radius = 12 if self.tiny_timer > 0 else 25

        # 1. Update Bird Position (Follow Hand Y)
        if cursor:
            target_y = cursor[1]
            self.bird_pos[1] += (target_y - self.bird_pos[1]) * 0.2
            
            # Flap sound logic (significant upward movement)
            if self.bird_pos[1] < self.last_bird_y - 15:
                self.play_sound("flap") # Play sound
            self.last_bird_y = self.bird_pos[1]
        
        # Clamp bird to screen
        self.bird_pos[1] = max(self.bird_radius, min(720 - self.bird_radius, self.bird_pos[1]))

        # 2. Spawn Pipes and Collectibles
        self.spawn_timer += 1
        if self.spawn_timer > 100: # Every ~3 seconds
            pipe_height = random.randint(100, 450)
            # Top pipe
            self.pipes.append({'x': 1280, 'y': 0, 'w': self.pipe_width, 'h': pipe_height, 'passed': False})
            # Bottom pipe
            self.pipes.append({'x': 1280, 'y': pipe_height + self.pipe_gap, 'w': self.pipe_width, 'h': 720 - (pipe_height + self.pipe_gap), 'passed': False})
            
            # Spawn collectible in the gap (30% chance)
            if random.random() < 0.3:
                r = random.random()
                if r < 0.33: type_c = "shield"
                elif r < 0.66: type_c = "star"
                else: type_c = "tiny"
                
                cy = pipe_height + self.pipe_gap // 2
                self.collectibles.append({'x': 1280 + self.pipe_width // 2, 'y': cy, 'type': type_c, 'radius': 20})

            self.spawn_timer = 0
            self.pipe_speed += 0.1 # Get harder

        # 3. Update Pipes & Collision
        bird_rect = (self.bird_pos[0] - self.bird_radius + 5, self.bird_pos[1] - self.bird_radius + 5, 
                     self.bird_pos[0] + self.bird_radius - 5, self.bird_pos[1] + self.bird_radius - 5)
        
        for pipe in self.pipes[:]:
            pipe['x'] -= self.pipe_speed
            
            # Draw Pipe
            cv2.rectangle(img, (int(pipe['x']), int(pipe['y'])), (int(pipe['x'] + pipe['w']), int(pipe['y'] + pipe['h'])), (0, 200, 0), -1)
            cv2.rectangle(img, (int(pipe['x']), int(pipe['y'])), (int(pipe['x'] + pipe['w']), int(pipe['y'] + pipe['h'])), (0, 100, 0), 3)

            # Collision (only if not invincible)
            if self.invincible_timer <= 0:
                if (bird_rect[0] < pipe['x'] + pipe['w'] and
                    bird_rect[2] > pipe['x'] and
                    bird_rect[1] < pipe['y'] + pipe['h'] and
                    bird_rect[3] > pipe['y']):
                    
                    self.game_state = "game_over"
                    self.play_sound("bomb")
                    if self.score > self.high_score: self.high_score = self.score
            
            # Score
            if not pipe.get('scored', False) and pipe['x'] + pipe['w'] < self.bird_pos[0]:
                self.score += 0.5
                pipe['scored'] = True
                if self.score % 1 == 0: 
                    self.play_sound("points")
                    self.floating_texts.append({'text': '+1', 'pos': [self.bird_pos[0], self.bird_pos[1] - 50], 'life': 20, 'color': (255, 255, 255)})

            # Remove off-screen
            if pipe['x'] + pipe['w'] < 0:
                self.pipes.remove(pipe)

        # 4. Update & Draw Collectibles
        for item in self.collectibles[:]:
            item['x'] -= self.pipe_speed
            
            # Draw
            if item['type'] == "star":
                utils.draw_star(img, (int(item['x']), int(item['y'])), item['radius'], (0, 255, 255))
            elif item['type'] == "shield":
                cv2.circle(img, (int(item['x']), int(item['y'])), item['radius'], (255, 0, 0), -1)
                cv2.putText(img, "S", (int(item['x'])-10, int(item['y'])+10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 5)
                cv2.putText(img, "S", (int(item['x'])-10, int(item['y'])+10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            elif item['type'] == "tiny":
                cv2.circle(img, (int(item['x']), int(item['y'])), item['radius'], (128, 0, 128), -1)
                cv2.putText(img, "T", (int(item['x'])-10, int(item['y'])+10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 5)
                cv2.putText(img, "T", (int(item['x'])-10, int(item['y'])+10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

            # Collision
            dist = math.hypot(self.bird_pos[0] - item['x'], self.bird_pos[1] - item['y'])
            if dist < (self.bird_radius + item['radius']):
                if item['type'] == "star":
                    self.score += 5
                    self.play_sound("points")
                    self.floating_texts.append({'text': '+5', 'pos': [item['x'], item['y']], 'life': 30, 'color': (0, 255, 255)})
                elif item['type'] == "shield":
                    self.invincible_timer = 150 # ~5 seconds
                    self.play_sound("powerup")
                    self.floating_texts.append({'text': 'SHIELD!', 'pos': [item['x'], item['y']], 'life': 30, 'color': (0, 0, 255)})
                elif item['type'] == "tiny":
                    self.tiny_timer = 150
                    self.play_sound("powerup")
                    self.floating_texts.append({'text': 'TINY!', 'pos': [item['x'], item['y']], 'life': 30, 'color': (128, 0, 128)})
                self.collectibles.remove(item)
            
            if item['x'] < 0:
                self.collectibles.remove(item)

        # 5. Draw Bird
        utils.draw_bird(img, (int(self.bird_pos[0]), int(self.bird_pos[1])), self.bird_radius)
        
        # Draw Shield Aura
        if self.invincible_timer > 0:
            cv2.circle(img, (int(self.bird_pos[0]), int(self.bird_pos[1])), self.bird_radius + 10, (255, 255, 0), 3)
            cv2.putText(img, "SHIELD", (int(self.bird_pos[0])-30, int(self.bird_pos[1])-40), cv2.FONT_HERSHEY_PLAIN, 1, (0, 0, 0), 5)
            cv2.putText(img, "SHIELD", (int(self.bird_pos[0])-30, int(self.bird_pos[1])-40), cv2.FONT_HERSHEY_PLAIN, 1, (255, 255, 0), 2)

        # 6. Update & Draw Floating Texts
        for ft in self.floating_texts[:]:
            ft['life'] -= 1
            ft['pos'][1] -= 2 # Float up
            
            pos = ft['pos']
            if isinstance(pos, dict): # Handle legacy dict if needed, though we use list
                 pos = [pos['x'], pos['y']]
            
            utils.draw_text_centered(img, ft['text'], cv2.FONT_HERSHEY_PLAIN, 2, ft['color'], 2, int(pos[0]), int(pos[1]))
            if ft['life'] <= 0:
                self.floating_texts.remove(ft)

        # 7. Draw Score
        utils.draw_text_centered(img, f"Score: {int(self.score)}", cv2.FONT_HERSHEY_PLAIN, 3, (255, 255, 255), 3, 640, 100)

flappy_hand_app_instance = None
