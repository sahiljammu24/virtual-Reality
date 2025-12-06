import cv2
import random
import math
import utils
import time

class SpaceItem:
    def __init__(self, pos, item_type="alien", radius=40):
        self.pos = list(pos)
        self.radius = radius
        self.item_type = item_type
        self.spawn_time = time.time()
        self.max_lifetime = 3.0 # Seconds before they disappear
        self.is_hit = False
        self.scale = 0.1 # Animation start scale
        
        if self.item_type == "alien":
            self.color = (0, 255, 0) # Green
        elif self.item_type == "nuke":
            self.color = (0, 0, 255) # Red (Powerup)
        elif self.item_type == "freeze":
            self.color = (255, 255, 0) # Cyan
        elif self.item_type == "time":
            self.color = (255, 0, 255) # Magenta
        elif self.item_type == "mine":
            self.color = (0, 0, 150) # Dark Red (Hazard)
        elif self.item_type == "gold":
            self.color = (0, 215, 255) # Gold

    def update(self, is_frozen=False):
        # Pop-in animation
        if self.scale < 1.0:
            self.scale += 0.1
        
        # Wiggle effect (only if not frozen)
        if not is_frozen:
            wiggle = 1
            if self.item_type == "gold": wiggle = 3 # Gold moves faster
            self.pos[0] += math.sin(time.time() * 10) * wiggle

    def is_expired(self, is_frozen=False):
        if is_frozen: return False
        # Gold aliens disappear faster
        lifetime = 2.0 if self.item_type == "gold" else self.max_lifetime
        return (time.time() - self.spawn_time) > lifetime

    def draw(self, img):
        current_radius = int(self.radius * self.scale)
        
        if self.item_type == "alien":
            utils.draw_alien(img, self.pos, current_radius, self.color)
        elif self.item_type == "gold":
            # Draw gold alien (smaller, shinier)
            utils.draw_alien(img, self.pos, int(current_radius * 0.8), self.color)
            # Sparkle
            if random.random() < 0.2:
                cv2.circle(img, (int(self.pos[0]+random.randint(-15,15)), int(self.pos[1]+random.randint(-15,15))), 3, (255, 255, 255), -1)
        elif self.item_type == "mine":
            # Draw Mine (Spiky)
            cv2.circle(img, (int(self.pos[0]), int(self.pos[1])), current_radius, self.color, -1)
            cv2.circle(img, (int(self.pos[0]), int(self.pos[1])), int(current_radius*0.6), (0, 0, 0), -1)
            cv2.line(img, (int(self.pos[0]-current_radius), int(self.pos[1]-current_radius)), (int(self.pos[0]+current_radius), int(self.pos[1]+current_radius)), self.color, 3)
            cv2.line(img, (int(self.pos[0]+current_radius), int(self.pos[1]-current_radius)), (int(self.pos[0]-current_radius), int(self.pos[1]+current_radius)), self.color, 3)
        else:
            # Draw Powerup Orb
            cv2.circle(img, (int(self.pos[0]), int(self.pos[1])), current_radius, self.color, -1)
            cv2.circle(img, (int(self.pos[0]), int(self.pos[1])), current_radius, (255, 255, 255), 2)
            
            label = ""
            if self.item_type == "nuke": label = "N"
            elif self.item_type == "freeze": label = "F"
            elif self.item_type == "time": label = "+5"
            
            utils.draw_text_centered(img, label, cv2.FONT_HERSHEY_SIMPLEX, 1, (0,0,0), 2, int(self.pos[0]), int(self.pos[1]))

class Particle:
    def __init__(self, pos, color):
        self.pos = list(pos)
        angle = random.uniform(0, 6.28)
        speed = random.uniform(2, 10)
        self.vel = [math.cos(angle) * speed, math.sin(angle) * speed]
        self.color = color
        self.size = random.randint(2, 6)
        self.life = 20

    def update(self):
        self.pos[0] += self.vel[0]
        self.pos[1] += self.vel[1]
        self.life -= 1

    def draw(self, img):
        if self.life > 0:
            cv2.circle(img, (int(self.pos[0]), int(self.pos[1])), self.size, self.color, -1)

