# web version of the game, made with streamlit.
# run it locally from the project folder with:  streamlit run streamlit_app.py
import base64
import io
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from flags_game.config import (
    ACCENT_COLOR,
    ACCENT_HOVER_COLOR,
    BUTTON_TEXT_COLOR,
    CELL_BORDER_COLOR,
    CORRECT_COLOR,
    COUNTDOWN_STEP_MS,
    DISABLED_BG_COLOR,
    DISABLED_TEXT_COLOR,
    DISPLAY_TIME_MS,
    GRID_COUNTDOWN,
    INACTIVE_DOT_COLOR,
    MISSED_COLOR,
    NUM_LAPS,
    NUM_TO_FIND,
    NUM_TURNS,
    TEXT_COLOR,
    TURN_COUNTDOWN,
    WRONG_COLOR,
)
from flags_game.graphics import load_flag_image, make_app_icon, make_symbol
from flags_game.rules_slides import RULES
from flags_game.session import GameSession

# sizes in css pixels; images are drawn IMAGE_SCALE times bigger, so they stay sharp on high resolution screens
FLAG_SIZE = (600, 450)
GRID_FLAG_SIZE = (104, 78)
GRID_COLUMNS = 5
SELECTION_BORDER = 6
IMAGE_SCALE = 2
RESULT_COLORS = {"correct": CORRECT_COLOR, "wrong": WRONG_COLOR, "missed": MISSED_COLOR}

# plays a whole turn (countdown, flags, countdown) in the browser, with precise timing: see its index.html
sequence_player = components.declare_component(
    "sequence_player", path=str(Path(__file__).parent / "web_components" / "sequence_player")
)

st.set_page_config(page_title="Flags around the world", page_icon=make_app_icon(64), layout="centered")

