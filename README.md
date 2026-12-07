# Flags around the world

A flag memory minigame inspired by the games of *The Devil's Plan* (season 3).

## How to play

1. **Memorize**: 10 flags appear one at a time, 1 second each, always in the same order.
   The sequence is shown 3 times on **Easy**, twice on **Medium**, once on **Hard**.
2. **Find**: a grid of 25 flags appears. Only 5 of them were in the sequence: select them and submit.
   The grid is full of traps: flags that look alike, and flags from the previous turns.
3. **Score**: 1 point for each flag found. 3 turns, 15 points max.

## Multiplayer (web version)

Play → difficulty → Multiplayer: enter a nickname, then **Create** a room or **Join** one with its 4-letter code.
The room uses the difficulty chosen by its creator. When at least 2 players are in the room, the host can start. Everybody sees the same flags;
after each turn the standings are shown and the host starts the next turn.
Rooms live in the memory of the server: they disappear if the app restarts or goes to sleep.

## Two versions, one game

- **Web** (Streamlit): `streamlit run streamlit_app.py`
- **Desktop** (tkinter): `python play_desktop.py`

Both use the same game logic, in the `flags_game` package.

## Setup

```bash
pip install -r requirements.txt
```

The first start prepares what is missing in `data/` and `assets/flags_small/`
(list of countries, small copies of the flags, similarity data): it takes about half a minute, then it's instant.

## Project structure

```
flags_game/          shared game logic
  config.py          paths, game rules, colors
  data.py            countries, small flags, hashes and color grids (loaded from data/)
  similarity.py      how similar two flags are (perceptual hash + color grid, mirrors included)
  rules.py           how the flags of each turn and of the grid are chosen, score
  session.py         state of a game (turns, selection, scores)
  multiplayer.py     multiplayer rooms: players, host, shared turns, standings
  graphics.py        images drawn with Pillow: flags, result symbols, icons
  rules_slides.py    the "How to play" slides
desktop/             desktop version (tkinter)
  app.py             screens and events
  windows.py         Windows details: sharp text, taskbar icon, dark title bar, centering
streamlit_app.py     web version (Streamlit)
web_components/      sequence_player: plays the flags of a turn in the browser, with precise timing
                     room_form: multiplayer form (nickname, Create, Join, room code)
play_desktop.py      starts the desktop version
tools/               check_similarity.py: prints distances between flags
assets/              flag images and font
data/                countries and similarity data
.streamlit/          theme of the web version
```

## Credits

- Flag images: [lipis/flag-icons](https://github.com/lipis/flag-icons), MIT license (`assets/flags/LICENSE.txt`).
- Country names: [flagcdn.com](https://flagcdn.com).
- Font: DejaVu Sans Bold, free license (`assets/fonts/DejaVu-LICENSE.txt`).
