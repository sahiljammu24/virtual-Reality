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
        self.screen = 'category'
        self.category = None
        self.category_data = {
            "General": {"type": "api", "url": "https.//opentdb.com/api.php?amount=1&type=multiple"},
            "Math Quiz": {"type": "api", "url": "https://opentdb.com/api.php?amount=1&category=19&type=multiple"},
            "Math": {"type": "local"},
            "Science": {"type": "api", "url": "https://opentdb.com/api.php?amount=1&category=17&type=multiple"}
        }
        self.categories = list(self.category_data.keys())
        num_categories = len(self.categories)
        button_height = 80
        button_spacing = 20
        total_buttons_height = num_categories * button_height + (num_categories - 1) * button_spacing+50
        start_y = (720 - total_buttons_height) // 2
        self.category_buttons = [QuizButton((400, start_y + i * (button_height + button_spacing)), category) for i, category in enumerate(self.categories)]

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

    def _generate_math_question(self):
        op = random.choice(['+', '-', '*', '/'])
        if self.category == "Math":
            op = '+' # Keep it simple for the "Math" category

        if op == '+':
            num1 = random.randint(1, 20)
            num2 = random.randint(1, 20)
            correct_answer = num1 + num2
            self.question = f"What is {num1} + {num2}?"
        elif op == '-':
            num1 = random.randint(10, 30)
            num2 = random.randint(1, num1)
            correct_answer = num1 - num2
            self.question = f"What is {num1} - {num2}?"
        elif op == '*':
            num1 = random.randint(2, 12)
            num2 = random.randint(2, 12)
            correct_answer = num1 * num2
            self.question = f"What is {num1} * {num2}?"
        else: # Division
            divisor = random.randint(2, 10)
            correct_answer = random.randint(2, 10)
            dividend = divisor * correct_answer
            self.question = f"What is {dividend} / {divisor}?"

        answers = [correct_answer]
        while len(answers) < 4:
            wrong_answer = random.randint(correct_answer - 10, correct_answer + 10)
            if wrong_answer != correct_answer and wrong_answer not in answers:
                answers.append(wrong_answer)

        random.shuffle(answers)

        self.answers = [str(a) for a in answers]
        self.correct_answer_index = self.answers.index(str(correct_answer))
        self.answered = False

        for button in self.buttons:
            button.color = button.original_color
            button.triggered_time = 0

        self.loading = False

    def _fetch_question_worker_api(self, url):
        max_attempts = 2
        success = False

        for attempt in range(1, max_attempts + 1):
            try:
                response = requests.get(url, timeout=5)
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

    def _fetch_question_worker(self):
        category_info = self.category_data[self.category]
        if category_info["type"] == "local":
            self._generate_math_question()
        else: # api
            self._fetch_question_worker_api(category_info["url"])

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

        if self.screen == 'category':
            utils.draw_text_centered(img, "Choose a Category", cv2.FONT_HERSHEY_PLAIN, 3, (255, 255, 255), 3, 640, 100)
            for i, button in enumerate(self.category_buttons):
                button.check_feedback_timeout(False)
                bx, by = button.pos
                bw, bh = button.size
                current_color = button.color
                if button.is_over(cursor):
                    current_color = (80, 80, 80)

                utils.draw_rounded_rectangle(img, (bx, by), (bx + bw, by + bh), current_color, -1, 15)
                utils.draw_rounded_rectangle(img, (bx, by), (bx + bw, by + bh), (200, 200, 200), 3, 15)
                utils.draw_text_centered(img, button.text, cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2, bx + bw // 2, by + bh // 2)

                if is_click and button.is_over(cursor):
                    self.category = self.categories[i]
                    self.screen = 'quiz'
                    self.get_new_question()
                    clicked_this_frame = True
            return img, clicked_this_frame

        # Snapshot of answers to prevent race conditions during drawing
        current_answers = list(self.answers)

        utils.draw_text_centered(img, f"Score: {self.score} ({self.category})", cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 3, 930, 50)

        # Exit button
        exit_button = QuizButton((20, 20), "Exit", (100, 50))
        if exit_button.is_over(cursor):
            exit_button.color = (80, 80, 80)
        utils.draw_rounded_rectangle(img, (exit_button.pos[0], exit_button.pos[1]), (exit_button.pos[0] + exit_button.size[0], exit_button.pos[1] + exit_button.size[1]), exit_button.color, -1, 15)
        utils.draw_text_centered(img, exit_button.text, cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2, exit_button.pos[0] + exit_button.size[0] // 2, exit_button.pos[1] + exit_button.size[1] // 2)
        if is_click and exit_button.is_over(cursor):
            self.screen = 'category' # Or whatever the main menu screen is called
            self.score = 0
            clicked_this_frame = True
            # This should probably exit the app or go to a main menu, not category select
            # For now, it will go to category select and reset score
            return img, clicked_this_frame

        # Change Category button
        change_category_button = QuizButton((450, 30), "Change Category", (250, 50))
        if change_category_button.is_over(cursor):
            change_category_button.color = (80, 80, 80)
        utils.draw_rounded_rectangle(img, (change_category_button.pos[0], change_category_button.pos[1]), (change_category_button.pos[0] + change_category_button.size[0], change_category_button.pos[1] + change_category_button.size[1]), change_category_button.color, -1, 15)
        utils.draw_text_centered(img, change_category_button.text, cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, change_category_button.pos[0] + change_category_button.size[0] // 2, change_category_button.pos[1] + change_category_button.size[1] // 2)
        if is_click and change_category_button.is_over(cursor):
            self.screen = 'category'
            clicked_this_frame = True
            return img, clicked_this_frame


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
                            self.score += 4
                        else:
                            self.score -= 1
                        break
            elif self.answered: # Next/Retry button
                # Just a simple hit test for the next button, simplified
                ny = (720 // 2) - (60 // 2)
                nx = (1280 * 3 // 4) - (200 // 2)
                if cursor and cursor[0] > nx and cursor[0] < nx + 200 and cursor[1] > ny and cursor[1] < ny + 60:
                     self.get_new_question()
                     clicked_this_frame = True

        # Drawing Question
        question_lines = utils.wrap_text_to_lines(self.question, 1000, font_scale=1.2, font_thickness=2)
        question_block_height = len(question_lines) * 35
        question_start_y = 150 - question_block_height // 2

        for i, line in enumerate(question_lines):
            y_pos = question_start_y + i * 35
            cv2.putText(img, line, (100, y_pos), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 5)
            cv2.putText(img, line, (100, y_pos), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)

        # Drawing Answer Buttons
        num_answers = 4
        button_height = 80
        button_spacing = 20
        total_buttons_height = num_answers * button_height + (num_answers - 1) * button_spacing
        button_y_start = (720 + 150 - total_buttons_height) // 2 # Center buttons in the lower part

        for i, button in enumerate(self.buttons):
            if i < len(current_answers):
                button.text = current_answers[i]
                button.pos = (440, button_y_start + i * (button_height + button_spacing))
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
