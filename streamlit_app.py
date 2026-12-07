# web version of the game, made with streamlit.
# run it locally from the project folder with:  streamlit run streamlit_app.py
import base64
import io
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from flags_game.config import (
    DEFAULT_DIFFICULTY,
    ACCENT_COLOR,
    ACCENT_HOVER_COLOR,
    BUTTON_TEXT_COLOR,
    CELL_BORDER_COLOR,
    CORRECT_COLOR,
    COUNTDOWN_STEP_MS,
    DISABLED_BG_COLOR,
    DISABLED_TEXT_COLOR,
    DIFFICULTY_LAPS,
    DISPLAY_TIME_MS,
    GRID_COUNTDOWN,
    INACTIVE_DOT_COLOR,
    MISSED_COLOR,
    NUM_TO_FIND,
    NUM_TURNS,
    PANEL_COLOR,
    TEXT_COLOR,
    TURN_COUNTDOWN,
    WRONG_COLOR,
)
from flags_game.graphics import load_flag_image, make_app_icon, make_symbol
from flags_game.multiplayer import MAX_NAME_LENGTH, ROOM_CODE_LENGTH, RoomError, RoomStore
from flags_game.rules_slides import RULES
from flags_game.session import GameSession

# sizes in css pixels; images are drawn IMAGE_SCALE times bigger, so they stay sharp on high resolution screens
FLAG_SIZE = (600, 450)
GRID_FLAG_SIZE = (104, 78)
GRID_COLUMNS = 5
SELECTION_BORDER = 6  # gray border of every grid flag
HIGHLIGHT_BORDER = 10  # border of selected flags and of the results
HIGHLIGHT_SCALE = 1.08  # selected flags and results are drawn a bit bigger
GRID_VERTICAL_SPACE = 250  # space for score box, Submit and margins: the grid gets the rest of the window height
IMAGE_SCALE = 2
RESULT_COLORS = {"correct": CORRECT_COLOR, "wrong": WRONG_COLOR, "missed": MISSED_COLOR}


# "#rrggbb" -> "rgba(r, g, b, alpha)", for the colored glass over the flags
def rgba(color, alpha):
    red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return f"rgba({red}, {green}, {blue}, {alpha})"


# css of the highlighted frames: thick border, colored glass over the flag and a glow around it
# (lighter glass for the selection, so the colors of the flag are still easy to see)
def highlight_css(name, color, glass):
    return (
        f".frame.{name} {{ border: {HIGHLIGHT_BORDER}px solid {color}; background: {rgba(color, glass)}; "
        f"box-shadow: 0 0 18px 2px {rgba(color, 0.75)}; }}"
    )


HIGHLIGHT_CSS = "\n".join(
    [highlight_css("selected", ACCENT_COLOR, 0.18)]
    + [highlight_css(name, color, 0.28) for name, color in RESULT_COLORS.items()]
)

