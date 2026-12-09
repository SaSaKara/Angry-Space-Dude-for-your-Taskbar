import random
import sys
import time
import tkinter as tk
from pathlib import Path

from pet.utils import get_work_area


class Pet:
    TICK_MS = 16
    SPEED = 200.0
    GRAVITY = 3000.0
    FIRE_DELAY = (3.0, 8.0)
    IDLE_DELAY = (4.0, 10.0)
    TURN_DELAY = (5.0, 15.0)
    QUOTE_DELAY = (12.0, 25.0)
    QUOTE_DURATION = 2.5
    FIRE_DURATION = 1.2
    FIRE_QUOTE_CHANCE = 0.45
    # Grounded poses have eight transparent rows below the soles.
    SPRITE_BOTTOM_PADDING = 8
    SPRITE_HEAD_OFFSET = 28
    IDLE_QUOTES = (
        "Courage and honour!",
        "And they shall know no fear.",
        "There is only the Emperor.",
        "He is our shield and protector.",
        "None shall find us wanting.",
        "The Emperor protects.",
        "Faith is our armour.",
        "We stand as one.",
    )
    FIRE_QUOTES = (
        "For the Emperor!",
        "Fire and bone!",
        "Woe betide!",
        "Repent, for tomorrow you die!",
        "We are His sword!",
        "For the Imperium!",
        "Hold the line!",
        "Stand and fight!",
    )
    FRAME_TIME = {
        "walk": 0.08,
        "fire": 0.07,
        "idle": 0.3,
        "drag": 0.09,
        "descend": 0.07,
    }

    def __init__(self):
        self.window = tk.Tk()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.wm_attributes("-transparentcolor", "black")
        self.window.bind("<Escape>", self.close)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<space>", self.toggle_pause)

        self.menu = tk.Menu(self.window, tearoff=0)
        self.menu.add_command(label="Pause/Resume (Space)", command=self.toggle_pause)
        self.menu.add_separator()
        self.menu.add_command(label="Exit", command=self.close)

        icon = self.resource("icon.ico")
        if icon.is_file():
            try:
                self.window.iconbitmap(str(icon))
            except tk.TclError:
                pass

        try:
            self.frames, self.can_fire = self.load_animations()
        except RuntimeError:
            self.window.destroy()
            raise

        self.label = tk.Label(self.window, bd=0, bg="black")
        self.label.pack()
        self.label.bind("<Button-3>", self.show_menu)
        self.label.bind("<Button-1>", self.start_drag)
        self.label.bind("<B1-Motion>", self.on_drag)
        self.label.bind("<ButtonRelease-1>", self.end_drag)

        self.bubble = tk.Toplevel(self.window)
        self.bubble.withdraw()
        self.bubble.overrideredirect(True)
        self.bubble.attributes("-topmost", True)
        self.bubble_text = tk.Label(
            self.bubble, bg="#f4ead2", fg="#232429", font=("Segoe UI", 10, "bold"),
            padx=10, pady=5, bd=1, relief="solid",
        )
        self.bubble_text.pack()
        self.quote = None

        self.screen_left, self.screen_top, self.screen_right, self.screen_bottom = get_work_area()
        self.state = "walk"
        self.direction = 1
        self.frame_index = 0
        self.frame_elapsed = 0.0
        self.current_frames = self.frames["walk", 1]
        self.image = None
        self.geometry = None
        self.update_image()
        self.x = float(self.screen_left)
        self.y = float(self.screen_top - self.h)
        self.vy = 0.0
        self.airborne = True
        self.has_landed_once = False

        self.elapsed = 0.0
        self.state_until = 0.0
        self.next_fire = random.uniform(*self.FIRE_DELAY)
        self.next_idle = random.uniform(*self.IDLE_DELAY)
        self.next_turn = random.uniform(*self.TURN_DELAY)
        self.next_quote = random.uniform(*self.QUOTE_DELAY)
        self.drag_offset = None
        self.swing_start = None
        self.paused = False
        self.timer = None
        self.last_tick = time.perf_counter()
        self.render()
        self.schedule_update()

    @staticmethod
    def resource(name):
        if getattr(sys, "frozen", False):
            external = Path(sys.executable).parent / name
            if external.is_file():
                return external
            return Path(sys._MEIPASS) / name
        return Path(__file__).resolve().parent.parent / name

    def load_frames(self, name):
        path = self.resource("assets/" + name + ".gif")
        if not path.is_file():
            return []

        frames = []
        # Reading once avoids reopening the GIF for each indexed Tk frame.
        data = path.read_bytes()
        while True:
            try:
                frames.append(tk.PhotoImage(
                    master=self.window, data=data, format=f"gif -index {len(frames)}"
                ))
            except tk.TclError:
                return frames

    def load_animations(self):
        walk_right = self.load_frames("walking_right") or self.load_frames("walk_right")
        if not walk_right:
            raise RuntimeError("No usable walking animation in assets/walking_right.gif or assets/walk_right.gif")

        walk_left = self.load_frames("walking_left") or walk_right
        idle_right = self.load_frames("idle_right") or walk_right[:1]
        idle_left = self.load_frames("idle_left") or walk_left[:1]
        fire_right = self.load_frames("fire_right")
        fire_left = self.load_frames("fire_left")
        fire = self.load_frames("fire") if not (fire_right and fire_left) else []
        sway_right = self.load_frames("sway_right")
        sway_left = self.load_frames("sway_left")
        sway = self.load_frames("sway") if not (sway_right and sway_left) else []
        descend = self.load_frames("descend")

        return {
            ("walk", 1): walk_right,
            ("walk", -1): walk_left,
            ("idle", 1): idle_right,
            ("idle", -1): idle_left,
            ("fire", 1): fire_right or fire or walk_right,
            ("fire", -1): fire_left or fire or walk_left,
            ("drag", 1): sway_right or sway or idle_right,
            ("drag", -1): sway_left or sway or idle_left,
            ("descend", 1): descend or idle_right,
            ("descend", -1): descend or idle_left,
        }, bool(fire_right or fire_left or fire)

    @property
    def ground_y(self):
        return max(self.screen_top, self.screen_bottom - self.h + self.SPRITE_BOTTOM_PADDING)

    @property
    def right_edge(self):
        return max(self.screen_left, self.screen_right - self.w)

    def show_menu(self, event):
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def schedule_update(self):
        self.timer = self.window.after(self.TICK_MS, self.update)

    def cancel_update(self):
        if self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer = None

    def close(self, event=None):
        self.cancel_update()
        self.window.destroy()

    def toggle_pause(self, event=None):
        self.paused = not self.paused
        if self.paused:
            self.cancel_update()
        else:
            self.last_tick = time.perf_counter()
            self.schedule_update()

    def start_drag(self, event):
        self.drag_offset = (event.x_root - self.x, event.y_root - self.y)
        self.swing_start = None
        self.vy = 0.0
        self.direction = 1 if event.x >= self.w // 2 else -1
        self.enter_state("drag")
        self.render()

    def on_drag(self, event):
        if self.drag_offset is None:
            return
        self.x = event.x_root - self.drag_offset[0]
        self.y = event.y_root - self.drag_offset[1]
        self.render()

    def end_drag(self, event):
        if self.drag_offset is None:
            return
        self.on_drag(event)
        self.drag_offset = None
        self.enter_state("walk")
        self.x = min(max(self.x, self.screen_left), self.right_edge)
        self.y = min(max(self.y, self.screen_top), self.ground_y)
        self.airborne = self.y < self.ground_y
        self.swing_start = self.elapsed
        self.render()

    def update_image(self):
        frame = self.current_frames[self.frame_index]
        if frame is not self.image:
            previous_height = getattr(self, "h", frame.height())
            self.image = frame
            self.w, self.h = frame.width(), frame.height()
            if hasattr(self, "y") and self.state != "drag":
                self.y += previous_height - self.h
            self.label.configure(image=frame)

    def enter_state(self, state, duration=0.0):
        if self.state in ("fire", "idle") and self.bubble.state() != "withdrawn":
            self.bubble.withdraw()
            if self.state == "idle":
                self.next_quote = self.elapsed + random.uniform(*self.QUOTE_DELAY)
        if self.state == "fire":
            self.next_fire = self.elapsed + random.uniform(*self.FIRE_DELAY)
        elif self.state == "idle":
            self.next_idle = self.elapsed + random.uniform(*self.IDLE_DELAY)
            self.next_fire = max(self.next_fire, self.elapsed + 0.2)
        self.state = state
        self.state_until = self.elapsed + duration
        self.frame_index = 0
        self.frame_elapsed = 0.0
        self.current_frames = self.frames[state, self.direction]
        self.update_image()

    def render(self):
        x, y = self.x, self.y
        if self.state == "fire":
            x -= self.direction * 8
        if self.swing_start is not None:
            progress = (self.elapsed - self.swing_start) / 0.3
            if progress >= 1.0:
                self.swing_start = None
            else:
                amplitude = 1 - abs(2 * progress - 1)
                x += self.direction * int(3 * amplitude)
                y -= int(5 * amplitude)

        geometry = self.w, self.h, int(x), int(y)
        if geometry != self.geometry:
            self.window.geometry(f"{self.w}x{self.h}+{geometry[2]}+{geometry[3]}")
            self.geometry = geometry

    def show_quote(self, quotes):
        self.quote = random.choice([quote for quote in quotes if quote != self.quote])
        self.bubble_text.configure(text=self.quote)
        width = self.bubble_text.winfo_reqwidth()
        height = self.bubble_text.winfo_reqheight()
        sprite_x = self.x - self.direction * 8 if self.state == "fire" else self.x
        centered = int(sprite_x + (self.w - width) / 2)
        right_edge = max(self.screen_left, self.screen_right - width)
        x = min(max(centered, self.screen_left), right_edge)
        y = max(self.screen_top, int(self.ground_y) + self.SPRITE_HEAD_OFFSET - height - 6)
        self.bubble.geometry(f"{width}x{height}+{x}+{y}")
        self.bubble.deiconify()

    def move(self, dt):
        if self.airborne:
            self.y += (self.vy + 0.5 * self.GRAVITY * dt) * dt
            self.vy += self.GRAVITY * dt
            if self.y < self.ground_y:
                return
            self.y = self.ground_y
            self.vy = 0.0
            self.airborne = False
            if not self.has_landed_once:
                self.has_landed_once = True
                self.enter_state("descend", 0.8)
                return

        if self.state != "walk":
            if self.elapsed >= self.state_until:
                self.enter_state("walk")
            return

        if self.elapsed >= self.next_quote:
            self.enter_state("idle", self.QUOTE_DURATION)
            self.show_quote(self.IDLE_QUOTES)
            return
        if self.elapsed >= self.next_idle:
            self.enter_state("idle", 1.5)
            return
        if self.can_fire and self.elapsed >= self.next_fire:
            self.enter_state("fire", self.FIRE_DURATION)
            if random.random() < self.FIRE_QUOTE_CHANCE:
                self.show_quote(self.FIRE_QUOTES)
            return

        self.x += self.SPEED * self.direction * dt
        if self.right_edge <= self.screen_left:
            self.x = self.screen_left
            return
        direction = self.direction
        if self.x >= self.right_edge:
            self.x = self.right_edge
            direction = -1
        elif self.x <= self.screen_left:
            self.x = self.screen_left
            direction = 1
        elif self.elapsed >= self.next_turn:
            direction = -direction
        if direction != self.direction:
            self.direction = direction
            self.enter_state("walk")
            self.next_turn = self.elapsed + random.uniform(*self.TURN_DELAY)

    def advance_animation(self, dt):
        count = len(self.current_frames)
        if count == 1:
            return
        steps, self.frame_elapsed = divmod(self.frame_elapsed + dt, self.FRAME_TIME[self.state])
        if steps:
            self.frame_index = (self.frame_index + int(steps)) % count
            self.update_image()

    def update(self):
        self.timer = None
        now = time.perf_counter()
        dt = min(now - self.last_tick, 0.1)
        self.last_tick = now
        self.elapsed += dt

        self.advance_animation(dt)
        if self.state != "drag":
            self.move(dt)
            self.x = min(max(self.x, self.screen_left), self.right_edge)
            if not self.airborne:
                self.y = self.ground_y
        self.render()
        self.schedule_update()

    def run(self):
        self.window.mainloop()
