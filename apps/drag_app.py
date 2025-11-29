import cv2
import time
import serial
import utils

# A class to represent our draggable rectangles
class DragRect():
    def __init__(self, pos, name, size=(200, 200)):
        self.pos = pos
        self.name = name
        self.size = size
        self.is_on = False
        self.on_color = (0, 255, 0)  # Green
        self.off_color = (0, 0, 255) # Red
        self.color = self.off_color
        self.original_color = self.off_color
        self.dragging = False
        self.triggered_time = 0

    def toggle(self):
        """Toggles the on/off state and provides feedback."""
        self.is_on = not self.is_on
        self.trigger_feedback() # Flash for feedback

    def is_over(self, cursor):
        """Check if the cursor (fingertip) is over this rectangle."""
        if not cursor:
            return False
        px, py = self.pos
        w, h = self.size
        cx, cy = cursor
        return px < cx < px + w and py < cy < py + h

    def update_pos(self, cursor, offset):
        """Update the position of the rectangle while dragging."""
        self.pos = (cursor[0] - offset[0], cursor[1] - offset[1])

    def trigger_feedback(self):
        """Provide visual feedback when triggered."""
        self.triggered_time = time.time()
        self.color = (255, 255, 255) # Flash white

    def check_feedback_timeout(self):
        """Reset color after feedback timeout."""
        if self.triggered_time > 0 and (time.time() - self.triggered_time) > 0.3:
            # After flashing, revert to the correct on/off color
            self.color = self.on_color if self.is_on else self.off_color
            self.original_color = self.color
            self.triggered_time = 0

class DragApp:
    def __init__(self, ser):
        self.rect_list = [DragRect([150, 150], "A"), DragRect([450, 150], "B"), DragRect([750, 150], "C")]
        self.dragged_rect_index = -1
        self.drag_offset = (0, 0)
        
        self.drag_mode_enabled = True
        self.can_toggle_switch = True
        self.can_send_signal = True
        
        self.ser = ser

        # Switch properties
        self.switch_pos = (120, 30)
        self.switch_size = (150, 60)

    def run(self, img, hands, cursor, dist_pinch, dist_drag, click_threshold):
        
        # Reset gesture locks if no hand is detected
        if not hands:
            self.can_toggle_switch = True
            self.can_send_signal = True
        else:
            # --- Interaction Logic ---
            if dist_pinch < click_threshold:
                # Check for SWITCH interaction first
                if self.is_cursor_over_switch(cursor) and self.can_toggle_switch:
                    self.drag_mode_enabled = not self.drag_mode_enabled
                    self.can_toggle_switch = False
                # Else, check for ARDUINO interaction
                elif self.can_send_signal:
                    for i, rect in enumerate(self.rect_list):
                        if rect.is_over(cursor):
                            if self.ser:
                                state_signal = "ON" if not rect.is_on else "OFF"
                                signal = f"{i+1}:{state_signal}".encode('utf-8')
                                self.ser.write(signal)
                                print(f"Sent signal '{signal.decode()}' to Arduino.")
                            rect.toggle()
                            self.can_send_signal = False
                            break
            
            # Reset gesture locks when fingers move apart
            if dist_pinch > click_threshold + 15:
                self.can_toggle_switch = True
                self.can_send_signal = True
            
            # --- Dragging Logic (Index-Middle pinch) ---
            if self.drag_mode_enabled:
                if self.dragged_rect_index != -1:
                    if dist_drag > click_threshold + 10:
                        self.rect_list[self.dragged_rect_index].dragging = False
                        self.dragged_rect_index = -1
                    else:
                        self.rect_list[self.dragged_rect_index].update_pos(cursor, self.drag_offset)
                else:
                    for i, rect in enumerate(self.rect_list):
                        if rect.is_over(cursor):
                            if dist_drag < click_threshold:
                                rect.dragging = True
                                self.dragged_rect_index = i
                                self.drag_offset = (cursor[0] - rect.pos[0], cursor[1] - rect.pos[1])
                                break
        
        # If drag mode is turned off, ensure no rect is left in a dragging state
        if not self.drag_mode_enabled and self.dragged_rect_index != -1:
            self.rect_list[self.dragged_rect_index].dragging = False
            self.dragged_rect_index = -1
            
        # --- Drawing ---
        overlay = img.copy()
        alpha = 0.4

        for rect in self.rect_list:
            rect.check_feedback_timeout()
            px, py = rect.pos
            w, h = rect.size
            is_hovered = rect.is_over(cursor) and self.drag_mode_enabled and self.dragged_rect_index == -1

            current_color = rect.color
            if rect.dragging:
                current_color = (255, 0, 0)
            elif is_hovered and not rect.triggered_time:
                current_color = (200, 200, 255)

            utils.draw_rounded_rectangle(overlay, (int(px), int(py)), (int(px + w), int(py + h)), current_color, -1, 20)

        img = cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0)

        for rect in self.rect_list:
            px, py = rect.pos
            w, h = rect.size
            # Draw outline
            utils.draw_rounded_rectangle(img, (int(px), int(py)), (int(px + w), int(py + h)), (255, 255, 255), 3, 20)
            # Draw text
            utils.draw_text_centered(img, rect.name, cv2.FONT_HERSHEY_SIMPLEX, 3, (255, 255, 255), 3, int(px + w // 2), int(py + h // 2))


        # Draw the On/Off Switch
        sx, sy = self.switch_pos
        sw, sh = self.switch_size
        
        # Background
        utils.draw_rounded_rectangle(img, (sx, sy), (sx + sw, sy + sh), (50, 50, 50), -1, 30)
        utils.draw_rounded_rectangle(img, (sx, sy), (sx + sw, sy + sh), (255, 255, 255), 2, 30)
        
        # Label
        utils.draw_text_centered(img, "MODE:", cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 2, sx - 60, sy + 30)
        
        # Toggle Slider
        if self.drag_mode_enabled:
            # Draw Green ON state
            utils.draw_rounded_rectangle(img, (sx + sw // 2, sy + 5), (sx + sw - 5, sy + sh - 5), (0, 255, 0), -1, 25)
            utils.draw_text_centered(img, "DRAG", cv2.FONT_HERSHEY_PLAIN, 1.5, (255, 255, 255), 2, sx + sw // 4, sy + sh // 2)
        else:
            # Draw Red OFF state
            utils.draw_rounded_rectangle(img, (sx + 5, sy + 5), (sx + sw // 2, sy + sh - 5), (0, 0, 255), -1, 25)
            utils.draw_text_centered(img, "CLICK", cv2.FONT_HERSHEY_PLAIN, 1.5, (255, 255, 255), 2, sx + 3 * sw // 4, sy + sh // 2)
            
        return img

    def is_cursor_over_switch(self, cursor):
        if not cursor:
            return False
        px, py = self.switch_pos
        w, h = self.switch_size
        cx, cy = cursor
        return px < cx < px + w and py < cy < py + h