# plays a whole turn (countdown, flags, countdown) in the browser, with precise timing: see its index.html
sequence_player = components.declare_component(
    "sequence_player", path=str(Path(__file__).parent / "web_components" / "sequence_player")
)
# multiplayer form (nickname, Create, Join, room code, Continue): see its index.html
room_form = components.declare_component("room_form", path=str(Path(__file__).parent / "web_components" / "room_form"))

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
    .frame img {{
        position: absolute; top: 50%; left: 50%; height: 88%; transform: translate(-50%, -50%);
        filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.6));
    }}
    {HIGHLIGHT_CSS}
    /* selected flags and results are a bit bigger, above the others; after checking, the flags
       without a result are darkened, so the results stand out */
    div[class*="st-key-cell-"] {{ transition: transform 0.12s ease-out, filter 0.25s; }}
    div[class*="st-key-cell-"]:has(.frame.selected, .frame.correct, .frame.wrong, .frame.missed) {{
        transform: scale({HIGHLIGHT_SCALE}); z-index: 3;
    }}
    div[class*="st-key-cell-"]:has(.frame.dim) {{ filter: brightness(0.4) saturate(0.6); }}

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
    /* multiplayer: room code, players, standings */
    .page-title {{ text-align: center; font-size: 2.6rem; font-weight: 800; color: {TEXT_COLOR}; margin: 0.5rem 0 0; }}
    .room-label {{ text-align: center; color: {ACCENT_COLOR}; font-weight: 700; letter-spacing: 0.1em; font-size: 0.9rem; }}
    .room-code {{ text-align: center; margin: 0.3rem 0 1.4rem; }}
    .room-code span {{
        display: inline-block; background: {ACCENT_COLOR}; color: {BUTTON_TEXT_COLOR};
        font-size: 3rem; font-weight: 800; letter-spacing: 0.3em; padding: 0 0.2em 0 0.5em;
    }}
    .player-count {{ text-align: center; font-size: 1.4rem; font-weight: 700; color: {TEXT_COLOR}; }}
    .player-list {{ text-align: center; color: {TEXT_COLOR}; font-size: 1.1rem; line-height: 1.8; margin: 0.4rem 0 1.4rem; }}
    .player-list .tag, .standings .tag {{ color: {ACCENT_COLOR}; font-size: 0.85em; }}
    .waiting {{ text-align: center; color: {DISABLED_TEXT_COLOR}; font-size: 1.05rem; margin: 0.6rem 0; }}
    .difficulty-tag {{
        text-align: center; color: {TEXT_COLOR}; font-weight: 700; letter-spacing: 0.12em; font-size: 0.95rem;
        margin: -0.6rem 0 1.2rem;
    }}
    .error-text {{ text-align: center; color: {WRONG_COLOR}; font-weight: 700; margin: 0.4rem 0; }}
    .standings {{ margin: 0.8rem auto 0.4rem; color: {TEXT_COLOR}; font-size: 1.1rem; }}
    .standings, .standings tr, .standings td, .standings th {{ border: none !important; background: transparent !important; }}
    .standings th {{ color: {DISABLED_TEXT_COLOR}; font-weight: 400; font-size: 0.85rem; padding: 0 12px; text-align: center; }}
    .standings td {{ padding: 2px 12px; }}
    .standings td.pos {{ text-align: right; }}
    .standings td.name {{ text-align: left; }}
    .standings td.num {{ text-align: center; min-width: 3em; }}
    .standings tr.me td {{ color: {ACCENT_COLOR}; font-weight: 700; }}
    .standings tr.left td {{ color: {DISABLED_TEXT_COLOR}; }}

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
        .frame.selected, .frame.correct, .frame.wrong, .frame.missed {{ border-width: 5px; }}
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


# layer above a grid flag. kind: "selected", a result ("correct", "wrong", "missed") with its symbol,
# "dim" (after checking, flags without a result) or None
def frame_html(kind=None):
    symbol_img = f'<img src="{symbol_url(kind)}">' if kind in RESULT_COLORS else ""
    return f'<div class="frame {kind or ""}">{symbol_img}</div>'


@st.cache_data(show_spinner=False)
def rule_image(index):
    return RULES[index][2](IMAGE_SCALE)


# ---------- state ----------

def go_to(screen):
    st.session_state.screen = screen


# the multiplayer rooms, shared by all the players connected to this server
@st.cache_resource
def get_room_store():
    return RoomStore()


store = get_room_store()

if "screen" not in st.session_state:
    st.session_state.screen = "menu"
    st.session_state.game = GameSession()
    st.session_state.rule_index = 0
    st.session_state.multiplayer = False
    st.session_state.room_code = None
    st.session_state.player_id = None
    st.session_state.nickname = ""
    st.session_state.difficulty = DEFAULT_DIFFICULTY

game = st.session_state.game


# arrow at the top left that goes back to another screen (on_back runs first, if given)
def back_button(key, screen, on_back=None):
    with st.container(key=f"icon-{key}"):
        if st.button("←", key=key):
            if on_back:
                on_back()
            go_to(screen)
            st.rerun()


def page_title(text):
    st.markdown(f'<div class="page-title">{text}</div><div class="accent-line"></div>', unsafe_allow_html=True)


def center_column():
    return st.columns([1, 1.2, 1])[1]


# ---------- screens ----------

def show_menu():
    st.markdown('<div class="game-title">Flags around the world</div><div class="accent-line"></div>', unsafe_allow_html=True)
    _, center, _ = st.columns([1, 1, 1])
    with center:
        if st.button("Play", width="stretch"):
            go_to("difficulty")
            st.rerun()
        if st.button("How to play", width="stretch"):
            st.session_state.rule_index = 0
            go_to("rules")
            st.rerun()


# Easy, Medium or Hard: how many times the flags of each turn are shown
def show_difficulty():
    back_button("difficulty-back", "menu")
    page_title("Difficulty")
    with center_column():
        for difficulty in DIFFICULTY_LAPS:
            if st.button(difficulty, key=f"difficulty-{difficulty}", width="stretch"):
                st.session_state.difficulty = difficulty
                go_to("mode")
                st.rerun()


