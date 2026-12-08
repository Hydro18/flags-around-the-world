# desktop version of the game, made with tkinter.
# start it from the project folder with:  python play_desktop.py
import tkinter as tk
import tkinter.font as tkfont

from PIL import ImageTk

from desktop.windows import center_window, enable_dpi_awareness, set_app_id
from flags_game.config import (
    ACCENT_COLOR,
    ACCENT_HOVER_COLOR,
    BG_COLOR,
    BUTTON_TEXT_COLOR,
    CELL_BORDER_COLOR,
    CORRECT_COLOR,
    COUNTDOWN_STEP_MS,
    DISABLED_BG_COLOR,
    DIFFICULTIES,
    DISABLED_TEXT_COLOR,
    DISPLAY_TIME_MS,
    GRID_COUNTDOWN,
    INACTIVE_DOT_COLOR,
    MISSED_COLOR,
    NUM_TURNS,
    TEXT_COLOR,
    TURN_COUNTDOWN,
    WRONG_COLOR,
)
from flags_game.graphics import add_symbol, load_flag_image, make_app_icon, make_nav_icon
from flags_game.rules_slides import RULES
from flags_game.session import GameSession

# sizes, designed for 100% screen scaling
WINDOW_SIZE = (1280, 720)
FLAG_SIZE = (600, 450)  # all flag images are 4:3, so sizes must be 4:3 too
# grid flags: smaller when the grid has more rows, so it always fits in the window
GRID_FLAG_SIZES = {5: (104, 78), 6: (84, 63)}
SELECTION_BORDER = 7
SYMBOL_SIZE = 56  # result symbols drawn over the grid flags

# first font found on the system is used (Bahnschrift and Segoe UI come with Windows)
PREFERRED_FONTS = ["Bahnschrift", "Segoe UI", "Helvetica", "Arial"]

RESULT_COLORS = {"correct": CORRECT_COLOR, "wrong": WRONG_COLOR, "missed": MISSED_COLOR}


# images and widgets of the current turn (the game state itself is in GameSession)
class TurnView:
    def __init__(self):
        self.photos = {}  # country code -> big flag image ready for tkinter
        self.grid_images = {}  # country code -> resized grid flag, used to draw the result symbols on it
        self.cells = {}  # country code -> frame around its flag in the grid (its color is the border)


game = GameSession()
view = TurnView()


# ---------- helpers ----------

# convert a size designed for 100% scaling to the current screen scaling
def px(value):
    return round(value * ui_scale)


def px_size(size):
    return (px(size[0]), px(size[1]))


# return the first preferred font installed on the system
def pick_font():
    available_fonts = set(tkfont.families())
    for font in PREFERRED_FONTS:
        if font in available_fonts:
            return font
    return "TkDefaultFont"


# create a flat orange button that gets lighter when the mouse is over it (only if enabled)
def make_button(parent, text, command):
    button = tk.Button(
        parent,
        text=text,
        command=command,
        font=(font_family, 18, "bold"),
        bg=ACCENT_COLOR,
        fg=BUTTON_TEXT_COLOR,
        activebackground=ACCENT_HOVER_COLOR,
        activeforeground=BUTTON_TEXT_COLOR,
        disabledforeground=DISABLED_TEXT_COLOR,
        relief="flat",
        bd=0,
        width=14,
        pady=px(10),
        cursor="hand2",
    )
    button.bind("<Enter>", lambda event: button.config(bg=ACCENT_HOVER_COLOR) if button["state"] == "normal" else None)
    button.bind("<Leave>", lambda event: button.config(bg=ACCENT_COLOR) if button["state"] == "normal" else None)
    return button


# create a clickable icon (light, orange when the mouse is over it)
def make_icon_button(parent, kind, size, command):
    normal = ImageTk.PhotoImage(make_nav_icon(kind, TEXT_COLOR, px(size)))
    hover = ImageTk.PhotoImage(make_nav_icon(kind, ACCENT_COLOR, px(size)))
    button = tk.Label(parent, image=normal, bg=BG_COLOR, cursor="hand2")
    button.images = (normal, hover)  # keep references, otherwise the images disappear
    button.bind("<Button-1>", lambda event: command())
    button.bind("<Enter>", lambda event: button.config(image=hover))
    button.bind("<Leave>", lambda event: button.config(image=normal))
    return button


