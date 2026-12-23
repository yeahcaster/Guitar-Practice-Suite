#!/usr/bin/env python3
"""
Guitar Practice Suite (the version is VERSION, below)

One menu for all of the practice programs. Press a program's number and it runs
exactly as if you had double-clicked it. When you quit it, you're back at the menu.

How to run (Windows):
    Double-click launcher.py, or open Windows Terminal in this folder and type:
        py launcher.py

How it finds the programs:
    Every folder next to this file that has a program.json in it is a program.
    To add one, put its folder here with a program.json like this:

        {
            "name": "Guitar Fretboard Trainer",
            "description": "Timed drills you play on the guitar",
            "run": "fretboard_trainer.py",
            "order": 2
        }

    name    what the menu calls it (required)
    run     the file to start, inside that folder (required). A .py file runs
            with the same Python as the launcher.
    description   one line shown next to the name (optional)
    order   where it goes in the menu, lowest first (optional). Programs
            without one go after the numbered ones, A to Z.
    args    words to start it with (optional): "args": ["plan"] runs
            fretboard_trainer.py plan
    also    more menu items from the same folder (optional): a list of
            { "name", "description", "args", "order", "key" }, each like the
            above (its own "run" too, if it starts another file). Guitar
            Fretboard Trainer uses it for Daily Practice Plan, which is part of it.
    key     a letter that opens it too, besides its number (optional). It isn't
            shown in the menu: it's the letter the programs already use for it,
            for people who reach for it out of habit ([m] Metronome, [c] Daily
            Practice Plan, as on the trainer's menu). Not q, which quits, or a
            (About).

    Nothing in this file needs to change when a program is added, renamed or
    updated. The menu is built fresh every time it's shown.

Every program still runs on its own too. The launcher doesn't change them: it
starts each one in its own folder, in its own process, so a program's settings
files land where they always do, and a crash or Ctrl+C in a program only stops
that program.

The opening: when the launcher starts, a neck drops in, plays the chord of the day's
arpeggio (Daily Practice Plan's, always in the same place on the neck, so only the
shape changes from day to day) and the title fades in (about 3 seconds). Any key skips it; a key that's on the menu
(a program's number, or its letter) opens that program right away. It plays only
in a window that can show it (a terminal with colors, 60 x 16 or more), and only
when the launcher starts, not when you come back from a program. [a] on the menu
is About: every program's version, and the credits.

Keys, the same in every program of the suite:
    A letter, or a number in a list of 9 or fewer, acts the moment you press it.
    q or Esc goes back, or quits.
    Q (Shift+q) quits to the terminal from any screen, launcher included.
    Enter only finishes something you typed (a number above 9, a fret, a chord name).
    On a screen you just read, any key goes on.

GitHub: github.com/yeahcaster/Guitar-Practice-Suite
No extra installs. Standard Python 3.6 or newer is all it needs.
"""

from __future__ import print_function

import json
import os
import signal
import shutil
import subprocess
import sys
import time

VERSION = "1.11"
QUIT_ALL_CODE = 20      # a program that ends with this code (Q) closes the launcher too
SUITE_NAME = "Guitar Practice Suite"
HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = "program.json"


# ---------- Finding the programs ----------
class Program(object):
    def __init__(self, folder, name, description, script, order, args=(), key=None):
        self.folder = folder
        self.name = name
        self.description = description
        self.script = script
        self.order = order
        self.args = list(args)
        self.key = key          # a letter that opens it too (not shown in the menu)


def read_entry(folder, info, run_default=""):
    """One menu item from program.json (the file itself, or one of its "also" items).
    Returns (Program, None) or (None, problem)."""
    if not isinstance(info, dict):
        return None, "program.json should be { ... } with a name and a run"
    name = str(info.get("name") or "").strip()
    run = str(info.get("run") or run_default).strip()
    if not name or not run:
        return None, 'program.json needs a "name" and a "run"'
    script = os.path.join(folder, run)
    if not os.path.isfile(script):
        return None, "%s isn't in that folder" % run
    args = info.get("args") or []
    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
        return None, '"args" in program.json should be a list, like ["plan"]'

    order = info.get("order")
    if isinstance(order, bool) or not isinstance(order, (int, float)):
        order = None
    description = str(info.get("description") or "").strip()
    key = str(info.get("key") or "").strip().lower()
    if len(key) != 1 or not key.isalpha() or key == "q":     # q quits: never a program's
        key = None
    return Program(folder, name, description, script, order, args, key), None


