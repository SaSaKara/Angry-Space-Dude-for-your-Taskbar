# Desktop Pet

A small animated desktop pet built with Python and Tkinter.

## Run

- Windows: download and extract the ZIP from [GitHub Releases](https://github.com/SaSaKara/Angry-Space-Dude-for-your-Taskbar/releases/latest), then open `AngrySpaceDude.exe`.
- Windows from source: run `py main.py`.
- macOS from source: install the requirements with `python3 -m pip install -r requirements.txt`, then run `python3 main.py`.

The Windows version aligns the sprite with the taskbar and displays short Space Marine lines when the pet stops or fires. The macOS entry point continues to use the existing native Cocoa window.

## Features

- Transparent window
- Gravity-based spawn from the top of the screen
- Walk / idle / fire / drag / descend states
- Random direction changes
- Right-click context menu
- Pause / resume with Space
- Exit with Escape
- Asset fallback support

## Project Structure

```text
desktop-pet/
│
├─ main.py
├─ README.md
├─ requirements.txt
├─ .gitignore
│
├─ pet/
│   ├─ __init__.py
│   ├─ app.py
│   └─ utils.py
│
└─ assets/