# a new single player game
def start_single_player():
    st.session_state.game_id = st.session_state.get("game_id", 0) + 1
    st.session_state.multiplayer = False
    st.session_state.game = GameSession(st.session_state.difficulty)
    st.session_state.game.start_next_turn()
    go_to("play")


def show_mode():
    back_button("mode-back", "difficulty")
    page_title("Play")
    st.markdown(f'<div class="difficulty-tag">{st.session_state.difficulty.upper()}</div>', unsafe_allow_html=True)
    with center_column():
        if st.button("Single player", width="stretch"):
            start_single_player()
            st.rerun()
        if st.button("Multiplayer", width="stretch"):
            st.session_state.join_open = False
            st.session_state.room_error = ""
            go_to("mp_menu")
            st.rerun()


# ---------- multiplayer ----------

# enter a room (created or joined) with a new game session
def enter_room(code, player_id):
    st.session_state.game_id = st.session_state.get("game_id", 0) + 1
    st.session_state.multiplayer = True
    st.session_state.room_code = code
    st.session_state.player_id = player_id
    st.session_state.game = GameSession()
    st.session_state.join_open = False
    go_to("mp_lobby")


def leave_room():
    if st.session_state.room_code:
        store.leave(st.session_state.room_code, st.session_state.player_id)
    st.session_state.multiplayer = False
    st.session_state.room_code = None
    st.session_state.player_id = None
    st.session_state.join_open = False


# the room of this player, telling the server that the player is still connected
def current_room():
    store.heartbeat(st.session_state.room_code, st.session_state.player_id)
    return store.view(st.session_state.room_code)


# start playing the current turn of the room
def play_room_turn(room):
    st.session_state.game.difficulty = room.difficulty  # the difficulty of the room, chosen by its creator
    st.session_state.game.load_turn(room.turn, room.turn_flags, room.grid_flags, room.flags_to_find)
    go_to("play")


# the room has disappeared (e.g. the server restarted): back to the multiplayer page with a message
def room_lost():
    leave_room()
    st.session_state.room_error = "The room is no longer available."
    go_to("mp_menu")
    st.rerun(scope="app")


# nickname with Create and Join; after Join, only the room code with Continue
# (the back arrow goes back from the room code to Create and Join)
def show_mp_menu():
    joining = st.session_state.get("join_open", False)

    def close_join():
        st.session_state.join_open = False
        st.session_state.room_error = ""

    back_button("mp-back", "mp_menu" if joining else "mode", on_back=close_join)
    page_title("Multiplayer")
    with center_column():
        result = room_form(
            mode="join" if joining else "start",
            nickname=st.session_state.nickname,
            max_name_length=MAX_NAME_LENGTH,
            code_length=ROOM_CODE_LENGTH,
            accent_color=ACCENT_COLOR,
            accent_hover_color=ACCENT_HOVER_COLOR,
            button_text_color=BUTTON_TEXT_COLOR,
            disabled_bg_color=DISABLED_BG_COLOR,
            disabled_text_color=DISABLED_TEXT_COLOR,
            text_color=TEXT_COLOR,
            input_color=PANEL_COLOR,
            key="room-form",
            default=None,
        )
        # the component keeps returning its last click: handle each click only once
        if result and result["id"] != st.session_state.get("handled_click"):
            st.session_state.handled_click = result["id"]
            handle_room_form(result)
        if st.session_state.get("room_error"):
            st.markdown(f'<div class="error-text">{st.session_state.room_error}</div>', unsafe_allow_html=True)


def handle_room_form(result):
    st.session_state.nickname = result["nickname"]
    st.session_state.room_error = ""
    try:
        if result["action"] == "create":
            enter_room(*store.create_room(result["nickname"], st.session_state.difficulty))
        elif result["action"] == "join":
            st.session_state.join_open = True
        else:  # "continue": join the room with the code
            enter_room(*store.join_room(result["code"], result["nickname"]))
        st.rerun()
    except RoomError as error:
        st.session_state.room_error = str(error)


# names of the players, with "host" and "you" tags
def player_label(player, me):
    tags = [tag for tag, show in (("host", player.is_host), ("you", player.id == me)) if show]
    tag_html = f' <span class="tag">({", ".join(tags)})</span>' if tags else ""
    return f"{player.name}{tag_html}"


def show_mp_lobby():
    back_button("lobby-back", "mp_menu", on_back=leave_room)
    page_title("Multiplayer")
    lobby_status()