def read_program(folder):
    """Read one folder's program.json. Returns ([Program, ...], None) or (None, problem):
    the program, and any "also" items after it."""
    path = os.path.join(folder, MANIFEST)
    try:
        with open(path, encoding="utf-8-sig") as f:
            info = json.load(f)
    except ValueError as e:
        return None, "program.json has a typo in it (%s)" % e
    except (IOError, OSError) as e:
        return None, "couldn't read program.json (%s)" % e
    program, problem = read_entry(folder, info)
    if problem:
        return None, problem
    programs = [program]
    also = info.get("also") or []
    if not isinstance(also, list):
        return None, '"also" in program.json should be a list of { ... }'
    for item in also:
        extra, problem = read_entry(folder, item, info.get("run") or "")
        if problem:
            return None, problem
        programs.append(extra)
    return programs, None


def find_programs(base=HERE):
    """Every folder next to this file with a program.json in it, in menu order.
    Also returns the folders whose program.json couldn't be used, and why,
    so the menu can say so instead of quietly leaving them out."""
    programs, problems = [], []
    try:
        entries = sorted(os.listdir(base))
    except OSError:
        entries = []
    for entry in entries:
        folder = os.path.join(base, entry)
        if entry.startswith(".") or not os.path.isfile(os.path.join(folder, MANIFEST)):
            continue
        found, problem = read_program(folder)
        if found:
            programs.extend(found)
        else:
            problems.append((entry, problem))
    programs.sort(key=lambda p: (p.order is None, p.order or 0, p.name.lower()))
    return programs, problems


# ---------- Screen and keyboard ----------
def clear_screen():
    """A fresh screen, in a terminal only (in IDLE, or with the output going to a file,
    there's no screen to clear)."""
    if sys.stdout.isatty():
        os.system("cls" if os.name == "nt" else "clear")


def screen_size():
    try:
        import shutil
        size = shutil.get_terminal_size((100, 30))
        return size.columns, size.lines
    except Exception:
        return 100, 30


def screen_width():
    return screen_size()[0]


def enable_ansi():
    """Colors in the Windows console (Windows Terminal has them on already)."""
    if os.name != "nt":
        return True
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))
    except Exception:
        return False


COLOR = sys.stdout.isatty() and enable_ansi()


def bold(text):
    return "\x1b[1m" + text + "\x1b[0m" if COLOR else text


def gray(text):
    return "\x1b[90m" + text + "\x1b[0m" if COLOR else text


def yellow(text):
    return "\x1b[1;33m" + text + "\x1b[0m" if COLOR else text


def read_key():
    """Wait for a single keypress and return it (no Enter needed)."""
    if os.name == "nt":
        import msvcrt
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):     # arrow/function keys arrive in two parts; ignore them
            msvcrt.getwch()
            return ""
        return ch
    import select
    import termios
    import tty
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = os.read(fd, 1).decode("utf-8", "ignore")
        if ch == "\x1b":                # an arrow key sends Esc plus more: ignore those
            extra = False
            while select.select([fd], [], [], 0.03)[0]:
                os.read(fd, 8)
                extra = True
            if extra:
                return ""
        return ch
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def ask(prompt):
    """Typed answer, for windows that can't read single keys (like IDLE)."""
    try:
        return input(prompt).strip()
    except EOFError:
        return "q"


def any_key(prompt):
    """A message to read: any key goes on (Enter in windows that can't read single keys)."""
    if sys.stdin.isatty() and sys.stdout.isatty():
        print(prompt.replace("ENTER", "any key"), end="", flush=True)
        try:
            read_key()
        except KeyboardInterrupt:
            pass
        print()
    else:
        ask(prompt.replace("ENTER", "Enter"))


# ---------- The opening and About ----------
LOGO_FRETS = 12
LOGO_INLAYS = {3: (2,), 5: (2,), 7: (2,), 9: (2,), 12: (1, 3)}  # fret -> the gaps its dots sit in (0 = under the high e)
LOGO_BOX = [(5, 5), (5, 8), (4, 5), (4, 7), (3, 5), (3, 7),      # the A minor pentatonic box at the 5th fret,
            (2, 5), (2, 7), (1, 5), (1, 8), (0, 5), (0, 8)]      # low E to high e: (string, fret), 0 = high e