# make a button orange and clickable, or gray and disabled
def set_button_enabled(button, enabled):
    if enabled:
        button.config(state="normal", bg=ACCENT_COLOR, cursor="hand2")
    else:
        button.config(state="disabled", bg=DISABLED_BG_COLOR, cursor="arrow")


# ---------- menu and recap ----------

# hide everything else and show the menu
def show_menu():
    flag_label.place_forget()
    grid_frame.place_forget()
    countdown_frame.place_forget()
    recap_frame.place_forget()
    hide_difficulty()
    hide_rules()
    menu_frame.place(relx=0.5, rely=0.5, anchor="center")


# Easy, Medium or Hard: how many times the flags of each turn are shown
def show_difficulty():
    menu_frame.place_forget()
    difficulty_frame.place(relx=0.5, rely=0.5, anchor="center")
    difficulty_back_button.place(x=px(24), y=px(20))


def hide_difficulty():
    difficulty_frame.place_forget()
    difficulty_back_button.place_forget()


# final page: score of each turn and total
def show_recap():
    grid_frame.place_forget()
    for widget in recap_rows_frame.winfo_children():
        widget.destroy()

    for i, score in enumerate(game.turn_scores):
        tk.Label(recap_rows_frame, text=f"Turn {i + 1}", font=(font_family, 22), fg=TEXT_COLOR, bg=BG_COLOR).grid(
            row=i, column=0, sticky="w", padx=(0, px(60)), pady=px(4)
        )
        tk.Label(
            recap_rows_frame,
            text=f"{score} / {game.settings.num_to_find}",
            font=(font_family, 22, "bold"),
            fg=TEXT_COLOR,
            bg=BG_COLOR,
        ).grid(row=i, column=1, sticky="e", pady=px(4))

    recap_total_label.config(text=f"{game.total_score} / {game.max_score}")
    recap_difficulty_label.config(text=game.difficulty.upper())
    recap_frame.place(relx=0.5, rely=0.5, anchor="center")


# ---------- turn: countdown, flags, grid ----------

# show a countdown (e.g. 3 2 1) at the center of the window, with an optional title above it,
# then call on_done
def show_countdown(seconds, title, on_done):
    if title:
        countdown_title_label.config(text=title)
        countdown_title_label.pack(before=countdown_label, pady=(0, px(10)))
    else:
        countdown_title_label.pack_forget()
    countdown_frame.place(relx=0.5, rely=0.5, anchor="center")
    countdown_step(seconds, on_done)


def countdown_step(seconds, on_done):
    if seconds > 0:
        countdown_label.config(text=str(seconds))
        root.after(COUNTDOWN_STEP_MS, countdown_step, seconds - 1, on_done)
    else:
        countdown_frame.place_forget()
        on_done()


# start the next turn: choose its flags and grid, show "Turn X of 3" with a countdown, then the flags
def start_turn():
    global view
    game.start_next_turn()
    view = TurnView()

    grid_frame.place_forget()
    show_countdown(TURN_COUNTDOWN, f"Turn {game.turn} of {NUM_TURNS}", lambda: show_flag(0, 1))
    root.after(1, preload_turn_images, view, 0)


# load the images of the turn one at a time, while the countdown and the flags are on screen,
# so the flags and the grid appear without delays (loading all of them at once would freeze the window)
def preload_turn_images(turn_view, index):
    if turn_view is not view:
        return  # a new turn started in the meantime
    num_turn_flags = len(game.turn_flags)
    if index < num_turn_flags:
        get_flag_photo(game.turn_flags[index])
    elif index < num_turn_flags + len(game.grid_flags):
        get_grid_image(game.grid_flags[index - num_turn_flags])
    else:
        return
    root.after(1, preload_turn_images, turn_view, index + 1)


# big flag of the sequence (loaded only the first time)
def get_flag_photo(code):
    if code not in view.photos:
        view.photos[code] = ImageTk.PhotoImage(load_flag_image(code, px_size(FLAG_SIZE)))
    return view.photos[code]