# updated every second: room code, players and Play button for the host (when there are enough players);
# when the host starts, everybody goes to the first turn
@st.fragment(run_every=1)
def lobby_status():
    room = current_room()
    if room is None:
        room_lost()
    if room.state == "playing":
        play_room_turn(room)
        st.rerun(scope="app")

    me = st.session_state.player_id
    players = room.active_players
    names = "<br>".join(player_label(p, me) for p in players)
    count = f"{len(players)} player{'s' if len(players) != 1 else ''}"
    st.markdown(
        f'<div class="room-label">ROOM CODE</div><div class="room-code"><span>{room.code}</span></div>'
        f'<div class="difficulty-tag">{room.difficulty.upper()}</div>'
        f'<div class="player-count">{count}</div><div class="player-list">{names}</div>',
        unsafe_allow_html=True,
    )
    if room.player(me) and room.player(me).is_host:
        if room.can_start:  # the Play button appears when there are enough players
            with center_column():
                if st.button("Play", key="lobby-play", width="stretch"):
                    try:
                        store.start_game(room.code, me)
                    except RoomError as error:
                        st.session_state.room_error = str(error)
                    st.rerun(scope="app")
    else:
        st.markdown('<div class="waiting">Waiting for the host to start…</div>', unsafe_allow_html=True)


# keeps the player connected while the screen doesn't change by itself (flags playing, choosing in the grid)
@st.fragment(run_every=5)
def keep_alive():
    if store.view(st.session_state.room_code) is None:
        room_lost()
    store.heartbeat(st.session_state.room_code, st.session_state.player_id)


# updated every second: standings of the turn and, when everybody has submitted, the host's button to go on;
# when the host goes on, everybody goes to the next turn (or to the results)
@st.fragment(run_every=1)
def turn_status():
    room = current_room()
    if room is None:
        room_lost()
    if room.state == "finished":
        go_to("mp_recap")
        st.rerun(scope="app")
    if room.turn > game.turn:
        play_room_turn(room)
        st.rerun(scope="app")

    me = st.session_state.player_id
    st.markdown(f'<div class="score-row room-label">TURN {room.turn} / {NUM_TURNS}</div>', unsafe_allow_html=True)
    # the scores of the others appear only after this player has submitted
    st.markdown(standings_html(room, me, show_turn=True, reveal=game.checked, show_position=False), unsafe_allow_html=True)

    if not game.checked:
        return  # still choosing
    waiting_for = [p for p in room.active_players if not p.has_submitted]
    if waiting_for:
        names = ", ".join(p.name for p in waiting_for)
        st.markdown(f'<div class="waiting">Waiting for {names}…</div>', unsafe_allow_html=True)
    elif room.player(me) and room.player(me).is_host:
        if st.button("Results" if room.is_last_turn else "Next turn", key="mp-next", width="stretch"):
            store.next_turn(room.code, me)
            st.rerun(scope="app")
    else:
        st.markdown('<div class="waiting">Waiting for the host…</div>', unsafe_allow_html=True)


