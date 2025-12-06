import cv2
import requests
import html
import random
import time
import threading
import utils

class QuizButton:
    def __init__(self, pos, text, size=(400, 80)):
        self.pos = pos
        self.size = size
        self.text = text
        self.color = (50, 50, 50)
        self.original_color = self.color
        self.triggered_time = 0
        self.is_correct = False

    def is_over(self, cursor):
        if not cursor:
            return False
        px, py = self.pos
        w, h = self.size
        cx, cy = cursor
        return px < cx < px + w and py < cy < py + h

    def trigger_feedback(self, is_correct):
        self.triggered_time = time.time()
        self.is_correct = is_correct
        if is_correct:
            self.color = (0, 255, 0)
        else:
            self.color = (0, 0, 255)

    def check_feedback_timeout(self, quiz_answered):
        if not quiz_answered and self.triggered_time > 0 and (time.time() - self.triggered_time) > 1:
            self.color = self.original_color
            self.triggered_time = 0

class QuizApp:
    def __init__(self):
        self.score = 0
        self.question = ""
        self.answers = []
        self.correct_answer_index = -1
        self.answered = False
        self.loading = False
        self.buttons = [QuizButton((440, 200), ""), QuizButton((440, 300), ""), QuizButton((440, 400), ""), QuizButton((440, 500), "")]
        
        # Offline Backup Questions
        self.backup_questions = [
            {
                "question": "What is the capital of France?",
                "correct_answer": "Paris",
                "incorrect_answers": ["London", "Berlin", "Madrid"]
            },
            {
                "question": "Which planet is known as the Red Planet?",
                "correct_answer": "Mars",
                "incorrect_answers": ["Venus", "Jupiter", "Saturn"]
            },
            {
                "question": "What is the largest mammal in the world?",
                "correct_answer": "Blue Whale",
                "incorrect_answers": ["Elephant", "Giraffe", "Hippo"]
            },
            {
                "question": "Who wrote 'Romeo and Juliet'?",
                "correct_answer": "William Shakespeare",
                "incorrect_answers": ["Charles Dickens", "Mark Twain", "Jane Austen"]
            },
            {
                "question": "What is the chemical symbol for Gold?",
                "correct_answer": "Au",
                "incorrect_answers": ["Ag", "Fe", "Pb"]
            }
        ]
        
        self.get_new_question()

    def _fetch_question_worker(self):
        max_attempts = 2
        success = False
        
        for attempt in range(1, max_attempts + 1):
            try:
                response = requests.get("https://opentdb.com/api.php?amount=1&type=multiple", timeout=5)
                data = response.json()
                if data["response_code"] == 0:
                    question_data = data["results"][0]
                    self.question = html.unescape(question_data["question"])
                    correct_answer = html.unescape(question_data["correct_answer"])
                    incorrect_answers = [html.unescape(ans) for ans in question_data["incorrect_answers"]]
                    
                    new_answers = incorrect_answers + [correct_answer]
                    random.shuffle(new_answers)
                    
                    self.answers = new_answers
                    self.correct_answer_index = self.answers.index(correct_answer)
                    self.answered = False
                    
                    # Reset buttons safely
                    for button in self.buttons:
                        button.color = button.original_color
                        button.triggered_time = 0
                    
                    success = True
                    break
                else:
                    print(f"Attempt {attempt} failed: API returned code {data['response_code']}")
            
            except Exception as e:
                print(f"Attempt {attempt} failed: {e}")
            
            if attempt < max_attempts:
                time.sleep(1)

        if not success:
            print("All API attempts failed. Using backup question.")
            # Use a backup question instead of showing an error
            backup = random.choice(self.backup_questions)
            self.question = backup["question"]
            correct_answer = backup["correct_answer"]
            incorrect_answers = backup["incorrect_answers"]
            
            new_answers = incorrect_answers + [correct_answer]
            random.shuffle(new_answers)
            
            self.answers = new_answers
            self.correct_answer_index = self.answers.index(correct_answer)
            self.answered = False
            
            # Reset buttons safely
            for button in self.buttons:
                button.color = button.original_color
                button.triggered_time = 0
        
        self.loading = False

    def get_new_question(self):
        if self.loading: return
        self.loading = True
        self.question = "Loading question..."
        self.answers = []
        thread = threading.Thread(target=self._fetch_question_worker)
        thread.daemon = True
        thread.start()
            
    def run(self, img, cursor, is_click):
        clicked_this_frame = False
        
        # Snapshot of answers to prevent race conditions during drawing
        current_answers = list(self.answers)

        utils.draw_text_centered(img, f"Score: {self.score}", cv2.FONT_HERSHEY_PLAIN, 3, (255, 255, 255), 3, 200, 70)

        if self.loading:
            utils.draw_text_centered(img, "Loading Question...", cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 0), 2, 640, 360)
            return img, False

        # Interaction Logic
        if is_click:
            if not self.answered and current_answers:
                for i, button in enumerate(self.buttons):
                    if button.is_over(cursor):
                        self.answered = True
                        clicked_this_frame = True
                        is_correct = (i == self.correct_answer_index)
                        button.trigger_feedback(is_correct)
                        if is_correct:
                            self.score += 1
                        break
            elif self.answered: # Next/Retry button
                # Just a simple hit test for the next button, simplified
                ny = (720 // 2) - (60 // 2)
                nx = (1280 * 3 // 4) - (200 // 2)
                if cursor and cursor[0] > nx and cursor[0] < nx + 200 and cursor[1] > ny and cursor[1] < ny + 60:
                     self.get_new_question()
                     clicked_this_frame = True

        # Drawing Question
        question_lines = utils.wrap_text_to_lines(self.question, 1000)
        y_offset = 150
        for line in question_lines:
            cv2.putText(img, line, (100, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 5)
            cv2.putText(img, line, (100, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 2)
            y_offset += 40
        
        # Drawing Answer Buttons
        button_y_start = y_offset + 20
        for i, button in enumerate(self.buttons):
            if i < len(current_answers):
                button.text = current_answers[i]
                button.pos = (440, button_y_start + i * 100)
                button.check_feedback_timeout(self.answered)
                bx, by = button.pos
                bw, bh = button.size
                current_color = button.color
                if self.answered and self.correct_answer_index < len(current_answers):
                    if i == self.correct_answer_index: current_color = (0, 255, 0)
                    elif button.triggered_time > 0 and not button.is_correct: current_color = (0, 0, 255)
                    else: current_color = button.original_color
                elif button.is_over(cursor):
                    current_color = (80, 80, 80)
                
                # Use new drawing function
                utils.draw_rounded_rectangle(img, (bx, by), (bx + bw, by + bh), current_color, -1, 15)
                utils.draw_rounded_rectangle(img, (bx, by), (bx + bw, by + bh), (200, 200, 200), 3, 15)

                answer_lines = utils.wrap_text_to_lines(button.text, bw - 40, font_scale=1, font_thickness=2)
                text_height = len(answer_lines) * 25
                ans_y_offset = by + (bh - text_height) // 2 + 20
                for line in answer_lines:
                    cv2.putText(img, line, (bx + 20, ans_y_offset), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 4)
                    cv2.putText(img, line, (bx + 20, ans_y_offset), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                    ans_y_offset += 25
        
        # Drawing Next/Retry Button
        if self.answered:
            nw, nh = 200, 60
            nx = (1280 * 3 // 4) - (nw // 2)
            ny = (720 // 2) - (nh // 2)
            next_color = (0, 200, 0)
            if cursor and cursor[0] > nx and cursor[0] < nx + nw and cursor[1] > ny and cursor[1] < ny + nh:
                next_color = (0, 255, 0)
            
            label = "Retry" if not current_answers else "Next"
            
            utils.draw_rounded_rectangle(img, (nx, ny), (nx + nw, ny + nh), next_color, -1, 15)
            utils.draw_rounded_rectangle(img, (nx, ny), (nx + nw, ny + nh), (255, 255, 255), 2, 15)
            utils.draw_text_centered(img, label, cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 3, nx + nw//2, ny + nh//2)

        return img, clicked_this_frame

quiz_app_instance = QuizApp()