class SpaceDefenderApp:
    def __init__(self, play_sound_func):
        self.play_sound = play_sound_func
        self.score = 0
        self.items = []
        self.particles = []
        self.floating_texts = []
        self.game_state = "start" # start, game, game_over
        self.spawn_timer = 0
        self.spawn_interval = 1.0 # Seconds
        self.last_spawn_time = 0
        self.high_score = 0
        self.time_left = 30 # 30 seconds round
        self.freeze_timer = 0
        
        self.last_hit_time = 0
        self.combo_count = 0

    def reset_game(self):
        self.score = 0
        self.items = []
        self.particles = []
        self.floating_texts = []
        self.game_state = "game"
        self.time_left = 30
        self.spawn_interval = 1.0
        self.last_spawn_time = time.time()
        self.start_time = time.time()
        self.freeze_timer = 0
        self.last_hit_time = 0
        self.combo_count = 0

    def run(self, img, hands, cursor, is_click):
        if self.game_state == "start":
            self.draw_start_screen(img, cursor, is_click)
        elif self.game_state == "game":
            self.run_game_logic(img, cursor, is_click)
        elif self.game_state == "game_over":
            self.draw_game_over_screen(img, cursor, is_click)
        
        return img

    def draw_start_screen(self, img, cursor, is_click):
        utils.draw_text_centered(img, "SPACE DEFENDER", cv2.FONT_HERSHEY_PLAIN, 5, (0, 255, 255), 5, 640, 200)
        utils.draw_text_centered(img, "Pinch aliens! Avoid red mines!", cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 2, 640, 300)
        
        bx, by = 540, 500
        bw, bh = 200, 80
        is_hovered = cursor and bx < cursor[0] < bx + bw and by < cursor[1] < by + bh
        
        color = (0, 200, 0) if not is_hovered else (0, 255, 0)
        utils.draw_rounded_rectangle(img, (bx, by), (bx + bw, by + bh), color, -1, 20)
        utils.draw_text_centered(img, "START", cv2.FONT_HERSHEY_PLAIN, 3, (255, 255, 255), 3, bx + bw//2, by + bh//2)
        
        if is_click and is_hovered:
            self.reset_game()

    def draw_game_over_screen(self, img, cursor, is_click):
        if self.score > self.high_score: self.high_score = self.score
        utils.draw_text_centered(img, "TIME'S UP!", cv2.FONT_HERSHEY_PLAIN, 5, (0, 0, 255), 5, 640, 300)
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

    def run_game_logic(self, img, cursor, is_click):
        # Timer
        elapsed = time.time() - self.start_time
        self.time_left = max(0, 30 - int(elapsed))
        if self.time_left == 0:
            self.game_state = "game_over"
            self.play_sound("game_over")
        
        # Freeze Timer
        is_frozen = False
        if self.freeze_timer > 0:
            self.freeze_timer -= 1
            is_frozen = True
            utils.draw_text_centered(img, "FROZEN!", cv2.FONT_HERSHEY_PLAIN, 4, (255, 255, 0), 4, 640, 360)

        # Spawn Items
        if not is_frozen and time.time() - self.last_spawn_time > self.spawn_interval:
            x = random.randint(100, 1180)
            y = random.randint(100, 620)
            
            rand_val = random.random()
            if rand_val < 0.05: # 5% Nuke
                self.items.append(SpaceItem((x, y), "nuke"))
            elif rand_val < 0.10: # 5% Freeze
                self.items.append(SpaceItem((x, y), "freeze"))
            elif rand_val < 0.15: # 5% Time Warp
                self.items.append(SpaceItem((x, y), "time"))
            elif rand_val < 0.25: # 10% Gold Alien
                self.items.append(SpaceItem((x, y), "gold"))
            elif rand_val < 0.40: # 15% Mine
                self.items.append(SpaceItem((x, y), "mine"))
            else:
                self.items.append(SpaceItem((x, y), "alien"))
                
            self.last_spawn_time = time.time()
            self.spawn_interval = max(0.4, self.spawn_interval * 0.98)

        # Update Items
        for item in self.items[:]:
            if item not in self.items:
                continue

            item.update(is_frozen)
            item.draw(img)
            if item.is_expired(is_frozen):
                if item in self.items:
                    self.items.remove(item)
                continue
            
            # Interaction
            if cursor and is_click:
                dist = math.hypot(cursor[0] - item.pos[0], cursor[1] - item.pos[1])
                if dist < item.radius:
                    # Hit!
                    
                    # Combo Logic
                    now = time.time()
                    if now - self.last_hit_time < 1.0:
                        self.combo_count += 1
                    else:
                        self.combo_count = 1
                    self.last_hit_time = now
                    
                    if self.combo_count >= 3:
                        self.start_time += 2 # Add 2s
                        self.combo_count = 0
                        self.floating_texts.append({
                            'text': 'COMBO!', 
                            'pos': [640, 360], 
                            'life': 40, 
                            'color': (0, 255, 255),
                            'type': 'combo',
                            'scale': 1.0,
                            'growing': True
                        })
                        self.play_sound("powerup")

                    if item.item_type == "nuke":
                        self.score += 50
                        self.items.clear() # Kill all
                        self.play_sound("bomb") 
                        break # Stop loop as all items are gone
                    elif item.item_type == "freeze":
                        self.freeze_timer = 90 # ~3 seconds
                        if item in self.items: self.items.remove(item)
                        self.play_sound("powerup")
                    elif item.item_type == "time":
                        self.start_time += 5 # Extend time
                        self.floating_texts.append({'text': '+5s', 'pos': list(item.pos), 'life': 30, 'color': (0, 255, 0), 'type': 'normal', 'scale': 1.5})
                        if item in self.items: self.items.remove(item)
                        self.play_sound("powerup")
                    elif item.item_type == "mine":
                        self.start_time -= 5 # Lose time
                        self.floating_texts.append({'text': '-5s', 'pos': list(item.pos), 'life': 30, 'color': (0, 0, 255), 'type': 'normal', 'scale': 1.5})
                        if item in self.items: self.items.remove(item)
                        self.play_sound("bomb")
                        # Visual feedback for damage
                        cv2.circle(img, (int(item.pos[0]), int(item.pos[1])), 60, (0, 0, 255), 5)
                    elif item.item_type == "gold":
                        self.score += 50
                        if item in self.items: self.items.remove(item)
                        self.play_sound("points")
                    else: # Alien
                        self.score += 10
                        self.play_sound("hit")
                        if item in self.items: self.items.remove(item)
                    
                    # Spawn particles
                    for _ in range(10):
                        self.particles.append(Particle(item.pos, (0, 255, 0)))
                    
                    is_click = False # Consume click

        # Update Particles
        for p in self.particles[:]:
            p.update()
            p.draw(img)
            if p.life <= 0:
                self.particles.remove(p)

        # Update Floating Texts
        for ft in self.floating_texts[:]:
            ft['life'] -= 1
            ft['pos'][1] -= 2 # Float up
            
            scale = ft.get('scale', 1.5)
            if ft.get('type') == 'combo':
                if ft.get('growing', False):
                    scale += 0.2
                    if scale > 3.0: ft['growing'] = False
                else:
                    scale -= 0.1
                ft['scale'] = scale
            
            utils.draw_text_centered(img, ft['text'], cv2.FONT_HERSHEY_SIMPLEX, scale, ft['color'], 3, int(ft['pos'][0]), int(ft['pos'][1]))
            if ft['life'] <= 0:
                self.floating_texts.remove(ft)

        # 6. Draw Score
        utils.draw_text_centered(img, f"Score: {self.score}", cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 2, 100, 50)
        utils.draw_text_centered(img, f"Time: {self.time_left}", cv2.FONT_HERSHEY_PLAIN, 2, (0, 255, 255), 2, 100, 90)
        
        # Cursor Crosshair
        if cursor:
            cx, cy = int(cursor[0]), int(cursor[1])
            cv2.line(img, (cx - 20, cy), (cx + 20, cy), (0, 255, 255), 2)
            cv2.line(img, (cx, cy - 20), (cx, cy + 20), (0, 255, 255), 2)
            cv2.circle(img, (cx, cy), 15, (0, 255, 255), 2)

space_defender_app_instance = None