# small flag of the grid (loaded only the first time)
def get_grid_image(code):
    if code not in view.grid_images:
        size = GRID_FLAG_SIZES.get(game.settings.grid_rows, GRID_FLAG_SIZES[6])
        view.grid_images[code] = load_flag_image(code, px_size(size))
    return view.grid_images[code]


# show the flag at the given index at the center of the window, then schedule the next one;
# at the end of a lap start the next one (same order), after the last lap show the grid
def show_flag(index, lap):
    if index < len(game.turn_flags):
        flag_label.config(image=get_flag_photo(game.turn_flags[index]))
        flag_label.place(relx=0.5, rely=0.5, anchor="center")
        root.after(DISPLAY_TIME_MS, show_flag, index + 1, lap)
    elif lap < game.settings.laps:
        show_flag(0, lap + 1)
    else:
        flag_label.place_forget()
        flag_label.config(image="")
        show_countdown(GRID_COUNTDOWN, None, show_grid)


# build the grid of flags to choose from and show it
def show_grid():
    for widget in flags_frame.winfo_children():
        widget.destroy()
    view.cells = {}

    for i, code in enumerate(game.grid_flags):
        # the frame's padding is the border: its color changes when the flag is selected
        cell = tk.Frame(flags_frame, bg=CELL_BORDER_COLOR, padx=px(SELECTION_BORDER), pady=px(SELECTION_BORDER))
        photo = ImageTk.PhotoImage(get_grid_image(code))
        flag = tk.Label(cell, image=photo, bg=BG_COLOR, bd=0, cursor="hand2")
        flag.image = photo  # keep a reference, otherwise the image disappears
        flag.pack()
        flag.bind("<Button-1>", lambda event, code=code: on_flag_click(code))
        columns = game.settings.grid_columns
        cell.grid(row=i // columns, column=i % columns, padx=px(4), pady=px(4))
        view.cells[code] = cell

    # the score box stays empty (but keeps its space) until the answer is checked, so the grid doesn't move
    score_label.config(text="", bg=BG_COLOR)
    submit_button.config(text="Submit")
    set_button_enabled(submit_button, game.can_submit)
    grid_frame.place(relx=0.5, rely=0.5, anchor="center")


# ---------- rules ----------

# state of the rules slides
class RulesView:
    def __init__(self):
        self.index = 0
        self.photos = {}  # slide index -> illustration, drawn once and then reused


rules = RulesView()


def get_rule_photo(index):
    if index not in rules.photos:
        rules.photos[index] = ImageTk.PhotoImage(RULES[index][2](ui_scale))
    return rules.photos[index]


# show the rule slide with the given index
def show_rule(index):
    rules.index = index
    title, text, _ = RULES[index]

    rules_step_label.config(text=f"RULE {index + 1} / {len(RULES)}")
    rules_title_label.config(text=title)
    rules_visual_label.config(image=get_rule_photo(index))
    rules_text_label.config(text=text)
    for i, dot in enumerate(rules_dots):
        dot.config(bg=ACCENT_COLOR if i == index else INACTIVE_DOT_COLOR)

    rules_frame.place(relx=0.5, rely=0.5, anchor="center")
    rules_exit_button.place(x=px(24), y=px(20))
    # < only if there is a previous slide, > only if there is a next one
    if index > 0:
        rules_previous_button.place(relx=0.04, rely=0.5, anchor="w")
    else:
        rules_previous_button.place_forget()
    if index < len(RULES) - 1:
        rules_next_button.place(relx=0.96, rely=0.5, anchor="e")
    else:
        rules_next_button.place_forget()


# draw the rules illustrations one at a time while the menu is on screen,
# so the slides appear immediately when they are opened
def preload_rules(index=0):
    if index < len(RULES):
        get_rule_photo(index)
        root.after(1, preload_rules, index + 1)


def hide_rules():
    for widget in (rules_frame, rules_exit_button, rules_previous_button, rules_next_button):
        widget.place_forget()


def on_rules_previous():
    if rules.index > 0:
        show_rule(rules.index - 1)


def on_rules_next():
    if rules.index < len(RULES) - 1:
        show_rule(rules.index + 1)


# arrow keys and Esc work only while the rules are on screen
def on_rules_key(action):
    if rules_frame.winfo_ismapped():
        action()


# ---------- events ----------

# start a new game from the first turn, with the chosen difficulty
def on_start(difficulty):
    global game
    game = GameSession(difficulty)
    hide_difficulty()
    start_turn()


def on_how_to_play():
    menu_frame.place_forget()
    show_rule(0)


# select or deselect a flag of the grid
def on_flag_click(code):
    if game.toggle(code):
        view.cells[code].config(bg=ACCENT_COLOR if code in game.selected_flags else CELL_BORDER_COLOR)
        set_button_enabled(submit_button, game.can_submit)


# first press: check the answer and show the result;
# second press: next turn, or the results page after the last turn
def on_submit():
    if game.checked:
        if game.is_last_turn:
            show_recap()
        else:
            start_turn()
        return

    game.submit()

    # border color and symbol: green tick = found, red x = wrong pick, yellow "!" = shown but not selected
    for code, cell in view.cells.items():
        kind = game.result_of(code)
        cell.config(bg=RESULT_COLORS.get(kind, CELL_BORDER_COLOR))
        flag = cell.winfo_children()[0]
        flag.config(cursor="arrow")
        if kind is not None:
            photo = ImageTk.PhotoImage(add_symbol(get_grid_image(code), kind, px(SYMBOL_SIZE)))
            flag.config(image=photo)
            flag.image = photo

    # the score of the turn appears in the orange box
    score_label.config(text=f"{game.turn_score} / {game.settings.num_to_find}", bg=ACCENT_COLOR)
    submit_button.config(text="Results" if game.is_last_turn else "Next turn")


# ---------- window ----------

enable_dpi_awareness()
set_app_id()
root = tk.Tk()
root.withdraw()  # keep the window hidden until it's in the right position
root.title("Flags around the world")
root.configure(bg=BG_COLOR)

# screen scaling factor (1.0 at 100%, 1.5 at 150%...): sizes in pixels are multiplied by it,
# font sizes are in points and tkinter already scales them
ui_scale = root.winfo_fpixels("1i") / 96

# window and taskbar icon (several sizes, Windows picks the best one)
app_icons = [ImageTk.PhotoImage(make_app_icon(size)) for size in (16, 32, 48, 64, 256)]
root.iconphoto(True, *app_icons)

center_window(root, px(WINDOW_SIZE[0]), px(WINDOW_SIZE[1]), BG_COLOR)

font_family = pick_font()

# menu: title, orange line and buttons, all centered in the window
menu_frame = tk.Frame(root, bg=BG_COLOR)
tk.Label(menu_frame, text="Flags around the world", font=(font_family, 44, "bold"), fg=TEXT_COLOR, bg=BG_COLOR).pack()
tk.Frame(menu_frame, bg=ACCENT_COLOR, height=px(4), width=px(160)).pack(pady=(px(10), px(40)))
make_button(menu_frame, "Play", show_difficulty).pack(pady=px(8))
make_button(menu_frame, "How to play", on_how_to_play).pack(pady=px(8))

# difficulty: title, orange line and a button for each difficulty
difficulty_frame = tk.Frame(root, bg=BG_COLOR)
tk.Label(difficulty_frame, text="Difficulty", font=(font_family, 34, "bold"), fg=TEXT_COLOR, bg=BG_COLOR).pack()
tk.Frame(difficulty_frame, bg=ACCENT_COLOR, height=px(4), width=px(160)).pack(pady=(px(10), px(30)))
for difficulty_name in DIFFICULTIES:
    make_button(difficulty_frame, difficulty_name, lambda name=difficulty_name: on_start(name)).pack(pady=px(8))
difficulty_back_button = make_icon_button(root, "back", 36, show_menu)

# countdown: "Turn X of 3" with 3 2 1 under it before the flags, only the numbers before the grid
countdown_frame = tk.Frame(root, bg=BG_COLOR)
countdown_title_label = tk.Label(countdown_frame, font=(font_family, 36, "bold"), fg=ACCENT_COLOR, bg=BG_COLOR)
countdown_label = tk.Label(countdown_frame, font=(font_family, 72, "bold"), fg=TEXT_COLOR, bg=BG_COLOR)
countdown_label.pack()

# shown only while the flags to memorize are on screen
flag_label = tk.Label(root, bg=BG_COLOR, bd=0)

# rules: step, title, illustration, short text and dots
rules_frame = tk.Frame(root, bg=BG_COLOR)
rules_step_label = tk.Label(rules_frame, font=(font_family, 12, "bold"), fg=ACCENT_COLOR, bg=BG_COLOR)
rules_step_label.pack()
rules_title_label = tk.Label(rules_frame, font=(font_family, 34, "bold"), fg=TEXT_COLOR, bg=BG_COLOR)
rules_title_label.pack(pady=(0, px(10)))
rules_visual_label = tk.Label(rules_frame, bg=BG_COLOR, bd=0)
rules_visual_label.pack()
rules_text_label = tk.Label(
    rules_frame, font=(font_family, 15), fg=TEXT_COLOR, bg=BG_COLOR, wraplength=px(680), justify="center"
)
rules_text_label.pack(pady=(px(10), px(34)))
rules_dots_frame = tk.Frame(rules_frame, bg=BG_COLOR)
rules_dots_frame.pack()
rules_dots = []
for _ in RULES:
    dot = tk.Frame(rules_dots_frame, bg=INACTIVE_DOT_COLOR, width=px(28), height=px(5))
    dot.pack(side="left", padx=px(4))
    rules_dots.append(dot)

# back arrow (top left) to the menu, < > on the sides to change slide
rules_exit_button = make_icon_button(root, "back", 36, show_menu)
rules_previous_button = make_icon_button(root, "previous", 56, on_rules_previous)
rules_next_button = make_icon_button(root, "next", 56, on_rules_next)

root.bind("<Left>", lambda event: on_rules_key(on_rules_previous))
root.bind("<Right>", lambda event: on_rules_key(on_rules_next))
root.bind("<Escape>", lambda event: on_rules_key(show_menu))

# grid: score box (empty while choosing), flags and submit button, at the same distance from the grid
grid_frame = tk.Frame(root, bg=BG_COLOR)
score_label = tk.Label(
    grid_frame, font=(font_family, 26, "bold"), fg=BUTTON_TEXT_COLOR, bg=BG_COLOR, padx=px(24), pady=px(2)
)
score_label.pack(pady=(0, px(10)))
flags_frame = tk.Frame(grid_frame, bg=BG_COLOR)
flags_frame.pack()
submit_button = make_button(grid_frame, "Submit", on_submit)
submit_button.pack(pady=(px(10), 0))

# results: title, score of each turn, total in an orange box, Home button
recap_frame = tk.Frame(root, bg=BG_COLOR)
tk.Label(recap_frame, text="Results", font=(font_family, 40, "bold"), fg=TEXT_COLOR, bg=BG_COLOR).pack()
tk.Frame(recap_frame, bg=ACCENT_COLOR, height=px(4), width=px(160)).pack(pady=(px(10), px(14)))
recap_difficulty_label = tk.Label(recap_frame, font=(font_family, 13, "bold"), fg=TEXT_COLOR, bg=BG_COLOR)
recap_difficulty_label.pack(pady=(0, px(20)))
recap_rows_frame = tk.Frame(recap_frame, bg=BG_COLOR)
recap_rows_frame.pack()
recap_total_frame = tk.Frame(recap_frame, bg=BG_COLOR)
recap_total_frame.pack(pady=(px(24), px(36)))
tk.Label(recap_total_frame, text="Total", font=(font_family, 26, "bold"), fg=TEXT_COLOR, bg=BG_COLOR).pack(
    side="left", padx=(0, px(20))
)
recap_total_label = tk.Label(
    recap_total_frame, font=(font_family, 26, "bold"), fg=BUTTON_TEXT_COLOR, bg=ACCENT_COLOR, padx=px(24), pady=px(2)
)
recap_total_label.pack(side="left")
make_button(recap_frame, "Home", show_menu).pack()

show_menu()
root.after(200, preload_rules)

root.mainloop()