# tick drawn as an image, so it looks the same with every font (a ✓ character may be missing in some fonts)
TICK_SVG = (
    '<svg viewBox="0 0 16 16" width="0.9em" height="0.9em" style="vertical-align: -0.05em">'
    '<path d="M2.5 8.5l3.5 3.5 7.5-8" fill="none" stroke="currentColor" stroke-width="2.6" '
    'stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


# table of the players sorted by total score; show_turn adds the score of the current turn
# (with reveal=False only a tick for who has submitted, and the totals of the previous turns);
# show_position adds the position at the start of each row
def standings_html(room, me, show_turn=False, reveal=True, show_position=True):
    def total(player):
        return player.total if reveal or not player.has_submitted else player.total - player.turn_score

    players = sorted(room.players, key=lambda p: -total(p))
    position_header = "<th></th>" if show_position else ""
    turn_header = "<th>Turn</th>" if show_turn else ""
    rows = [f"<tr>{position_header}<th></th>{turn_header}<th>Total</th></tr>"]
    for player in players:
        css = "me" if player.id == me else ("" if player.is_active else "left")
        position = ""
        if show_position:
            number = 1 + sum(total(other) > total(player) for other in players)  # same score, same position
            position = f'<td class="pos">{number}</td>'
        name = player.name + ("" if player.is_active else ' <span class="tag">(left)</span>')
        turn = ""
        if show_turn:
            if not player.has_submitted:
                turn = '<td class="num">…</td>'
            else:
                turn = f'<td class="num">{player.turn_score if reveal else TICK_SVG}</td>'
        rows.append(f'<tr class="{css}">{position}<td class="name">{name}</td>{turn}<td class="num">{total(player)}</td></tr>')
    return f'<table class="standings">{"".join(rows)}</table>'


def show_mp_recap():
    room = store.view(st.session_state.room_code)
    page_title("Results")
    if room is not None:
        st.markdown(f'<div class="difficulty-tag">{room.difficulty.upper()}</div>', unsafe_allow_html=True)
        st.markdown(standings_html(room, st.session_state.player_id), unsafe_allow_html=True)
    st.markdown('<div style="height: 1.6rem"></div>', unsafe_allow_html=True)
    with center_column():
        if st.button("Home", width="stretch"):
            leave_room()
            go_to("menu")
            st.rerun()


# ---------- single player and shared screens ----------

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


# the whole turn (countdown, flags shown game.laps times, countdown) is played in the browser by the component;
# when it has finished it returns True and the grid is shown
def show_play():
    st.markdown('<div class="sequence-space"></div>', unsafe_allow_html=True)
    done = sequence_player(
        images=[big_flag_url(code) for code in game.turn_flags],
        title=f"Turn {game.turn} of {NUM_TURNS}",
        turn_countdown=TURN_COUNTDOWN,
        grid_countdown=GRID_COUNTDOWN,
        laps=game.laps,
        display_ms=DISPLAY_TIME_MS,
        step_ms=COUNTDOWN_STEP_MS,
        accent_color=ACCENT_COLOR,
        text_color=TEXT_COLOR,
        key=f"sequence-{st.session_state.get('game_id', 0)}-{game.turn}",
        default=False,
    )
    if st.session_state.multiplayer:
        keep_alive()
    if done:
        go_to("grid")
        st.rerun()
    # while the browser plays the flags, prepare the grid images
    for code in game.grid_flags:
        grid_flag_html(code)


def show_grid():
    if st.session_state.multiplayer:
        show_multiplayer_grid()
        return

    show_flags_grid()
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


# score box and the grid of flags to choose from
def show_flags_grid():
    # less space above, and a grid never taller than the screen, so the Submit button is always visible
    # (the grid is about 0.8 times as tall as it is wide: the width is limited by the height of the window)
    st.markdown(
        "<style>.block-container { padding-top: 1rem; }"
        f"div.st-key-no-wrap-grid {{ max-width: calc((100vh - {GRID_VERTICAL_SPACE}px) * 1.25); margin: 0 auto; }}"
        "</style>",
        unsafe_allow_html=True,
    )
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
                    frame = frame_html(game.result_of(code) or "dim")
                else:
                    frame = frame_html("selected" if code in game.selected_flags else None)
                with st.container(key=f"cell-{code}"):
                    st.markdown(grid_flag_html(code), unsafe_allow_html=True)
                    st.markdown(frame, unsafe_allow_html=True)
                    if st.button("Select", key=f"select-{code}", disabled=game.checked):
                        game.toggle(code)
                        st.rerun()


# multiplayer: the grid on the left and the standings of the turn on the right (below it on phones),
# so they are always on screen; Submit sends the answer to the room
def show_multiplayer_grid():
    st.markdown("<style>.block-container { max-width: 1180px; }</style>", unsafe_allow_html=True)
    left, right = st.columns([3, 1.1], gap="large")
    with left:
        show_flags_grid()
        if not game.checked:
            _, center, _ = st.columns([1, 1, 1])
            with center:
                if st.button("Submit", disabled=not game.can_submit, width="stretch"):
                    try:
                        store.submit(
                            st.session_state.room_code, st.session_state.player_id, game.turn, game.selected_flags
                        )
                    except RoomError:
                        pass  # the turn is over (e.g. this player was too slow and was left behind)
                    game.submit()
                    st.rerun()
    with right:
        turn_status()


def show_recap():
    rows = "".join(f"<tr><td>Turn {i + 1}</td><td>{score} / {NUM_TO_FIND}</td></tr>" for i, score in enumerate(game.turn_scores))
    st.markdown(
        '<div class="game-title" style="font-size: 2.8rem">Results</div>'
        '<div class="accent-line" style="margin-bottom: 30px"></div>'
        f'<div class="difficulty-tag">{game.difficulty.upper()}</div>'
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
SCREENS = {
    "menu": show_menu,
    "difficulty": show_difficulty,
    "mode": show_mode,
    "rules": show_rules,
    "play": show_play,
    "grid": show_grid,
    "recap": show_recap,
    "mp_menu": show_mp_menu,
    "mp_lobby": show_mp_lobby,
    "mp_recap": show_mp_recap,
}
page = st.empty()
with page.container():
    SCREENS[st.session_state.screen]()