LOGO_TITLE = " ".join(SUITE_NAME.upper())


def logo_lines(frets=LOGO_FRETS, inlays=True, notes=(), new=None, title=len(LOGO_TITLE)):
    """The neck: the nut, 6 strings, 12 frets with their dots, then the title under it.
    frets: how many frets are drawn so far (the rest is blank, so nothing moves).
    notes: (string, fret) shown as dots on the strings; new: the one just played.
    title: how many of the title's letters are up."""
    rows = []
    for r in range(11):
        on_string = r % 2 == 0
        line = gray("\u2551") if frets else " "
        for f in range(1, LOGO_FRETS + 1):
            if f > frets:
                line += "    "
                continue
            if on_string and (r // 2, f) in notes:
                dot = "\u25cf"
                cell = gray("\u2500") + (yellow(dot) if (r // 2, f) == new else "\x1b[33m" + dot + "\x1b[0m" if COLOR else dot) + gray("\u2500")
            elif on_string:
                cell = gray("\u2500" * 3)
            elif inlays and (r - 1) // 2 in LOGO_INLAYS.get(f, ()):
                cell = " \u25cf "
            else:
                cell = "   "
            wire = ("\u2524" if f == LOGO_FRETS else "\u253c") if on_string else "\u2502"
            line += cell + gray(wire)
        rows.append(line)
    rows += ["", bold(LOGO_TITLE[:title]) + " " * (len(LOGO_TITLE) - title)]
    return rows


LOGO_W = 1 + 4 * LOGO_FRETS                # the neck's width (the title is narrower)


def logo_fits():
    width, height = screen_size()
    return COLOR and width >= 60 and height >= 16           # (the neck is 49 wide)


class KeysDuring(object):
    """Keys pressed while something plays (the opening): poll(seconds) waits that long,
    or until a key, and returns it ("" for none). On Linux and Mac the terminal reads
    keys one at a time while it's on; it's put back after."""
    def __enter__(self):
        self.old = None
        if os.name != "nt":
            import termios
            import tty
            self.fd = sys.stdin.fileno()
            self.old = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)
        return self

    def poll(self, seconds):
        end = time.time() + seconds
        if os.name == "nt":
            import msvcrt
            while True:
                if msvcrt.kbhit():
                    ch = msvcrt.getwch()
                    if ch in ("\x00", "\xe0"):
                        msvcrt.getwch()
                        return " "
                    return ch
                if time.time() >= end:
                    return ""
                time.sleep(0.01)
        import select
        left = max(0.0, end - time.time())
        if select.select([self.fd], [], [], left)[0]:
            ch = os.read(self.fd, 1).decode("utf-8", "ignore")
            if ch == "\x1b":
                while select.select([self.fd], [], [], 0.03)[0]:
                    os.read(self.fd, 8)
            return ch or " "
        return ""

    def __exit__(self, *exc):
        if self.old is not None:
            import termios
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)
        return False


def today_shape_start():
    """The opening's box is the chord of the day's arpeggio (the trainer's own shape for
    it, in the box's place): the trainer works it out (fretboard_trainer.py logo) in a
    process of its own while the neck comes in, so the animation doesn't wait on it.
    None when there's no trainer next to the launcher."""
    folder = os.path.join(HERE, "fretboard_trainer")
    if not os.path.isfile(os.path.join(folder, "fretboard_trainer.py")):
        return None
    try:
        return subprocess.Popen([sys.executable, "-B", "fretboard_trainer.py", "logo"], cwd=folder,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except (OSError, ValueError):
        return None


def today_shape(proc, wait):
    """The day's shape from today_shape_start ([(string, fret)], string 0 the high e), or
    the A minor pentatonic box when there's no trainer, it takes longer than wait
    seconds, or anything about it is off."""
    if proc is None:
        return LOGO_BOX
    try:
        out, _ = proc.communicate(timeout=max(0.0, wait))
        notes = [tuple(n) for n in json.loads(out.decode("utf-8", "ignore") or "{}").get("notes", [])]
        if 4 <= len(notes) <= 24 and all(0 <= s <= 5 and 1 <= f <= LOGO_FRETS for s, f in notes):
            return notes
    except Exception:                              # (too slow, or not what it should be)
        try:
            proc.kill()
        except Exception:
            pass
    return LOGO_BOX


TITLE_FADE = (234, 236, 238, 240, 242, 244, 246, 248, 250, 252, 254)   # 256-color grays, black to white


def opening():
    """The neck drops in from the top, plays the chord of the day's arpeggio from the low
    E up (a note at a time, each one staying lit, always in the same place on the neck,
    so only the shape changes from day to day: an easter egg), and the title fades in
    from black under it, the shape still on the neck: about 3 seconds. Returns the key
    that cut it short, or ""."""
    started = time.time()
    proc = today_shape_start()
    width, height = screen_size()
    width -= 1
    lines = logo_lines()
    top = max(1, (height - len(lines)) // 2 - 1)
    left = max(0, (width - LOGO_W) // 2)
    title_left = max(0, (width - len(LOGO_TITLE)) // 2)
    blank = " " * LOGO_W

    def draw(rows, at=0, fade=None):
        """The neck's rows with its top at row top + at (above the window: cut off), and
        the title (fade: its gray, None for none yet, "" for full)."""
        out = "\x1b[?25l"                           # (no cursor while it plays)
        for r in range(1, top + 11):                 # the neck's place, and above it
            i = r - (top + at)
            row = rows[i] if 0 <= i < 11 else blank
            out += "\x1b[%d;%dH" % (r, left + 1) + row
        if fade is not None:
            title = bold(LOGO_TITLE) if fade == "" else "\x1b[38;5;%dm%s\x1b[0m" % (fade, LOGO_TITLE)
            out += "\x1b[%d;%dH" % (top + 12, title_left + 1) + (title if COLOR else LOGO_TITLE)
        sys.stdout.write(out)
        sys.stdout.flush()

    clear_screen()
    key = ""
    try:
        with KeysDuring() as keys:
            neck = logo_lines()[:11]
            drop = top + 10                          # its bottom row at the top of the window, then down
            for n in range(1, 9):                    # fast, easing in to where it sits
                draw(neck, -int(round(drop * (1 - n / 8.0) ** 2)))
                key = keys.poll(0.03)
                if key:
                    return key
            key = keys.poll(0.15)
            if key:
                return key
            box = today_shape(proc, 1.2 - (time.time() - started))
            for i in range(len(box)):
                draw(logo_lines(notes=box[:i + 1], new=box[i])[:11])
                key = keys.poll(0.07)
                if key:
                    return key
            shown = logo_lines(notes=box)[:11]
            draw(shown)
            key = keys.poll(0.3)
            if key:
                return key
            for g in TITLE_FADE:                     # the title fades in from black
                draw(shown, fade=g)
                key = keys.poll(0.06)
                if key:
                    return key
            draw(shown, fade="")
            key = keys.poll(0.5)
    except KeyboardInterrupt:
        key = "\x03"
    finally:
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        sys.stdout.write("\x1b[?25h\x1b[0m")
        sys.stdout.flush()
    return key


def program_version(program):
    """The VERSION = "..." line near the top of a program's file, or "" if it has none."""
    try:
        with open(os.path.join(program.folder, program.script), encoding="utf-8", errors="replace") as fh:
            for _ in range(200):
                line = fh.readline()
                if not line:
                    break
                if line.startswith("VERSION = "):
                    return line.split("=", 1)[1].strip().strip("\"'")
    except (OSError, IOError):
        pass
    return ""


CREDITS = [
    ("Kord", "the fretboard in a terminal that started it"),
    ("fretboardgenerator.com", "the neck maps Neck Map Generator is modeled on"),
    ("Brandon D'Eon", "naming the pentatonic boxes by their mode"),
    ("Andr\u00e9s Segovia", "his scales (from classtab.org)"),
    ("guitar-chords.org.uk", "a reference for full arpeggio shapes"),
]


def about(programs):
    """About ([a] on the menu), like the credits at the end of a film: the title, who
    made it, every program's version (each once, though a program can have more than
    one menu item) and the thanks, each pair on either side of one line down the
    middle."""
    clear_screen()
    width, height = screen_size()
    width -= 1
    versions, seen = [], set()
    for p in programs:
        if p.script in seen or p.args:
            continue
        seen.add(p.script)
        versions.append((p.name, program_version(p)))
    for p in programs:                              # (an item that runs a program with
        if p.script not in seen:                    # words, alone: its version too)
            seen.add(p.script)
            versions.append((p.name, program_version(p)))
    pairs = versions + CREDITS
    lw = max(len(a) for a, _ in pairs)
    rw = max(len(b) for _, b in pairs)
    if lw + 3 + rw > width - 2:                     # a narrow window: each thanks on two lines
        lw = 0
    left = max(0, (width - (lw + 3 + rw if lw else rw)) // 2)

    def middle(text, plain=None):
        return " " * max(0, (width - len(plain if plain is not None else text)) // 2) + text

    def pair(a, b, short=False):
        if lw:
            return [" " * left + a.rjust(lw) + "   " + gray(b)]
        if short:                                   # (a version: still one line)
            return [middle(a + "   " + gray(b), a + "   " + b)]
        return [middle(a), middle(gray(b), b)]

    title = LOGO_TITLE if len(LOGO_TITLE) <= width - 4 else SUITE_NAME
    body = [middle(bold(title), title), middle(gray(VERSION), VERSION), "",
            middle("Made by yeahcaster"), ""]
    for a, b in versions:
        body += pair(a, b, short=True)
    body += ["", middle(bold("THANKS"), "THANKS"), ""]
    for a, b in CREDITS:
        body += pair(a, b)
    note = "Written with Claude, by Anthropic"
    body += ["", middle(gray(note), note), "", middle(gray("Any key: back"), "Any key: back")]
    top = max(0, (height - len(body) - 2) // 3)
    print("\n" * top + "\n".join(body))
    if sys.stdin.isatty() and sys.stdout.isatty():
        try:
            read_key()
        except KeyboardInterrupt:
            pass
    else:
        ask("")


# ---------- The menu ----------
def show_menu(programs, problems, single_keys):
    """The title in the middle at the top, then the programs as a block in the middle
    of the window: each one's key, its name, and what it is (beside the name, or under
    it in a narrow window). With room to spare there's a blank row between programs,
    and the block sits a third of the way down."""
    clear_screen()
    width, height = screen_size()
    width -= 1
    title = "%s %s" % (SUITE_NAME.upper(), VERSION)
    pad = " " * max(0, (width - len(title)) // 2)
    head = [pad + bold(title), pad + bold("\u2550" * len(title)), ""]
    foot = [gray("[a]") + " about   " + gray("[q]") + " quit"]
    if problems:
        foot = ["Left out of the menu:"] + ["  %s: %s" % (f, why) for f, why in problems] + [""] + foot
    keys = ["[%d]" % i for i in range(1, len(programs) + 1)]
    key_w = max([len(k) for k in keys] + [3])
    name_w = max([len(p.name) for p in programs] + [0])
    side_w = key_w + 3 + name_w + 6 + max([len(p.description) for p in programs] + [0])
    room = height - len(head) - len(foot) - 5

    def entries(beside, cut=None):
        """Each program as its lines, and how wide they are."""
        out = []
        for k, p in zip(keys, programs):
            desc = p.description
            if cut and len(desc) > cut:
                desc = desc[:cut - 3] + "..."
            name = gray(k.ljust(key_w)) + "   " + bold(p.name.ljust(name_w if beside else 0))
            if beside:
                out.append(([name + "      " + gray(desc)], key_w + 3 + name_w + 6 + len(desc)))
            else:
                out.append(([name, " " * (key_w + 3) + gray(desc)], key_w + 3 + max(len(p.name), len(desc))))
        return out
    if side_w <= width - 4:
        progs = entries(True)
    elif 2 * len(programs) <= room:
        progs = entries(False, max(20, width - 4 - (key_w + 3)))
    else:
        progs = entries(True, max(20, width - 4 - (key_w + 3 + name_w + 6)))
    per = len(progs[0][0]) if progs else 1
    spaced = (per + 1) * len(progs) <= room
    block_w = max([w for _, w in progs] + [len(x) for x in foot])
    left = " " * max(2, (width - block_w) // 2)
    body = []
    if not programs:
        body += ["No programs found. Each program needs its own folder next to",
                 "launcher.py, with a program.json in it (see the top of launcher.py).", ""]
    for lines, _ in progs:
        body += lines + ([""] if spaced else [])
    if not spaced:
        body.append("")
    body += [""] + foot
    top = max(0, (height - len(head) - len(body) - 4) // 3)
    print("\n" * top, end="")
    for line in head + [""]:
        print(line)
    for line in body:
        print(left + line if line else line)
    print()
    if single_keys:
        print(left + "Open: ", end="", flush=True)


def pick(programs, single_keys, ch=None):
    """Returns the chosen Program, "quit", "about", or None (redraw the menu). ch: a key
    already pressed (during the opening)."""
    if single_keys:
        if ch is None:
            ch = read_key()
        if ch in ("q", "Q", "\x1b", "\x03"):      # q, Q, Esc, Ctrl+C
            return "quit"
        text = ch
    else:
        text = ask("  Open (its number, then [Enter]; q quits): ")
        if text.lower() in ("q", "quit", "exit"):
            return "quit"
    if text.lower() in ("a", "about"):
        return "about"
    if text.isdigit() and 1 <= int(text) <= len(programs):
        return programs[int(text) - 1]
    for p in programs:                            # a program's own letter ("key" in its
        if p.key and text.lower() == p.key:       # program.json), not shown in the menu
            return p
    return None


def run_program(program):
    """Start the program in its own folder and wait for it to finish."""
    clear_screen()
    if sys.stdout.isatty():                      # so a blank window while it loads doesn't look
        width = shutil.get_terminal_size((80, 24)).columns   # like a crash: the program's first
        line = "Opening %s..." % program.name    # screen takes its place
        print("\n" * 3 + " " * max(0, (width - len(line)) // 2) + line, flush=True)
    name = os.path.splitext(program.script)[0]
    if program.script.lower().endswith(".py") and name.isidentifier() and \
            os.path.isfile(os.path.join(program.folder, program.script)):
        # as a module (python -m), so Python keeps its compiled copy in __pycache__ and
        # doesn't read the whole file again every start (Dec 22: about 0.3 s for the trainer)
        command = [sys.executable, "-m", name] + program.args
    elif program.script.lower().endswith((".py", ".pyw")):
        command = [sys.executable, program.script] + program.args
    else:
        command = [program.script] + program.args
    try:
        process = subprocess.Popen(command, cwd=program.folder)
    except OSError as e:
        print("Couldn't start %s: %s" % (program.name, e))
        any_key("\n[ENTER] back to the menu ")
        return

    # Ctrl+C reaches the launcher as well as the program. While the program
    # runs, the launcher only notes it, so the program decides what Ctrl+C does.
    ctrl_c = []

    def note_ctrl_c(signum, frame):
        ctrl_c.append(True)

    old_handler = signal.signal(signal.SIGINT, note_ctrl_c)
    try:
        code = process.wait()
        time.sleep(0.1)     # lets a Ctrl+C that arrived during the wait land here
    finally:
        signal.signal(signal.SIGINT, old_handler)

    if code == QUIT_ALL_CODE:
        return "quit"          # Q in the program: straight out to the terminal
    if code != 0 and not ctrl_c:
        print()
        print("%s ended with an error (exit code %s). Anything it printed is above." % (program.name, code))
        any_key("[ENTER] back to the menu ")


def main():
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    early = opening() if interactive and logo_fits() else ""
    if early in ("\x03", "Q"):                      # Ctrl+C or Q during the opening
        clear_screen()
        return
    while True:
        programs, problems = find_programs()
        # Up to 9 programs: one keypress. More than that: type the number and Enter.
        single_keys = interactive and len(programs) <= 9
        choice = None
        if early:                                    # a key in the opening: a menu choice opens it;
            choice = pick(programs, True, early)     # q, Esc or any other key just ends the opening
            if choice in ("quit", "about"):
                choice = None
            early = ""
        if choice is None:
            show_menu(programs, problems, single_keys)
            try:
                choice = pick(programs, single_keys)
            except KeyboardInterrupt:
                choice = "quit"
        if choice == "quit":
            break
        if choice == "about":
            about(programs)
            continue
        if choice is not None:
            try:
                if run_program(choice) == "quit":
                    break
            except KeyboardInterrupt:
                pass        # a stray Ctrl+C from the program: back to the menu
    clear_screen()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        try:
            input("\nSomething went wrong (details above). Press Enter to close.")
        except Exception:
            pass
