import cv2
import numpy as np
import math
import utils

class GraphApp:
    def __init__(self):
        self.equation = "sin(x)"
        self.temp_equation = "sin(x)"
        self.graph_surface = None
        self.needs_redraw = True
        self.error_message = ""
        
        # Dimensions
        self.screen_width = 1280
        self.screen_height = 720
        
        # Graph Area
        self.graph_rect = (0, 0, 1280, 720) # Fullscreen graph
        
        # Graph Viewport (World Coordinates)
        self.x_min = -10.0

        self.x_max = 10.0
        self.y_min = -6.0
        self.y_max = 6.0
        
        # Interaction State
        self.is_dragging = False
        self.last_cursor = None
        
        self.is_zooming = False
        self.last_zoom_dist = 0
        self.zoom_smoothing_buffer = []
        self.zoom_smoothing_window = 5
        
        # History State
        # Added heart, square, sphere (top-half), and 'atmos' approximations
        self.history = [
            "(x^2+y^2-1)**3 - x^2*y^3 = 0", # Implicit Heart
            "(x**2)**(1/3) + 0.9*(3.3-x**2)**0.5 * sin(10*pi*x)", 
            "(abs(x)<=3) * 3 * sin(500*x)", # Filled Square
            "sqrt(9-x**2) * sin(500*x)", # Filled Circle
            "3 * asin(sin(x))", # Triangle Wave
            "sin(x)*cos(20*x)" # Atmos (Wave Packet)
        ]
        self.show_history = False
        self.history_scroll_y = 0
        self.history_velocity_y = 0 # For momentum scrolling
        self.scroll_smoothing_buffer = [] # Buffer for smoothing scroll deltas

        # Moving Panel State
        self.is_moving_panel = False
        self.last_panel_cursor = None

        # Text Scrolling State
        self.text_scroll_x = 0
        self.is_scrolling_text = False
        self.last_scroll_cursor_x = 0
        self.pinch_start_pos = None
        self.pinch_started_on_button = False
        
        # Controls Area
        self.controls_x = 890 # Adjusted to fit panel on screen (width ~374)
        self.controls_y = 30
        self.btn_w = 80  # Slightly narrower for 4 cols
        self.btn_h = 45  # Further shortened to fit 9 rows on screen
        self.gap = 8
        
        # Keypad Layout (4 columns)
        # Replaced floor, ceil, deg with y, =, , to support system equations
        self.labels = [
            ["sin", "cos", "tan", "C"],
            ["asin", "acos", "atan", "Del"],
            ["log", "ln", "sqrt", "^"],
            ["(", ")", "abs", "/"],
            ["7", "8", "9", "*"],
            ["4", "5", "6", "-"],
            ["1", "2", "3", "+"],
            ["0", ".", "x", "y"],
            ["pi", "e", "=", "rad"],
            ["floor", "ceil", "sign", "deg"] # 10th row
        ]
        
        self.buttons = []
        self.init_buttons() # Dynamic init
        
        # Plot Button (Big)
        self.update_layout() # Initial placement

        self.math_scope = {
            "sin": np.sin,
            "cos": np.cos,
            "tan": np.tan,
            "asin": np.arcsin,
            "acos": np.arccos,
            "atan": np.arctan,
            "sqrt": np.sqrt,
            "log": np.log,
            "log10": np.log10,
            "exp": np.exp,
            "pi": np.pi,
            "e": np.e,
            "abs": np.abs,
            "pow": np.power,
            "floor": np.floor,
            "ceil": np.ceil,
            "degrees": np.degrees,
            "radians": np.radians,
            "max": np.maximum,
            "min": np.minimum,
            "sign": np.sign
        }

    def init_buttons(self):
        self.buttons = []
        for r, row in enumerate(self.labels):
            for c, label in enumerate(row):
                # Colors (Dark Theme)
                if label in ["C", "Del"]:
                    color = (50, 40, 180) # Red-ish
                elif label in ["x", "y", "sin", "cos", "tan", "asin", "acos", "atan", "ln", "log", "sqrt", "(", ")", "^", "abs", "floor", "ceil", "deg", "sign", "rad"]:
                    color = (80, 40, 80) # Purple-ish (Functions & Vars)
                elif label in ["+", "-", "*", "/", "=", "%"]:
                    color = (0, 100, 200) # Blue-ish (Operators)
                elif label in ["pi", "e"]:
                     color = (0, 100, 100) # Teal-ish (Constants)
                else:
                    color = (50, 50, 50) # Dark Grey numbers
                
                # Placeholder, pos updated later
                self.buttons.append(utils.Button((0, 0), (self.btn_w, self.btn_h), label, color=color, text_color=(220, 220, 220)))
        
        self.btn_plot = utils.Button((0, 0), 
                                     (0, 0), "PLOT", color=(0, 150, 0), text_color=(255, 255, 255))
        
        self.btn_home = utils.Button((0, 0), (self.btn_w, self.btn_h), "Home", color=(100, 100, 100), text_color=(255, 255, 255))
        self.btn_history = utils.Button((0, 0), (self.btn_w, self.btn_h), "Hist", color=(100, 100, 100), text_color=(255, 255, 255))

    def set_equation(self, eq):
        """Sets the equation from external source (e.g. calculator)"""
        if not eq: return
        self.equation = str(eq)
        self.temp_equation = str(eq)
        
        # Add to history if unique
        if not self.history or self.history[-1] != self.equation:
            self.history.append(self.equation)
            if len(self.history) > 20: self.history.pop(0)
            
        self.needs_redraw = True

    def update_layout(self):
        # 4 Columns -> Width = 4*80 + 3*8 = 320 + 24 = 344
        # Controls start at 910.
        
        idx = 0
        for r, row in enumerate(self.labels):
            for c, label in enumerate(row):
                x = self.controls_x + c * (self.btn_w + self.gap)
                # Offset y by Input Box (80) + Plot Row (60)
                y = self.controls_y + 140 + r * (self.btn_h + self.gap)
                self.buttons[idx].pos = (x, y)
                idx += 1
        
        # Layout Plot and Home buttons (Above keypad)
        plot_y = self.controls_y + 80
        
        # Home button (Left)
        self.btn_home.pos = (self.controls_x, plot_y)
        
        # History button (Next to Home)
        self.btn_history.pos = (self.controls_x + self.btn_w + self.gap, plot_y)
        
        # Plot button (Right, spanning remaining 2 cols)
        # Width = 2*btn_w + 1*gap = 160 + 8 = 168
        plot_w = 2 * self.btn_w + 1 * self.gap
        self.btn_plot.size = (plot_w, self.btn_h)
        self.btn_plot.pos = (self.controls_x + 2 * (self.btn_w + self.gap), plot_y)

    def _fix_implicit_multiplication(self, eq):
        """
        Inserts '*' where multiplication is implicit.
        """
        import re
        
        # 1. Number followed by variable/function/paren/constant
        # Exclude 'log10' (digits) from being split
        eq = re.sub(r'(?<!log1)(\d)([a-zA-Z(])', r'\1*\2', eq)
        
        # 2. Closing paren followed by anything that isn't an operator or closing paren
        # Matches: )x, )2, )sin, )(, )pi
        eq = re.sub(r'\)(["w\d(])', r')*\1', eq)
        
        # 3. Variable/Constant followed by Function/Paren/Variable/Constant
        
        # x or y followed by letter or (
        # Exclude 'exp' (e followed by x) and 'max' (a followed by x)
        # Handle x
        eq = re.sub(r'(?<![ea])(x)([a-zA-Z(])', r'\1*\2', eq)
        # Handle y (new)
        eq = re.sub(r'(?<![a-zA-Z])(y)([a-zA-Z(])', r'\1*\2', eq)
        
        # e followed by letter or (
        # Exclude 'exp' (e followed by xp)
        eq = re.sub(r'(e)(x(?!p)|\()', r'\1*\2', eq)
        
        # pi followed by letter or (
        eq = re.sub(r'(pi)([a-zA-Z(])', r'\1*\2', eq)
        
        return eq

    def _parse_linear_coefs(self, eq_str):
        """
        Parses a linear equation string (e.g., '4x+y=7') into coefficients a, b, c
        for the form: ax + by + c = 0.
        Verifies if the equation is actually linear.
        """
        try:
            # 1. Split into LHS and RHS
            if "=" in eq_str:
                lhs, rhs = eq_str.split("=", 1)
            else:
                lhs, rhs = eq_str, "0"
            
            # 2. Form expression: LHS - (RHS)
            expr = f"({lhs}) - ({rhs})"
            
            # 3. Clean up expression (implicit mult, power) - re-use existing fix
            expr = expr.replace("^", "**")
            expr = self._fix_implicit_multiplication(expr)
            
            # 4. Evaluate at 3 points to find a, b, c
            # Form: F(x, y) = ax + by + c
            scope = self.math_scope.copy()
            
            # c = F(0, 0)
            scope['x'] = 0; scope['y'] = 0
            c = eval(expr, {"__builtins__": None}, scope)
            
            # a + c = F(1, 0)  => a = F(1, 0) - c
            scope['x'] = 1; scope['y'] = 0
            val_10 = eval(expr, {"__builtins__": None}, scope)
            a = val_10 - c
            
            # b + c = F(0, 1) => b = F(0, 1) - c
            scope['x'] = 0; scope['y'] = 1
            val_01 = eval(expr, {"__builtins__": None}, scope)
            b = val_01 - c
            
            # Check for NaN/Inf
            if not (np.isfinite(a) and np.isfinite(b) and np.isfinite(c)):
                return None
            
            # 5. Verify Linearity
            # Check F(1, 1) vs a(1) + b(1) + c
            scope['x'] = 1; scope['y'] = 1
            val_11 = eval(expr, {"__builtins__": None}, scope)
            predicted_11 = a * 1 + b * 1 + c
            
            # Also check a random point to be safe, e.g., (2, -3)
            scope['x'] = 2; scope['y'] = -3
            val_rand = eval(expr, {"__builtins__": None}, scope)
            predicted_rand = a * 2 + b * -3 + c
            
            if abs(val_11 - predicted_11) > 1e-5 or abs(val_rand - predicted_rand) > 1e-5:
                return None # Not linear (e.g., y = x^2)
            
            return a, b, c
        except Exception:
            return None

    def _solve_and_plot_system(self, img, eq_list, x_min, x_max, y_min, y_max, scale_x, scale_y, center_x, center_y, w, h):
        """Solves a system of 2 linear equations and plots them."""
        # Helper to draw line
        def draw_line_from_coefs(a, b, c, color):
            if abs(b) > 1e-9:
                # y = (-a*x - c) / b
                y1 = (-a * x_min - c) / b
                y2 = (-a * x_max - c) / b
                
                px1 = 0
                if np.isfinite(y1):
                    py1 = int((y_max - y1) * scale_y)
                else:
                    py1 = -10000 # Off screen
                    
                px2 = w
                if np.isfinite(y2):
                    py2 = int((y_max - y2) * scale_y)
                else:
                    py2 = -10000 # Off screen
                
                # Clip coordinates to prevent integer overflow in cv2.line
                py1 = max(-20000, min(20000, py1))
                py2 = max(-20000, min(20000, py2))
                
                cv2.line(img, (px1, py1), (px2, py2), color, 2, cv2.LINE_AA)
            elif abs(a) > 1e-9:
                # x = -c / a (Vertical line)
                val_x = -c / a
                px = int((val_x - x_min) * scale_x)
                if 0 <= px < w:
                    cv2.line(img, (px, 0), (px, h), color, 2, cv2.LINE_AA)

        if len(eq_list) == 2:
            coefs1 = self._parse_linear_coefs(eq_list[0])
            coefs2 = self._parse_linear_coefs(eq_list[1])
            
            if coefs1 is None or coefs2 is None:
                self.error_message = "Invalid Linear Eqs"
                return
                
            a1, b1, c1 = coefs1
            a2, b2, c2 = coefs2
            
            draw_line_from_coefs(a1, b1, c1, (0, 255, 255)) # Cyan
            draw_line_from_coefs(a2, b2, c2, (255, 0, 255)) # Magenta
            
            # Solve Intersection
            try:
                A = np.array([[a1, b1], [a2, b2]])
                B = np.array([-c1, -c2])
                solution = np.linalg.solve(A, B)
                sol_x, sol_y = solution[0], solution[1]
                self.error_message = f"x={sol_x:.2f}, y={sol_y:.2f}"
                
                px = int((sol_x - x_min) * scale_x)
                py = int((y_max - sol_y) * scale_y)
                if 0 <= px < w and 0 <= py < h:
                    cv2.circle(img, (px, py), 6, (0, 0, 255), -1)
                    cv2.circle(img, (px, py), 8, (255, 255, 255), 2)
            except np.linalg.LinAlgError:
                self.error_message = "Parallel/No Unique"
        
        elif len(eq_list) == 1:
            # Single line case
            coefs = self._parse_linear_coefs(eq_list[0])
            if coefs:
                a, b, c = coefs
                draw_line_from_coefs(a, b, c, (0, 255, 255))
                self.error_message = ""
            else:
                 self.error_message = "Not Linear/Supported"

    def generate_graph(self):
        w, h = self.graph_rect[2], self.graph_rect[3]
        img = np.zeros((h, w, 3), dtype=np.uint8)
        
        # Background - Dark scientific feel
        img[:] = (30, 30, 35)
        
        # Viewport
        x_min, x_max = self.x_min, self.x_max
        y_min, y_max = self.y_min, self.y_max
        
        # Avoid zero division
        if x_max == x_min: x_max += 0.1
        if y_max == y_min: y_max += 0.1
        
        scale_x = w / (x_max - x_min)
        scale_y = h / (y_max - y_min)
        
        # Origin in screen coords
        center_x = int(-x_min * scale_x)
        center_y = int(y_max * scale_y)
        
        # Draw Grid Lines
        grid_color = (60, 60, 70)
        text_color = (150, 150, 160)
        
        # Determine grid step based on zoom level
        x_range = x_max - x_min
        y_range = y_max - y_min
        
        # Simple dynamic step
        step_x = 10 ** math.floor(math.log10(x_range / 5))
        if x_range / step_x < 5: step_x /= 2
        
        step_y = 10 ** math.floor(math.log10(y_range / 5))
        if y_range / step_y < 5: step_y /= 2

        # Vertical grid
        start_i = math.floor(x_min / step_x)
        end_i = math.ceil(x_max / step_x)
        
        for i in range(start_i, end_i + 1):
            val = i * step_x
            px = int((val - x_min) * scale_x)
            if 0 <= px < w:
                cv2.line(img, (px, 0), (px, h), grid_color, 1)
                if abs(val) > 1e-9: # Skip near 0
                    cv2.putText(img, f"{val:.1f}", (px + 2, min(h-5, max(5, center_y + 20))), 
                                cv2.FONT_HERSHEY_PLAIN, 0.8, text_color, 1)

        # Horizontal grid
        start_j = math.floor(y_min / step_y)
        end_j = math.ceil(y_max / step_y)
        
        for j in range(start_j, end_j + 1):
            val = j * step_y
            py = int((y_max - val) * scale_y)
            if 0 <= py < h:
                cv2.line(img, (0, py), (w, py), grid_color, 1)
                if abs(val) > 1e-9:
                     cv2.putText(img, f"{val:.1f}", (min(w-30, max(5, center_x + 8)), py - 2), 
                                 cv2.FONT_HERSHEY_PLAIN, 0.8, text_color, 1)
        
        # Draw Main Axes (Brighter)
        axis_color = (180, 180, 190)
        if 0 <= center_y < h:
            cv2.line(img, (0, center_y), (w, center_y), axis_color, 2)
        if 0 <= center_x < w:
            cv2.line(img, (center_x, 0), (center_x, h), axis_color, 2)
            
        # Decision Logic: System vs Implicit Linear vs Explicit Function
        is_system = "," in self.equation
        
        # Refined Implicit Logic:
        # We prefer Explicit plotting (smoother) for:
        # 1. y = f(x) (Standard) -> handled if is_implicit is False
        # 2. x = f(y) (x=... or just f(y)) -> handled if is_implicit is False and plot_x_func detects it
        
        # So we only set is_implicit=True if:
        # 1. Contains "=" but NOT starting with "x=" (which we treat as explicit x-func)
        # 2. Contains both "x" and "y" but no "=" (implicit =0 assumption), unless it's just "x" or "y" (handled by explicit)
        
        has_eq = "=" in self.equation
        has_x = "x" in self.equation
        has_y = "y" in self.equation
        
        is_implicit = (has_eq and not self.equation.strip().startswith("x=")) or \
                      (has_x and has_y and not has_eq)
        
        if is_system:
            eq_list = [e.strip() for e in self.equation.split(",")]
            self._solve_and_plot_system(img, eq_list, x_min, x_max, y_min, y_max, scale_x, scale_y, center_x, center_y, w, h)
            
            # Add Border & Exit
            cv2.rectangle(img, (0, 0), (w, h), (100, 100, 100), 2)
            self.graph_surface = img
            self.needs_redraw = False
            return

        if is_implicit:
            # Try to parse as a single linear equation
            coefs = self._parse_linear_coefs(self.equation)
            if coefs:
                self._solve_and_plot_system(img, [self.equation], x_min, x_max, y_min, y_max, scale_x, scale_y, center_x, center_y, w, h)
                
                cv2.rectangle(img, (0, 0), (w, h), (100, 100, 100), 2)
                self.graph_surface = img
                self.needs_redraw = False
                return
            
            # Try General Implicit Plot (Contour) for Non-Linear Implicit Equations
            try:
                # 1. Prepare Equation: LHS - RHS
                eq_str = self.equation
                if "=" in eq_str:
                    lhs, rhs = eq_str.split("=", 1)
                    expr = f"({lhs}) - ({rhs})"
                else:
                    expr = eq_str # Assume expression is value Z (surface), zero crossing is contour
                
                expr = expr.replace("^", "**")
                expr = self._fix_implicit_multiplication(expr)
                
                # 2. Create Grid (Downsampled for speed)
                res_scale = 0.25 
                gw = int(w * res_scale)
                gh = int(h * res_scale)
                
                # Grid: rows are y (top to bottom: y_max to y_min), cols are x (left to right: x_min to x_max)
                xs = np.linspace(x_min, x_max, gw)
                ys = np.linspace(y_max, y_min, gh)
                X, Y = np.meshgrid(xs, ys)
                
                # 3. Evaluate
                scope = self.math_scope.copy()
                scope['x'] = X
                scope['y'] = Y
                
                Z = eval(expr, {"__builtins__": None}, scope)
                
                # 4. Find Contours (Zero Crossing)
                if isinstance(Z, np.ndarray):
                    # Handle NaNs and Infs
                    Z = np.nan_to_num(Z, nan=1e9, posinf=1e9, neginf=-1e9)
                    
                    # Create binary mask: Z > 0
                    binary = (Z > 0).astype(np.uint8) * 255
                    
                    # Find contours on binary mask
                    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
                    
                    # Scale contours back to screen coordinates
                    scale_factor = 1.0 / res_scale
                    for cnt in contours:
                        cnt = cnt * scale_factor
                        cnt = cnt.astype(np.int32)
                        cv2.polylines(img, [cnt], False, (0, 255, 255), 2, cv2.LINE_AA)
                    
                    cv2.rectangle(img, (0, 0), (w, h), (100, 100, 100), 2)
                    self.graph_surface = img
                    self.needs_redraw = False
                    self.error_message = ""
                    return
            except Exception:
                pass # Fallback to standard plotting if implicit eval fails (e.g. variable name error)
        
        # Plot Function (Explicit y = f(x) OR x = f(y))
        points = []
        resolution = 1000 # Optimized for performance
        
        equation_fixed = self.equation
        
        # Safety cleanup for invalid operator sequences
        equation_fixed = equation_fixed.replace("*/", "/")
        equation_fixed = equation_fixed.replace("/*", "*")
        equation_fixed = equation_fixed.replace("^/", "/")
        equation_fixed = equation_fixed.replace("/^", "^")
        
        equation_fixed = equation_fixed.replace("^", "**")
        equation_fixed = self._fix_implicit_multiplication(equation_fixed)
        
        # Auto-close parentheses
        open_count = equation_fixed.count('(')
        close_count = equation_fixed.count(')')
        if open_count > close_count:
            equation_fixed += ')' * (open_count - close_count)
        
        # Determine Plot Mode: Y=f(x) (Standard) vs X=f(y)
        # If equation starts with "x=" OR (has 'y' and no 'x'), assume X=f(y)
        # Note: 'max', 'exp' contain 'x', so we need careful check or assumption.
        # Simple check: if we failed linear implicit check above, and we have 'y' variables...
        
        plot_x_func = False
        if equation_fixed.startswith("x="):
            plot_x_func = True
            equation_fixed = equation_fixed[2:]
        elif "y" in self.equation and "x" not in self.equation:
             plot_x_func = True
        
        # Plot Style
        line_color = (0, 255, 255) # Cyan/Yellowish
        glow_color = (0, 100, 100)
        
        valid_points_segments = []
        current_segment = []

        try:
            if plot_x_func:
                # Plot x = f(y)
                step = (y_max - y_min) / resolution
                
                for i in range(resolution + 1):
                    val_y = y_min + i * step
                    if abs(val_y) < 1e-9: val_y = 0
                    
                    scope = self.math_scope.copy()
                    scope['y'] = val_y
                    # Ensure x is not used/set to something safe or None
                    
                    try:
                        val_x = eval(equation_fixed, {"__builtins__": None}, scope)
                        
                        if isinstance(val_x, complex) or math.isnan(val_x) or math.isinf(val_x):
                            if current_segment:
                                valid_points_segments.append(current_segment)
                                current_segment = []
                            continue
                            
                        px = int((val_x - x_min) * scale_x)
                        py = int((y_max - val_y) * scale_y)
                        
                        # Optimization & Asymptote check (Horizontal this time)
                        if current_segment:
                            prev_px, prev_py = current_segment[-1]
                            if abs(px - prev_px) > w * 0.9: 
                                 valid_points_segments.append(current_segment)
                                 current_segment = []
                        
                        if -w < px < 2*w:
                            current_segment.append((px, py))
                        elif current_segment:
                            current_segment.append((px, py))
                            valid_points_segments.append(current_segment)
                            current_segment = []
                        
                    except Exception:
                        if current_segment:
                            valid_points_segments.append(current_segment)
                            current_segment = []
                        continue
            else:
                # Plot y = f(x) (Standard)
                step = (x_max - x_min) / resolution
                
                for i in range(resolution + 1):
                    val_x = x_min + i * step
                    if abs(val_x) < 1e-9: val_x = 0
                    
                    scope = self.math_scope.copy()
                    scope['x'] = val_x
                    
                    try:
                        val_y = eval(equation_fixed, {"__builtins__": None}, scope)
                        
                        if isinstance(val_y, complex) or math.isnan(val_y) or math.isinf(val_y):
                            if current_segment:
                                valid_points_segments.append(current_segment)
                                current_segment = []
                            continue
                            
                        px = int((val_x - x_min) * scale_x)
                        py = int((y_max - val_y) * scale_y)
                        
                        # Vertical asymptote check
                        if current_segment:
                            prev_px, prev_py = current_segment[-1]
                            if abs(py - prev_py) > h * 0.9: 
                                 valid_points_segments.append(current_segment)
                                 current_segment = []
                        
                        # Optimize: Don't store points excessively far off screen
                        if -h < py < 2*h:
                            current_segment.append((px, py))
                        elif current_segment:
                            # Add one point off screen to ensure line extends to edge
                            current_segment.append((px, py))
                            valid_points_segments.append(current_segment)
                            current_segment = []
                        
                    except Exception:
                        if current_segment:
                            valid_points_segments.append(current_segment)
                            current_segment = []
                        continue
            
            if current_segment:
                valid_points_segments.append(current_segment)

            # Draw Lines
            for segment in valid_points_segments:
                if len(segment) > 1:
                    pts = np.array(segment, np.int32)
                    pts = pts.reshape((-1, 1, 2))
                    
                    cv2.polylines(img, [pts], False, glow_color, 4, cv2.LINE_AA)
                    cv2.polylines(img, [pts], False, line_color, 2, cv2.LINE_AA)

            self.error_message = ""
        except Exception as e:
            self.error_message = "Error"
            # print(f"Graph Error: {e}")

        # Add Border
        cv2.rectangle(img, (0, 0), (w, h), (100, 100, 100), 2)
        
        self.graph_surface = img
        self.needs_redraw = False

    def handle_gestures(self, cursor, is_pinched, hands, panel_rect):
        # PRIORITY: If moving panel, don't interact with graph
        if self.is_moving_panel: return

        gx, gy, gw, gh = self.graph_rect
        px, py, pw, ph = panel_rect
        
        # 1. Zooming (Two Hands + Pinching)
        is_zooming_gesture = False
        if len(hands) == 2:
            # Check if BOTH hands are pinching
            # Thumb is 4, Index is 8
            h1_lm = hands[0]['lmList']
            h2_lm = hands[1]['lmList']
            
            d1 = math.hypot(h1_lm[4][0] - h1_lm[8][0], h1_lm[4][1] - h1_lm[8][1])
            d2 = math.hypot(h2_lm[4][0] - h2_lm[8][0], h2_lm[4][1] - h2_lm[8][1])
            
            threshold = 50
            if d1 < threshold and d2 < threshold:
                is_zooming_gesture = True
                
                h1 = hands[0]['center']
                h2 = hands[1]['center']
                
                # Calculate distance between the two hands
                dist_raw = math.hypot(h1[0] - h2[0], h1[1] - h2[1])
                
                # Apply smoothing
                self.zoom_smoothing_buffer.append(dist_raw)
                if len(self.zoom_smoothing_buffer) > self.zoom_smoothing_window:
                    self.zoom_smoothing_buffer.pop(0)
                
                dist = sum(self.zoom_smoothing_buffer) / len(self.zoom_smoothing_buffer)
                
                if not self.is_zooming:
                    self.is_zooming = True
                    self.last_zoom_dist = dist
                else:
                    if self.last_zoom_dist > 0:
                        # Calculate ratio of change
                        ratio = self.last_zoom_dist / dist 
                        
                        # Apply a sensitivity factor to make it smoother
                        sensitivity = 2.5 # Reduced from 0.5 for smoother zoom
                        ratio = 1.0 + (ratio - 1.0) * sensitivity
                        
                        # Apply Zoom relative to center
                        cx = (self.x_min + self.x_max) / 2
                        cy = (self.y_min + self.y_max) / 2
                        
                        width = (self.x_max - self.x_min) * ratio
                        height = (self.y_max - self.y_min) * ratio
                        
                        self.x_min = cx - width / 2
                        self.x_max = cx + width / 2
                        self.y_min = cy - height / 2
                        self.y_max = cy + height / 2
                        
                        self.needs_redraw = True
                        self.last_zoom_dist = dist
                
                # Cancel dragging if zooming
                self.is_dragging = False
                return
        
        if not is_zooming_gesture:
            self.is_zooming = False
            self.zoom_smoothing_buffer = [] # Reset buffer

        # 2. Panning (One Hand Pinch inside Graph)
        if cursor and is_pinched:
            cx, cy = cursor
            
            # Check if cursor is over the panel
            if px < cx < px + pw and py < cy < py + ph:
                # If over panel, DO NOT pan graph (allows button clicks to work)
                self.is_dragging = False
                return

            # Check if cursor inside graph
            if gx < cx < gx + gw and gy < cy < gy + gh:
                if not self.is_dragging:
                    self.is_dragging = True
                    self.last_cursor = (cx, cy)
                else:
                    dx = cx - self.last_cursor[0]
                    dy = cy - self.last_cursor[1]
                    
                    # Filter out massive jumps (tracking glitches)
                    if abs(dx) > 100 or abs(dy) > 100:
                         self.last_cursor = (cx, cy)
                         dx = 0
                         dy = 0
                    
                    # Convert pixels to graph units
                    x_range = self.x_max - self.x_min
                    y_range = self.y_max - self.y_min
                    
                    move_x = -dx * (x_range / gw)
                    move_y = dy * (y_range / gh) # Y screen is inverted
                    
                    self.x_min += move_x
                    self.x_max += move_x
                    self.y_min += move_y
                    self.y_max += move_y
                    
                    self.last_cursor = (cx, cy)
                    self.needs_redraw = True
            else:
                self.is_dragging = False
        else:
            self.is_dragging = False

    def run(self, img, cursor, is_click, is_pinched, hands):
        # Determine panel rectangle and handle for movement
        panel_rect_x = self.controls_x - 15
        panel_rect_y = self.controls_y
        # Fixed width for 4 columns: 4 * 80 + 3 * 8 = 344. Plus padding 30 = 374.
        panel_rect_w = self.btn_w * 4 + self.gap * 3 + 30 
        
        # Using current coords for input box (needed for height calc)
        input_box_x = self.controls_x
        input_box_y = self.controls_y + 20
        input_box_w = self.btn_w * 4 + self.gap * 3 # Adjusted for 4 columns
        input_box_h = 60

        # Height calculations based on new btn_h=45 and 9 rows
        # input_box_h = 60
        # gap_above_plot_row = (plot_y - input_box_y - input_box_h) = (controls_y + 80) - (controls_y + 20 + 60) = 0
        # height_up_to_plot_row = (plot_y - panel_rect_y) + btn_h = (controls_y + 80 - controls_y) + 45 = 80 + 45 = 125
        # Total height of buttons = len(self.labels) * (btn_h + gap) - gap
        # first_key_row_y = controls_y + 140. plot_btn_bottom = controls_y + 80 + 45 = controls_y + 125.
        # gap_plot_to_keys = first_key_row_y - plot_btn_bottom = (controls_y + 140) - (controls_y + 125) = 15
        
        # Total panel height:
        # Top padding (panel_rect_y - controls_y) + input_box_h + gap_input_to_plot + plot_btn_h + gap_plot_to_keys + keys_height + bottom_padding
        # (20) + 60 + (80-80) + 50 + 15 + (9 * 53 - 8) + 15 = 20 + 60 + 0 + 50 + 15 + 469 + 15 = 629
        
        panel_height_content = (input_box_y - panel_rect_y) + input_box_h + \
                                (self.controls_y + 80 + self.btn_h - (input_box_y + input_box_h)) + \
                                (self.controls_y + 140 - (self.controls_y + 80 + self.btn_h)) + \
                                (len(self.labels) * (self.btn_h + self.gap) - self.gap)
        panel_rect_h = panel_height_content + 30 # Add total top/bottom padding
        
        # 1. Handle Panel Interaction (Move or Scroll)
        if cursor and is_pinched:
            cx, cy = cursor
            
            # Initialize start position if new pinch
            if self.pinch_start_pos is None:
                self.pinch_start_pos = (cx, cy)
                
                # Check if we started on a button (to increase resistance)
                self.pinch_started_on_button = False
                for btn in self.buttons:
                    if btn.is_over((cx, cy)):
                        self.pinch_started_on_button = True
                        break
                if not self.pinch_started_on_button and self.btn_plot.is_over((cx, cy)):
                    self.pinch_started_on_button = True
            
            # Calculate distance moved from start of pinch
            dist_moved = math.hypot(cx - self.pinch_start_pos[0], cy - self.pinch_start_pos[1])
            
            # Dynamic Threshold: Higher if on a button (prevent accidental drags when typing)
            drag_threshold = 60 if self.pinch_started_on_button else 20
            
            # Check if we are already in a state or need to transition
            if self.is_scrolling_text:
                 # Continue scrolling
                 dx = cx - self.last_scroll_cursor_x
                 self.text_scroll_x -= dx 
                 self.last_scroll_cursor_x = cx
                 
            elif self.is_moving_panel:
                 # Continue moving panel
                 dx = cx - self.last_panel_cursor[0]
                 dy = cy - self.last_panel_cursor[1]
                 self.controls_x += int(dx)
                 self.controls_y += int(dy)
                 self.last_panel_cursor = (cx, cy)
                 self.update_layout()
                 
            elif dist_moved > drag_threshold:
                 # We have moved enough to consider this a drag! 
                 # Decide WHAT we are dragging based on the START position
                 sx, sy = self.pinch_start_pos
                 
                 # Check if start pos was in input box
                 in_input = (input_box_x < sx < input_box_x + input_box_w and 
                             input_box_y < sy < input_box_y + input_box_h)
                 
                 # Check if start pos was in panel
                 in_panel = (panel_rect_x < sx < panel_rect_x + panel_rect_w and 
                             panel_rect_y < sy < panel_rect_y + panel_rect_h)

                 if in_input:
                     self.is_scrolling_text = True
                     self.last_scroll_cursor_x = cx # Reset relative tracking to current
                 elif in_panel:
                     self.is_moving_panel = True
                     self.last_panel_cursor = (cx, cy)
        else:
            self.is_moving_panel = False
            self.is_scrolling_text = False
            self.pinch_start_pos = None
            self.pinch_started_on_button = False

        # 2. Handle Graph Gestures (Pan/Zoom)
        if not self.show_history:
            panel_rect = (panel_rect_x, panel_rect_y, panel_rect_w, panel_rect_h)
            self.handle_gestures(cursor, is_pinched, hands, panel_rect)
        else:
            self.is_dragging = False
            self.is_zooming = False
        
        # 3. Update Logic (Buttons)
        # Only allow clicking if not dragging/zooming/moving panel
        if is_click and not self.is_dragging and not self.is_zooming and not self.is_moving_panel:
            
            # History Panel Interaction
            history_handled = False
            if self.show_history:
                history_handled = True
                h_panel_x, h_panel_y = 400, 150
                h_panel_w, h_panel_h = 480, 400
                
                # Content Metrics
                item_h = 50
                total_items = len(self.history)
                content_h = total_items * item_h
                visible_h = h_panel_h - 80 # Header padding
                max_scroll = max(0, content_h - visible_h)
                
                # Handle Scrolling (Pinch/Drag)
                scrolled = False
                is_interacting = False
                
                if cursor and is_pinched:
                    cx, cy = cursor
                    if h_panel_x < cx < h_panel_x + h_panel_w and h_panel_y < cy < h_panel_y + h_panel_h:
                        is_interacting = True
                        if not hasattr(self, 'last_hist_drag_y') or self.last_hist_drag_y is None:
                            self.last_hist_drag_y = cy
                            self.hist_drag_accum = 0
                            self.history_velocity_y = 0 # Stop momentum
                            self.scroll_smoothing_buffer = [] # Reset buffer
                        else:
                            raw_dy = cy - self.last_hist_drag_y
                            
                            # Filter out massive jumps (tracking glitches)
                            if abs(raw_dy) > 100:
                                raw_dy = 0
                                
                            # Smoothing
                            self.scroll_smoothing_buffer.append(raw_dy)
                            if len(self.scroll_smoothing_buffer) > 5:
                                self.scroll_smoothing_buffer.pop(0)
                            
                            smoothed_dy = sum(self.scroll_smoothing_buffer) / len(self.scroll_smoothing_buffer)
                            
                            self.history_scroll_y -= smoothed_dy
                            # Simple velocity tracking
                            self.history_velocity_y = -smoothed_dy
                            
                            self.history_scroll_y = max(0, min(self.history_scroll_y, max_scroll))
                            self.last_hist_drag_y = cy
                            if not hasattr(self, 'hist_drag_accum'): self.hist_drag_accum = 0
                            self.hist_drag_accum += abs(raw_dy)
                        scrolled = True
                    else:
                        self.last_hist_drag_y = None
                        self.scroll_smoothing_buffer = []
                else:
                    self.last_hist_drag_y = None
                    self.scroll_smoothing_buffer = []
                
                # Apply Momentum
                if not is_interacting and abs(self.history_velocity_y) > 0.1:
                    self.history_scroll_y += self.history_velocity_y
                    self.history_velocity_y *= 0.92 # Friction factor
                    
                    # Clamp
                    if self.history_scroll_y < 0:
                        self.history_scroll_y = 0
                        self.history_velocity_y = 0
                    elif self.history_scroll_y > max_scroll:
                        self.history_scroll_y = max_scroll
                        self.history_velocity_y = 0
                
                # Reset accumulator if idle
                if not scrolled and not is_click:
                    self.hist_drag_accum = 0

                # Check if click is inside history panel (Selection)
                was_dragging = hasattr(self, 'hist_drag_accum') and self.hist_drag_accum > 15
                
                if is_click:
                    self.history_velocity_y = 0 # Stop momentum on any click attempt
                    if was_dragging:
                        self.hist_drag_accum = 0
                    elif h_panel_x < cursor[0] < h_panel_x + h_panel_w and h_panel_y < cursor[1] < h_panel_y + h_panel_h:
                        # Check items
                        start_y = h_panel_y + 60
                        
                        # Hit test for items
                        for i, eq in enumerate(reversed(self.history)):
                            rel_y = i * item_h - self.history_scroll_y
                            iy = start_y + rel_y
                            
                            if h_panel_y + 50 < iy < h_panel_y + h_panel_h - 10: 
                                 if h_panel_x + 20 < cursor[0] < h_panel_x + h_panel_w - 20 and iy < cursor[1] < iy + item_h - 5:
                                     self.equation = eq
                                     self.temp_equation = eq
                                     self.show_history = False
                                     self.needs_redraw = True
                                     break
                    else:
                        # Click outside closes history
                        self.show_history = False
            
            # Check Keypad
            for btn in self.buttons:
                if history_handled: break
                if btn.is_over(cursor):
                    btn.trigger_feedback()
                    
                    txt = btn.text
                    if txt == "C":
                        self.temp_equation = ""
                    elif txt == "Del":
                        eq = self.temp_equation
                        if eq.endswith("pi"):
                            self.temp_equation = eq[:-2]
                        elif eq.endswith("degrees(") or eq.endswith("radians("):
                             self.temp_equation = eq[:-8]
                        elif eq.endswith("log10("):
                             self.temp_equation = eq[:-6]
                        elif eq.endswith("asin(") or eq.endswith("acos(") or eq.endswith("atan(") or eq.endswith("sqrt(") or eq.endswith("ceil("):
                            self.temp_equation = eq[:-5]
                        elif eq.endswith("sin(") or eq.endswith("cos(") or eq.endswith("tan(") or eq.endswith("log(") or eq.endswith("exp(") or eq.endswith("abs("):
                            self.temp_equation = eq[:-4]
                        elif eq.endswith("floor("):
                             self.temp_equation = eq[:-6]
                        else:
                            self.temp_equation = eq[:-1]
                    else:
                        # Improved Input Logic
                        val_to_add = txt
                        is_func = False
                        
                        if txt == "ln": 
                            val_to_add = "log10("
                            is_func = True
                        elif txt == "log": 
                            val_to_add = "log("
                            is_func = True
                        elif txt == "deg": 
                            val_to_add = "degrees("
                            is_func = True
                        elif txt == "rad":
                            val_to_add = "radians("
                            is_func = True
                        elif txt in ["sin", "cos", "tan", "asin", "acos", "atan", "sqrt", "exp", "abs", "floor", "ceil", "sign"]:
                            val_to_add = txt + "("
                            is_func = True
                        
                        # Check for implicit multiplication
                        needs_mult = False
                        if self.temp_equation:
                            last = self.temp_equation[-1]
                            # If previous is digit, ), x, e, or i (from pi)
                            if last in "0123456789)xie": 
                                # And we are adding function, (, x, e, pi
                                if is_func or txt in ["(", "x", "e", "pi"]:
                                    needs_mult = True
                        
                        if needs_mult:
                            self.temp_equation += "*"
                        
                        # Handle Operators
                        if txt in ["+", "-", "*", "/", "^", "%"]:
                            if not self.temp_equation:
                                if txt == "-": self.temp_equation += txt
                            else:
                                last = self.temp_equation[-1]
                                if last in ["+", "-", "*", "/", "^", "%"]:
                                    if txt == "-" and last in ["*", "/", "^", "%"]:
                                        self.temp_equation += txt
                                    else:
                                        self.temp_equation = self.temp_equation[:-1] + txt
                                elif last == "(":
                                     if txt == "-": self.temp_equation += txt
                                else:
                                    self.temp_equation += txt
                        elif txt == ".":
                             # Check if valid to place decimal
                             if self.temp_equation and self.temp_equation[-1] == ")":
                                 pass # Do not allow dot after closing paren
                             else:
                                 import re
                                 parts = re.split(r'[+\-*/^()]+', self.temp_equation)
                                 if parts and "." not in parts[-1]:
                                     self.temp_equation += "."
                        else:
                            if txt.isdigit() and self.temp_equation and self.temp_equation[-1] in ")xie":
                                self.temp_equation += "*"
                            self.temp_equation += val_to_add
            
            # Check Plot Button
            if not history_handled and self.btn_plot.is_over(cursor):
                self.btn_plot.trigger_feedback()
                self.equation = self.temp_equation
                
                # Add to history if unique (last item)
                if not self.history or self.history[-1] != self.equation:
                    self.history.append(self.equation)
                    if len(self.history) > 20: self.history.pop(0)
                
                self.needs_redraw = True
            
            # Check Home Button
            if not history_handled and self.btn_home.is_over(cursor):
                self.btn_home.trigger_feedback()
                self.x_min = -10.0
                self.x_max = 10.0
                self.y_min = -6.0
                self.y_max = 6.0
                self.x_min_input = str(self.x_min)
                self.x_max_input = str(self.x_max)
                self.y_min_input = str(self.y_min)
                self.y_max_input = str(self.y_max)
                self.needs_redraw = True
                
            # Check History Button
            if not history_handled and self.btn_history.is_over(cursor):
                self.btn_history.trigger_feedback()
                self.show_history = not self.show_history

        # 4. Draw Graph Area
        if self.needs_redraw or self.graph_surface is None:
            self.generate_graph()
            
        # Overlay graph on main image
        gx, gy, gw, gh = self.graph_rect
        img[gy:gy+gh, gx:gx+gw] = self.graph_surface
        
        # 5. Draw Input Display & Controls Background
        # Main Control Panel Background
        # 1. Shadow (Offset)
        utils.draw_rounded_rectangle(img, (panel_rect_x + 8, panel_rect_y + 8), 
                                     (panel_rect_x + panel_rect_w + 8, panel_rect_y + panel_rect_h + 8), 
                                     (15, 15, 20), -1, 25)

        # 2. Main Background (Solid dark grey)
        utils.draw_rounded_rectangle(img, (panel_rect_x, panel_rect_y), 
                                     (panel_rect_x + panel_rect_w, panel_rect_y + panel_rect_h), 
                                     (45, 45, 50), -1, 25)
        
        # 3. Border
        utils.draw_rounded_rectangle(img, (panel_rect_x, panel_rect_y), 
                                     (panel_rect_x + panel_rect_w, panel_rect_y + panel_rect_h), 
                                     (90, 90, 100), 2, 25)

        # Draw Input Box (Recalculated above, but needed here for drawing)
        # Using current coords
        input_box_x = self.controls_x
        input_box_y = self.controls_y + 20
        
        utils.draw_rounded_rectangle(img, (input_box_x, input_box_y), 
                                     (input_box_x + input_box_w, input_box_y + input_box_h), 
                                     (20, 20, 20), -1, 10)
        utils.draw_rounded_rectangle(img, (input_box_x, input_box_y), 
                                     (input_box_x + input_box_w, input_box_y + input_box_h), 
                                     (100, 100, 100), 2, 10)
        
        # Text
        display_text = self.temp_equation
        if not display_text: display_text = "Enter eq..."
        
        # Calculate text metrics
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.9
        thickness = 2
        (text_w, text_h), baseline = cv2.getTextSize(display_text, font, font_scale, thickness)
        
        # Input Box Content Width
        content_w = input_box_w - 20 # 10px padding on each side
        
        # Scroll Logic
        if text_w <= content_w:
            self.text_scroll_x = 0
        else:
            # Clamp scroll
            max_scroll = text_w - content_w
            self.text_scroll_x = max(0, min(self.text_scroll_x, max_scroll))
            
        # Draw Text with Clipping
        # Define ROI on main image
        roi_x = input_box_x + 5
        roi_y = input_box_y + 5
        roi_w = input_box_w - 10
        roi_h = input_box_h - 10
        
        # Make sure ROI is valid
        if roi_x >= 0 and roi_y >= 0 and roi_x + roi_w < img.shape[1] and roi_y + roi_h < img.shape[0]:
             # Create a temp image for the text box content
             text_img = np.zeros((roi_h, roi_w, 3), dtype=np.uint8)
             # Fill with background color (Dark Grey/Black matching the box)
             text_img[:] = (20, 20, 20)
             
             # Calculate position in this temp image
             ty = (roi_h + text_h) // 2
             tx = 5 - int(self.text_scroll_x) # 5px padding inside ROI
             
             cv2.putText(text_img, display_text, (tx, ty), font, font_scale, (0, 255, 0), thickness, cv2.LINE_AA)
             
             # Copy back to main image
             img[roi_y:roi_y+roi_h, roi_x:roi_x+roi_w] = text_img
        
        # Draw Scrollbar if needed
        if text_w > content_w:
            sb_h = 4
            sb_y = input_box_y + input_box_h - 8
            sb_total_w = content_w
            
            # Thumb width
            thumb_w = max(20, int(sb_total_w * (content_w / text_w)))
            
            # Thumb position
            scroll_ratio = self.text_scroll_x / (text_w - content_w)
            thumb_x = input_box_x + 10 + int(scroll_ratio * (sb_total_w - thumb_w))
            
            # Draw track
            cv2.rectangle(img, (input_box_x + 10, sb_y), (input_box_x + 10 + sb_total_w, sb_y + sb_h), (50, 50, 50), -1)
            # Draw thumb
            cv2.rectangle(img, (thumb_x, sb_y), (thumb_x + thumb_w, sb_y + sb_h), (150, 150, 150), -1)
        
        if self.error_message:
             cv2.putText(img, self.error_message, (input_box_x + 10, input_box_y + 80), 
                    cv2.FONT_HERSHEY_PLAIN, 1, (0, 0, 255), 1)

        # 6. Draw Keypad
        for btn in self.buttons:
            btn.draw(img, cursor)
            
        self.btn_plot.draw(img, cursor)
        self.btn_home.draw(img, cursor)
        self.btn_history.draw(img, cursor)
        
        # Draw History Panel Overlay
        if self.show_history:
             h_panel_x, h_panel_y = 400, 150
             h_panel_w, h_panel_h = 480, 400
             
             # Overlay dimmer
             overlay = img.copy()
             cv2.rectangle(overlay, (0, 0), (self.screen_width, self.screen_height), (0, 0, 0), -1)
             cv2.addWeighted(overlay, 0.5, img, 0.5, 0, img)
             
             # Panel Bg
             utils.draw_rounded_rectangle(img, (h_panel_x, h_panel_y), (h_panel_x + h_panel_w, h_panel_y + h_panel_h), (30, 30, 30), -1, 15)
             utils.draw_rounded_rectangle(img, (h_panel_x, h_panel_y), (h_panel_x + h_panel_w, h_panel_y + h_panel_h), (100, 100, 100), 2, 15)
             
             # Header
             cv2.putText(img, "Equation History", (h_panel_x + 20, h_panel_y + 40), cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 255), 2)
             cv2.line(img, (h_panel_x + 10, h_panel_y + 50), (h_panel_x + h_panel_w - 10, h_panel_y + 50), (100, 100, 100), 1)
             
             # Items
             item_h = 50
             start_y = h_panel_y + 60
             visible_h = h_panel_h - 80
             content_h = len(self.history) * item_h
             
             for i, eq in enumerate(reversed(self.history)):
                 rel_y = i * item_h - self.history_scroll_y
                 iy = start_y + rel_y
                 
                 # Skip if out of view
                 if iy + item_h < start_y or iy > start_y + visible_h:
                     continue
                 
                 # Highlight hover
                 col = (200, 200, 200)
                 if cursor and h_panel_x + 20 < cursor[0] < h_panel_x + h_panel_w - 20 and iy < cursor[1] < iy + item_h - 5:
                     col = (0, 255, 0)
                     cv2.rectangle(img, (h_panel_x + 15, int(iy)), (h_panel_x + h_panel_w - 15, int(iy + item_h - 5)), (50, 50, 50), -1)
                 
                 # Truncate text if too long
                 display_eq = eq
                 max_len = 35 # Approximate max chars
                 if len(display_eq) > max_len:
                     display_eq = display_eq[:max_len-3] + "..."
                 
                 cv2.putText(img, display_eq, (h_panel_x + 30, int(iy + 30)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, col, 2)
             
             # Draw Scrollbar
             if content_h > visible_h:
                 sb_w = 6
                 sb_x = h_panel_x + h_panel_w - 10
                 sb_y = start_y
                 sb_h = visible_h
                 
                 ratio = visible_h / content_h
                 thumb_h = max(20, int(sb_h * ratio))
                 scroll_ratio = self.history_scroll_y / (content_h - visible_h)
                 thumb_y = sb_y + int(scroll_ratio * (sb_h - thumb_h))
                 
                 cv2.rectangle(img, (sb_x, sb_y), (sb_x + sb_w, sb_y + sb_h), (50, 50, 50), -1)
                 cv2.rectangle(img, (sb_x, thumb_y), (sb_x + sb_w, thumb_y + thumb_h), (150, 150, 150), -1)
        
        # Instructions overlay
        if self.is_zooming:
            utils.draw_text_centered(img, "Zooming...", cv2.FONT_HERSHEY_PLAIN, 2, (0, 255, 255), 2, 640, 360)
        elif self.is_dragging:
            utils.draw_text_centered(img, "Panning Graph...", cv2.FONT_HERSHEY_PLAIN, 2, (0, 255, 255), 2, 640, 360)
        elif self.is_moving_panel:
            utils.draw_text_centered(img, "Moving Panel...", cv2.FONT_HERSHEY_PLAIN, 2, (0, 255, 255), 2, 640, 360)
            
        return img

# Create Singleton
graph_app_instance = GraphApp()