# dark theme details that the streamlit theme can't do by itself
st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Barlow:wght@400;700;800&display=swap');
    html, body, [class*="st-"], button, h1, h2, h3, p {{ font-family: 'Bahnschrift', 'Barlow', sans-serif; }}
    #MainMenu, header, footer {{ visibility: hidden; }}
    .block-container {{ max-width: 860px; padding-top: 2.5rem; }}

    /* buttons: flat orange with dark text, gray when disabled */
    .stButton button {{
        border: none; border-radius: 0; font-weight: 700; font-size: 1.15rem; padding: 0.6rem 1rem;
        background: {ACCENT_COLOR}; color: {BUTTON_TEXT_COLOR};
    }}
    .stButton button p {{ font-size: 1.15rem; font-weight: 700; }}
    .stButton button:hover {{ background: {ACCENT_HOVER_COLOR}; color: {BUTTON_TEXT_COLOR}; }}
    .stButton button:focus, .stButton button:active {{ background: {ACCENT_COLOR}; color: {BUTTON_TEXT_COLOR}; }}
    .stButton button:disabled {{ background: {DISABLED_BG_COLOR}; color: {DISABLED_TEXT_COLOR}; }}

    /* icon buttons (back arrow, < >): no background, light, orange on hover */
    div[class*="st-key-icon-"] .stButton button {{
        background: transparent; color: {TEXT_COLOR}; font-size: 2.2rem; line-height: 1; padding: 0 0.4rem;
    }}
    div[class*="st-key-icon-"] .stButton button p {{ font-size: 2.6rem; font-weight: 400; }}
    div[class*="st-key-icon-"] .stButton button:hover,
    div[class*="st-key-icon-"] .stButton button:focus {{ background: transparent; color: {ACCENT_COLOR}; }}
    div[class*="st-key-icon-"] .stButton button:focus:not(:hover) {{ color: {TEXT_COLOR}; }}
    [data-testid="stElementToolbar"] {{ display: none; }}

    /* grid cells, in three layers: the flag (never changes), the frame above it (border color and
       result symbol) and an invisible button that covers everything, so clicking the flag selects it */
    div[class*="st-key-cell-"] {{ position: relative; gap: 0; margin-bottom: 10px; }}
    /* streamlit gives text a negative bottom margin: without it the cell is exactly as tall as the flag */
    div[class*="st-key-cell-"] [data-testid="stMarkdownContainer"] {{ margin-bottom: 0; }}
    div[class*="st-key-cell-"] div[data-testid="stElementContainer"]:has(.frame) {{
        position: absolute; inset: 0; z-index: 1; width: 100% !important; height: 100% !important; pointer-events: none;
    }}
    div[class*="st-key-cell-"] div[data-testid="stElementContainer"]:has(.stButton) {{
        position: absolute; inset: 0; z-index: 2; width: 100% !important; height: 100% !important;
    }}
    div[class*="st-key-cell-"] .stButton, div[class*="st-key-cell-"] .stButton button {{ width: 100%; height: 100%; }}
    div[class*="st-key-cell-"] .stButton button {{ opacity: 0; cursor: pointer; }}
    div[class*="st-key-cell-"] .stButton button:disabled {{ cursor: default; }}
    .grid-flag {{ display: block; width: 100%; box-sizing: border-box; border: {SELECTION_BORDER}px solid {CELL_BORDER_COLOR}; }}
    .frame {{ position: absolute; inset: 0; box-sizing: border-box; border: {SELECTION_BORDER}px solid transparent; }}
    .frame img {{ position: absolute; top: 50%; left: 50%; height: 72%; transform: translate(-50%, -50%); }}

    .center {{ text-align: center; }}
    .game-title {{ text-align: center; font-size: 3.4rem; font-weight: 800; color: {TEXT_COLOR}; margin: 3rem 0 0; }}
    .accent-line {{ width: 160px; height: 4px; background: {ACCENT_COLOR}; margin: 12px auto 40px; }}
    .sequence-space {{ height: 2rem; }}
    .score-box {{
        display: inline-block; background: {ACCENT_COLOR}; color: {BUTTON_TEXT_COLOR};
        font-size: 2rem; font-weight: 800; padding: 0 24px;
    }}
    .score-row {{ text-align: center; height: 3.2rem; margin-bottom: 0.4rem; }}
    .rule-step {{ text-align: center; color: {ACCENT_COLOR}; font-weight: 700; letter-spacing: 0.08em; font-size: 0.9rem; }}
    .rule-title {{ text-align: center; font-size: 2.6rem; font-weight: 800; color: {TEXT_COLOR}; margin: 0 0 0.6rem; }}
    .rule-text {{ text-align: center; font-size: 1.15rem; color: {TEXT_COLOR}; margin: 0.8rem 0 1.8rem; }}
    .dots {{ display: flex; justify-content: center; gap: 8px; }}
    .dot {{ width: 28px; height: 5px; background: {INACTIVE_DOT_COLOR}; }}
    .dot.active {{ background: {ACCENT_COLOR}; }}
    .recap-table {{ margin: 0 auto; font-size: 1.5rem; color: {TEXT_COLOR}; }}
    .recap-table, .recap-table tr, .recap-table td {{ border: none !important; background: transparent !important; }}
    .recap-table td {{ padding: 4px 0; }}
    .recap-table td:last-child {{ text-align: right; font-weight: 700; padding-left: 60px; }}
    .recap-total {{ text-align: center; font-size: 2rem; font-weight: 800; margin: 1.6rem 0 2.2rem; }}
    /* grid and rules: the columns stay side by side also on narrow screens (streamlit would stack them) */
    div[class*="st-key-no-wrap"] div[data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; }}
    div[class*="st-key-no-wrap"] div[data-testid="stColumn"] {{ min-width: 0 !important; }}

    /* phones: smaller titles, flags, borders and spaces, so the whole grid fits in the screen */
    @media (max-width: 640px) {{
        .block-container {{ padding: 1.2rem 0.6rem 1rem; }}
        .game-title {{ font-size: 2.3rem; margin-top: 2rem; }}
        .rule-title {{ font-size: 2rem; }}
        div.st-key-no-wrap-grid div[data-testid="stHorizontalBlock"] {{ gap: 0.3rem; }}
        div.st-key-no-wrap-grid div[data-testid="stVerticalBlock"] {{ gap: 0.3rem; }}
        .grid-flag, .frame {{ border-width: 3px; }}
        div[class*="st-key-cell-"] {{ margin-bottom: 0; }}
        .score-box {{ font-size: 1.5rem; }}
        .score-row {{ height: 2.6rem; }}
        div[class*="st-key-icon-"] .stButton button p {{ font-size: 2rem; }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------- images ----------

# an image as text (data url), so it can be put inside html and appears without a separate download
def data_url(img, format="PNG"):
    buffer = io.BytesIO()
    if format == "WEBP":
        img.save(buffer, format="WEBP", quality=90, method=4)
    else:
        img.save(buffer, format="PNG", optimize=True)
    return f"data:image/{format.lower()};base64,{base64.b64encode(buffer.getvalue()).decode()}"


def scaled(size):
    return (size[0] * IMAGE_SCALE, size[1] * IMAGE_SCALE)


# big flags of the sequence (webp: much lighter than png, so they reach the browser faster)
@st.cache_data(show_spinner=False, max_entries=500)
def big_flag_url(code):
    return data_url(load_flag_image(code, scaled(FLAG_SIZE)), "WEBP")


# flag of the grid, with the gray border of a cell not selected
@st.cache_data(show_spinner=False, max_entries=500)
def grid_flag_html(code):
    return f'<img class="grid-flag" src="{data_url(load_flag_image(code, scaled(GRID_FLAG_SIZE)))}">'


@st.cache_data(show_spinner=False)
def symbol_url(kind):
    return data_url(make_symbol(kind, 160))


# layer above a grid flag: colored border (or none) and result symbol (or none)
def frame_html(border_color=None, symbol=None):
    style = f' style="border-color: {border_color}"' if border_color else ""
    symbol_img = f'<img src="{symbol_url(symbol)}">' if symbol else ""
    return f'<div class="frame"{style}>{symbol_img}</div>'


@st.cache_data(show_spinner=False)
def rule_image(index):
    return RULES[index][2](IMAGE_SCALE)


# ---------- state ----------

def go_to(screen):
    st.session_state.screen = screen


if "screen" not in st.session_state:
    st.session_state.screen = "menu"
    st.session_state.game = GameSession()
    st.session_state.rule_index = 0

game = st.session_state.game


# ---------- screens ----------

def show_menu():
    st.markdown('<div class="game-title">Flags around the world</div><div class="accent-line"></div>', unsafe_allow_html=True)
    _, center, _ = st.columns([1, 1, 1])
    with center:
        if st.button("Play", width="stretch"):
            st.session_state.game_id = st.session_state.get("game_id", 0) + 1
            st.session_state.game = GameSession()
            st.session_state.game.start_next_turn()
            go_to("play")
            st.rerun()
        if st.button("How to play", width="stretch"):
            st.session_state.rule_index = 0
            go_to("rules")
            st.rerun()


def show_rules():
    index = st.session_state.rule_index
    title, text, _ = RULES[index]

    with st.container(key="icon-back"):
        if st.button("←", key="rules-back"):
            go_to("menu")
            st.rerun()

    st.markdown(
        f'<div class="rule-step">RULE {index + 1} / {len(RULES)}</div><div class="rule-title">{title}</div>',
        unsafe_allow_html=True,
    )
    with st.container(key="no-wrap-rules"):
        left, middle, right = st.columns([1, 12, 1], vertical_alignment="center")
        with left:
            if index > 0:
                with st.container(key="icon-previous"):
                    if st.button("‹", key="rules-previous"):
                        st.session_state.rule_index -= 1
                        st.rerun()
        with middle:
            st.image(rule_image(index), width="stretch")
        with right:
            if index < len(RULES) - 1:
                with st.container(key="icon-next"):
                    if st.button("›", key="rules-next"):
                        st.session_state.rule_index += 1
                        st.rerun()

    dots = "".join(f'<div class="dot{" active" if i == index else ""}"></div>' for i in range(len(RULES)))
    st.markdown(f'<div class="rule-text">{text}</div><div class="dots">{dots}</div>', unsafe_allow_html=True)


# the whole turn (countdown, flags NUM_LAPS times, countdown) is played in the browser by the component;
# when it has finished it returns True and the grid is shown
def show_play():
    st.markdown('<div class="sequence-space"></div>', unsafe_allow_html=True)
    done = sequence_player(
        images=[big_flag_url(code) for code in game.turn_flags],
        title=f"Turn {game.turn} of {NUM_TURNS}",
        turn_countdown=TURN_COUNTDOWN,
        grid_countdown=GRID_COUNTDOWN,
        laps=NUM_LAPS,
        display_ms=DISPLAY_TIME_MS,
        step_ms=COUNTDOWN_STEP_MS,
        accent_color=ACCENT_COLOR,
        text_color=TEXT_COLOR,
        key=f"sequence-{st.session_state.get('game_id', 0)}-{game.turn}",
        default=False,
    )
    if done:
        go_to("grid")
        st.rerun()
    # while the browser plays the flags, prepare the grid images
    for code in game.grid_flags:
        grid_flag_html(code)


def show_grid():
    # the score box stays empty (but keeps its space) until the answer is checked, so the grid doesn't move
    score = f'<span class="score-box">{game.turn_score} / {NUM_TO_FIND}</span>' if game.checked else ""
    st.markdown(f'<div class="score-row">{score}</div>', unsafe_allow_html=True)

    grid = st.container(key="no-wrap-grid")
    for row_start in range(0, len(game.grid_flags), GRID_COLUMNS):
        columns = grid.columns(GRID_COLUMNS)
        for column, code in zip(columns, game.grid_flags[row_start : row_start + GRID_COLUMNS]):
            with column:
                # the cell is the same before and after checking: only the frame above the flag changes,
                # so the flags are not drawn again
                if game.checked:
                    result = game.result_of(code)
                    frame = frame_html(RESULT_COLORS.get(result), result)
                else:
                    frame = frame_html(ACCENT_COLOR if code in game.selected_flags else None)
                with st.container(key=f"cell-{code}"):
                    st.markdown(grid_flag_html(code), unsafe_allow_html=True)
                    st.markdown(frame, unsafe_allow_html=True)
                    if st.button("Select", key=f"select-{code}", disabled=game.checked):
                        game.toggle(code)
                        st.rerun()

    _, center, _ = st.columns([1, 1, 1])
    with center:
        if not game.checked:
            if st.button("Submit", disabled=not game.can_submit, width="stretch"):
                game.submit()
                st.rerun()
        elif st.button("Results" if game.is_last_turn else "Next turn", width="stretch"):
            if game.is_last_turn:
                go_to("recap")
            else:
                game.start_next_turn()
                go_to("play")
            st.rerun()


def show_recap():
    rows = "".join(f"<tr><td>Turn {i + 1}</td><td>{score} / {NUM_TO_FIND}</td></tr>" for i, score in enumerate(game.turn_scores))
    st.markdown(
        '<div class="game-title" style="font-size: 2.8rem">Results</div>'
        '<div class="accent-line" style="margin-bottom: 30px"></div>'
        f'<table class="recap-table">{rows}</table>'
        f'<div class="recap-total">Total&nbsp;&nbsp;<span class="score-box">{game.total_score} / {game.max_score}</span></div>',
        unsafe_allow_html=True,
    )
    _, center, _ = st.columns([1, 1, 1])
    with center:
        if st.button("Home", width="stretch"):
            go_to("menu")
            st.rerun()


# the whole page is inside one placeholder: each screen replaces everything of the previous one
SCREENS = {"menu": show_menu, "rules": show_rules, "play": show_play, "grid": show_grid, "recap": show_recap}
page = st.empty()
with page.container():
    SCREENS[st.session_state.screen]()
