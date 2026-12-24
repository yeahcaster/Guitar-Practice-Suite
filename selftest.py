#!/usr/bin/env python3
"""Guitar Practice Suite self-test, for whoever works on the programs (it isn't in the zip).

    python3 selftest.py              every check (a few minutes)
    python3 selftest.py --quick      the fast ones (about a minute)
    python3 selftest.py --data DIR   the trainer's checks run on a copy of DIR's practice data
    python3 selftest.py --only NAME  just the checks whose names have NAME in them
    python3 selftest.py --seed N     other random keys for the sessions (0 to start; each N
                                     is a different set, so a few runs cover more)

Run it in the suite's folder, with each program in its own folder next to it (the PC's
practice_programs folder, or the suite repo with its submodules). Nothing there is
touched: every check that runs a program runs a copy of it, in a temp folder. The
sessions (drills, study mode, Mix, Review, every menu screen) run without a terminal,
on scripted keys. Prints what failed and exits 1, or exits 0 when everything passed.

What it checks, so a change that breaks something is caught before it's installed:
  trainer   the drills file; every card of every drill builds, under different settings,
            and shows only its chord's or scale's notes; every arpeggio shape has every
            chord tone; the diatonic chords of each family; Daily Practice Plan's tables
            and its rounds (every key, position and strings in 576 days); the drill
            renames; the daily backup; the data files (an unreadable progress file is
            kept, the history reads the same however it grows); then every drill, its
            study mode, Mix, Review and every menu screen, run on random keys at different
            window sizes
  nmg       every root with every scale and chord; its screen on random keys and commands
  metronome its screen on random keys
  rkg       its screen on random keys; its keys: every round all 12, none the same as or a
            half step from the one before
  launcher  finding the programs, and what it does with a broken program.json
  sync      sync_check.py
"""

import argparse
import csv
import datetime
import importlib.util
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAMS = {"trainer": ("fretboard_trainer", "fretboard_trainer.py"),
            "nmg": ("neck_map_generator", "neck_map_generator.py"),
            "metronome": ("metronome", "metronome.py"),
            "rkg": ("random_key_generator", "random_key_generator.py")}
SIZES = [(80, 24), (100, 30), (140, 45), (220, 60)]


# ---------------------------------------------------------------------------------------
# Running a program: a copy in a temp folder, imported, with scripted keys

def sandbox(prog, data=None, settings=""):
    """A temp folder with a copy of the program (and the trainer's drills file, or a copy
    of data's practice files). settings: lines added to the settings file."""
    folder, script = PROGRAMS[prog]
    d = tempfile.mkdtemp(prefix="selftest-%s-" % prog)
    shutil.copy(os.path.join(HERE, folder, script), d)
    if prog == "trainer":
        if data:
            for f in os.listdir(data):
                if f.startswith("fretboard_") and not f.endswith(".py") and ".unreadable-" not in f:
                    shutil.copy(os.path.join(data, f), d)
        elif os.path.exists(os.path.join(HERE, folder, "fretboard_drills.txt")):
            shutil.copy(os.path.join(HERE, folder, "fretboard_drills.txt"), d)
    if settings:
        name = {"trainer": "fretboard_settings.txt", "nmg": "neck_map_generator_settings.txt",
                "metronome": "metronome_settings.txt", "rkg": "random_key_generator_settings.txt"}[prog]
        with open(os.path.join(d, name), "a", encoding="utf-8") as fh:
            fh.write("\n" + settings + "\n")
    return d, os.path.join(d, script)


def load(path, name="prog"):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


class KeysRanOut(BaseException):
    """The scripted keys are used up: the session got to the end of its script."""


class Null(io.TextIOBase):
    def write(self, s):
        return len(s)

    def flush(self):
        pass

    def isatty(self):
        return True


class FakeStdin(io.TextIOBase):
    def isatty(self):
        return True

    def readline(self, *a):
        raise KeysRanOut()


USED = [0]


def headless(mod, keys, width, height):
    """mod's terminal, faked: the size given, and keys from the list (then KeysRanOut)."""
    keys = iter(keys)
    T = getattr(mod, "TERM", None)
    name = getattr(T, "_name", None)             # a program's own names for keys (NMG: ENTER, ESC)

    def next_key(*_a, **_k):
        try:
            k = next(keys)
        except StopIteration:
            raise KeysRanOut()
        USED[0] += 1
        return name(k) if name and len(k) == 1 else k
    if T is not None:
        T.idle, T.tty, T.ansi = False, True, True
        T.width, T.height = (lambda: width), (lambda: height)
        T.raw_on = T.raw_off = lambda *a, **k: None
        T._get_key = next_key
    os.system = lambda *a, **k: 0                # no cls / clear (it would write to the report)
    M = getattr(mod, "METRO", None)              # no sound (on Windows it would play)
    if M is not None and hasattr(M, "sound"):
        M.sound = False
    return next_key


def fuzz(rng, pool, n):
    return [rng.choice(pool) for _ in range(n)]


TRAINER_KEYS = (["\r"] * 8 + [" "] * 6 + list("pancrseufimq+-<>gtkb;'0123456789hvlowxyd?") +
                ["\x7f", "\x1b", "UP", "DOWN", "LEFT", "RIGHT", "PGUP", "PGDN", "F12", "\t", "TAB", "DEL",
                 "k", "k", "o", "d"])   # (Dec 22: missed [k], settings [o], boxes [d], the metronome [Tab])
TRAINER_COMMANDS = ["Cmaj7", "G dorian", "Abm7b5 root 4", "C7#5 root 6", "D melodic minor", "F#m(maj7)",
                    "Bb lydian dominant", "E harmonic minor 3nps", "xyz", "Cmaj7 root 9", "today", "Am7",
                    "C major pentatonic", "Eb blues", "Gdim7 root 2"]


def child(prog, flow, seed, data):
    """One session, in its own process: build the script, run it, report."""
    rng = random.Random(seed)
    width, height = SIZES[seed % len(SIZES)]
    dev = "developer = yes\nguitars = Les Paul, Telecaster\nguitar = Les Paul" if seed % 2 else ""
    d, path = sandbox(prog, data, dev if prog == "trainer" else "")
    os.chdir(d)
    sys.argv = [path]
    keys = []
    if prog == "trainer":
        kind, _, arg = flow.partition(":")
        if kind == "drill":
            keys = list(arg) + ["\r", " ", "1", "p"] + fuzz(rng, TRAINER_KEYS, 140)
        elif kind == "study":
            keys = list(arg) + ["\r", "s"] + ["\r"] * 12 + fuzz(rng, TRAINER_KEYS, 60)
        elif kind == "screen":
            keys = [arg]
            if arg == "e":
                for c in rng.sample(TRAINER_COMMANDS, 6):
                    keys += list(c) + ["\r"] + fuzz(rng, ["UP", "DOWN", "LEFT", "RIGHT", "a", "\x7f"], 4)
            keys += fuzz(rng, TRAINER_KEYS, 80)
        elif kind == "plan":
            sys.argv = [path, "plan"]
            keys = fuzz(rng, TRAINER_KEYS + ["1", "2", "3", "4"] * 3, 120)
    elif prog == "nmg":
        pool = list("abcdefgkmnostvwxz123<>,.?[]{};'") + ["\r", " ", "\x7f", "UP", "DOWN", "LEFT", "RIGHT",
                                                          "PGUP", "PGDN"]
        cmds = ["C major", "G7", "Ab dorian", "today", "chord of the day", "over 2 5 1", "bpm 140",
                "Bb melodic minor", "F# altered", "C/E", "help", "xyz", "Dbmaj7", "B locrian", "E## major"]
        for _ in range(12):
            keys += ["\r"] + list(rng.choice(cmds)) + ["\r"] + fuzz(rng, pool, 25)
    elif prog == "metronome":
        keys = fuzz(rng, list("bt;'0123456789+-?amsvq ") + ["\r", "UP", "DOWN", "LEFT", "RIGHT", "\x7f"], 200)
    elif prog == "rkg":
        keys = fuzz(rng, list(" anrstq?0123456789+-") + ["\r", "LEFT", "RIGHT", "\x1b"], 150)
    sys.stdout, sys.stdin = Null(), FakeStdin()
    try:
        mod = load(path, "prog")
        next_key = headless(mod, keys, width, height)
        if prog == "rkg":
            mod.Keys.get = lambda self, timeout=None: next_key()
            mod.Keys.on = mod.Keys.off = lambda self: None
        if hasattr(mod, "METRO"):
            mod.METRO.play_click = lambda *a, **k: None
        runs = 0
        while True:                              # quit early ([q] on the menu)? start it again
            runs += 1
            try:
                mod.main()
            except SystemExit:
                pass
            except BaseException as e:
                if type(e).__name__ != "QuitAll":
                    raise
            if runs > 60:
                break
        result = "ok"
    except KeysRanOut:
        result = "ok"
    except BaseException as e:
        result = "".join(traceback.format_exception(type(e), e, e.__traceback__)[-6:])
    sys.stdout, sys.stdin = sys.__stdout__, sys.__stdin__
    print(json.dumps({"flow": flow, "seed": seed, "size": [width, height], "result": result,
                      "keys": "%d of %d" % (USED[0], len(keys))}))
    shutil.rmtree(d, ignore_errors=True)


USED_BY = []          # (program, flow, seed, "keys used of keys"): --verbose shows them


def run_children(prog, flows, data, jobs=6, timeout=240):
    """Each (flow, seed) in its own process, a few at a time. Returns the failures."""
    fails, running, todo = [], [], list(flows)
    while todo or running:
        while todo and len(running) < jobs:
            flow, seed = todo.pop(0)
            args = [sys.executable, os.path.abspath(__file__), "--child", prog, flow, str(seed)]
            if data:
                args += ["--data", data]
            running.append((flow, seed, time.time(), subprocess.Popen(
                args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)))
        for item in list(running):
            flow, seed, t0, p = item
            if p.poll() is None and time.time() - t0 < timeout:
                continue
            running.remove(item)
            if p.poll() is None:
                p.kill()
                fails.append("%s %s (seed %d): still running after %ds" % (prog, flow, seed, timeout))
                continue
            out, err = p.communicate()
            line = (out.strip().splitlines() or [""])[-1]
            try:
                got = json.loads(line)
                res = got["result"]
                USED_BY.append((prog, flow, seed, got.get("keys")))
            except ValueError:
                res = (err or out)[-1500:]
            if res != "ok":
                fails.append("%s %s (seed %d):\n%s" % (prog, flow, seed, res))
        time.sleep(0.05)
    return fails


# ---------------------------------------------------------------------------------------
# The checks

CHECKS = []


def check(name, quick=True):
    def wrap(fn):
        CHECKS.append((name, quick, fn))
        return fn
    return wrap


def trainer(data=None, settings=""):
    d, path = sandbox("trainer", data, settings)
    os.chdir(d)
    ft = load(path, "ft_%d" % len(sys.modules))
    ft.load_settings()
    return ft, d


@check("trainer drills file")
def _drills(args):
    ft, d = trainer()
    bad = []
    shipped = os.path.join(d, "fretboard_drills.txt")
    if os.path.exists(shipped) and os.path.exists(os.path.join(HERE, PROGRAMS["trainer"][0], ".git")):
        with open(shipped, encoding="utf-8") as fh:  # the repo's: the same as the program's own
            if fh.read() != ft.DEFAULT_DRILLS:
                bad.append("fretboard_drills.txt isn't the same as DEFAULT_DRILLS")
    elif os.path.exists(shipped):                # your own (never overwritten): it still gets
        ft.migrate_saved_data()                  # the new drills and the renames
        text = ft.read_text(shipped)
        bad += ["your drills file didn't get the new drill " + a for a in ft.ADDED_DRILLS if a not in text]
    drills = ft.load_drills()
    if ft.DRILLS_ERROR[0]:
        bad.append("drills file: " + ft.DRILLS_ERROR[0])
    names = [P.name for P in drills]
    if len(names) != len(set(names)):
        bad.append("two drills with one name")
    R = ft.RENAMED_DRILLS
    if set(R.values()) & set(R):
        bad.append("a rename's new name is also an old name: %s" % sorted(set(R.values()) & set(R)))
    for new in set(R.values()):
        if new not in names:
            bad.append("a rename points at a drill that isn't there: " + new)
    for a in ft.ADDED_DRILLS:
        if "[%s]" % a not in ft.DEFAULT_DRILLS:
            bad.append("ADDED_DRILLS names a drill that isn't there: " + a)
    return bad


def all_cards(ft, seed=3):
    """(drill name, spec) for every card of every drill and every choice."""
    for P in ft.load_drills():
        for pick in (P.choices() or [None]):
            V = P.variant(pick) if pick else P
            gen = ft.GENERATORS.get(V.get("type"))
            if gen is None:
                continue
            for spec, _ in gen(random.Random(seed), V, {"lo": 5, "span": 4}):
                yield V.name, spec


@check("trainer every card builds and shows only its notes", quick=False)
def _cards(args):
    ft, _ = trainer(args.data)
    bad, n = [], 0
    combos = [dict(labels="degrees", whole_neck=False, whole_neck_boxes=False, cross_train=False,
                   rear_pattern=False, sevenths=False, blue_notes=False),
              dict(labels="notes", whole_neck=True, whole_neck_boxes=True, cross_train=True,
                   rear_pattern=True, sevenths=True, blue_notes=True)]
    for name, spec in all_cards(ft):
        for i, combo in enumerate(combos):
            ft.SETTINGS.update(combo)
            try:
                c = ft.build_card(spec)
            except Exception:
                bad.append("%s %s: %s" % (name, spec, traceback.format_exc().splitlines()[-1]))
                continue
            n += 1
            if i or not c.neck_tones:
                continue
            pcs = {note.pc for _, note in c.neck_tones}
            for d in c.diagrams or []:
                for (s, f), m in d.marks.items():
                    if m.get("xt") or m.get("style") in ("dim", "scale", "neck"):
                        continue
                    if (ft.OPEN_MIDI[s] + f) % 12 not in pcs:
                        bad.append("%s %s: string %d fret %d isn't the card's note" % (name, spec, s, f))
                        break
    if n < 1000:
        bad.append("only %d cards built" % n)
    return bad[:20]


@check("trainer arpeggio shapes")
def _shapes(args):
    ft, _ = trainer()
    bad = []
    for q in sorted(set(ft.QUALITY_NAMES)):
        for rs in (6, 5, 4, 3, 2):
            for pc in range(12):
                root = ft.root_for(pc, q)
                tones = ft.chord_notes(root, q)
                d, r, st = ft.arp_shape(rs, root, tones)
                pcs = {n.pc for _, n in tones}
                have = {(ft.OPEN_MIDI[s] + f) % 12 for (s, f) in d.marks}
                what = "%s%s from string %d" % (root, q, rs)
                if pcs - have:
                    bad.append(what + ": missing chord tones")
                if have - pcs:
                    bad.append(what + ": a note that isn't a chord tone")
                if not any(s == rs and (ft.OPEN_MIDI[s] + f) % 12 == root.pc for (s, f) in d.marks):
                    bad.append(what + ": no root on its string")
                # the forward position: the root's fret and 4 up (a dim7 the fret behind too, two
                # notes a string; from the 2nd string too when that fret has a chord tone)
                behind = any((ft.OPEN_MIDI[s] + r - 1) % 12 in pcs for s in ft.STRINGS)
                # from the 6th, a major 3rd: the fret behind too (the 3rd on the 5th string);
                # from any string, a major 7th (Dec 23): the 7th right behind the root
                third = (root.pc + 4) % 12 in pcs
                maj7 = (root.pc + 11) % 12 in pcs
                lo = r - 1 if q == "dim7" or maj7 or (rs == 2 and behind) or (rs == 6 and third) else r
                if maj7 and (rs, r - 1) not in d.marks:
                    bad.append(what + ": no 7th right behind the root")
                if (d.lo, d.hi) != (lo, r + 4):
                    bad.append(what + ": frets %d-%d, not %d-%d" % (d.lo, d.hi, lo, r + 4))
                if q == "dim7" and any(sum(1 for (s, f) in d.marks if s == x) != 2 for x in ft.STRINGS):
                    bad.append(what + ": a string without its two notes")
                # the whole arpeggio from its lowest note to its highest, no chord tone skipped
                pitches = sorted(ft.OPEN_MIDI[s] + f for (s, f) in d.marks)
                for m in range(pitches[0], pitches[-1] + 1):
                    if m % 12 in pcs and m not in pitches:
                        bad.append(what + ": skips a chord tone")
                        break
    # the forward and rear positions (Dec 20): F#7 from the 4th string is frets 4-8, rear
    # 0-4; Fmaj7 2-7 (Dec 23: its 7th, E, behind the root), its rear with the open E, A, E
    ft.SETTINGS["rear_pattern"] = True
    for name, root, q, fwd, rear in (("Fmaj7", "F", "maj7", (2, 7), 0), ("F#7", "F#", "7", (4, 8), 0)):
        c = ft.card_arp({"root": root, "q": q, "rs": 4})
        d = min(c.diagrams, key=lambda x: x.lo)
        if d.zone != fwd or d.lo != rear:
            bad.append("%s from string 4: shape %s, rear from fret %s (want %s, rear from %d)" % (name, d.zone, d.lo, fwd, rear))
    # Gdim7 from the 3rd string (Dec 20): frets 11-16, and its open copy 0-4
    c = ft.card_arp({"root": "G", "q": "dim7", "rs": 3})
    got = sorted((x.zone or (x.lo, x.hi)) for x in c.diagrams)
    if (11, 16) not in got:
        bad.append("Gdim7 from string 3: %s (want frets 11-16)" % got)
    # from the 6th string (Dec 22): Gmaj7 frets 2-7, the 7th (F#) at 2 on both E strings;
    # F7 frets 0-5, the 3rd on the open A; Gm7 stays 3-7
    for root, q, want, spots in (("G", "maj7", (2, 7), ((6, 2), (1, 2), (5, 2))), ("F", "7", (0, 5), ((5, 0),)),
                                 ("G", "m7", (3, 7), ())):
        width = ft.TERM.width
        ft.TERM.width = lambda: 160                   # room for both octaves (F7's 0-5 beside 12-17)
        c = ft.card_arp({"root": root, "q": q, "rs": 6})
        ft.TERM.width = width
        d = min(c.diagrams, key=lambda x: x.lo)
        if (d.zone or (d.lo, d.hi)) != want or any(sp not in d.marks for sp in spots):
            bad.append("%s%s from string 6: %s (want frets %d-%d)" % (root, q, d.zone or (d.lo, d.hi), want[0], want[1]))
    # Gmaj7 from the 2nd string (Dec 21): frets 7-12, with the 3rd (B) on both E strings at 7;
    # Gm7b5 has nothing at 7, so it stays 8-12
    for q, want, spots in (("maj7", (7, 12), ((1, 7), (6, 7), (2, 7), (3, 7))), ("m7b5", (8, 12), ())):
        c = ft.card_arp({"root": "G", "q": q, "rs": 2})
        d = min(c.diagrams, key=lambda x: x.lo)
        if (d.zone or (d.lo, d.hi)) != want or any(sp not in d.marks for sp in spots):
            bad.append("G%s from string 2: %s (want frets %d-%d)" % (q, d.zone or (d.lo, d.hi), want[0], want[1]))
    c = ft.card_arp({"root": "F", "q": "maj7", "rs": 4})
    d = min(c.diagrams, key=lambda x: x.lo)
    for spot in ((1, 0), (6, 0), (5, 0)):           # the open high e (E), low E (E) and A (A)
        if spot not in d.marks or not d.marks[spot].get("rear"):
            bad.append("Fmaj7 from string 4: no rear note at string %d, fret %d" % spot)
    return bad[:20]


@check("trainer every position holds its whole run")
def _runs(args):
    """Each shape's notes, played in order, need no fret outside its position: normal and
    rear, modes and arpeggios. A mode's rear (root under the pinky, frets r-3 to r) takes
    the fret behind only when it misses a note without it (Dec 21: Db Ionian from the 6th
    string, root at 9, needs fret 5 for the C on the 3rd string)."""
    ft, _ = trainer()
    ft.SETTINGS["rear_pattern"] = True
    bad = []
    sharps = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    for fam in ft.FAMILY:
        for n, mode in enumerate(ft.FAMILY_MODES[fam], 1):
            for rs in (6, 5, 4, 3, 2, 1):
                root = sharps[(ft.OPEN_MIDI[rs] + 7) % 12]          # root at fret 7: no nut
                c = ft.card_scale({"key": root, "family": fam, "mode": n, "rel": "on", "rs": rs})
                d = c.diagrams[0]
                r = ft.fret_of(rs, ft.parse_note(root).pc, 2)
                tones = ft.scale_notes(ft.parse_note(root), ft.rotate(ft.FAMILY[fam], n - 1))
                where = "%s %s from string %d" % (root, mode, rs)
                if ft.run_gaps(tones, d.zone[0], d.zone[1]):
                    bad.append("%s: its position misses a note of the run" % where)
                if ft.run_gaps(tones, d.lo, r):
                    bad.append("%s: its rear (frets %d-%d) misses a note of the run" % (where, d.lo, r))
                if d.lo < r - 3 and not ft.run_gaps(tones, r - 3, r):
                    bad.append("%s: its rear has a fret it doesn't need (%d)" % (where, d.lo))
    for q in ("maj7", "7", "m7", "m7b5", "dim7", "mMaj7", "maj7#5", "7#5"):
        for rs in (6, 5, 4, 3, 2):
            root = ft.parse_note(sharps[(ft.OPEN_MIDI[rs] + 7) % 12])
            tones = ft.chord_notes(root, q)
            d, r, _ = ft.arp_shape(rs, root, tones)
            for what, lo, hi in (("shape", d.lo, d.hi), ("rear", r - 4, r)):
                if ft.run_gaps(tones, lo, hi):
                    bad.append("%s%s from string %d: its %s (frets %d-%d) misses a note" % (root, q, rs, what, lo, hi))
    if not bad:
        c = ft.card_scale({"key": "Db", "family": "major", "mode": 1, "rel": "from", "rs": 6})
        if c.diagrams[0].lo != 5 or (3, 5) not in c.diagrams[0].marks:
            bad.append("Db Ionian from the 6th string: rear from fret %d (want 5, with C on the 3rd)" % c.diagrams[0].lo)
    return bad


@check("trainer positions show both octaves")
def _position_octave(args):
    """A card in a position shows the same position 12 frets up (or down) beside it when
    the window has room: drill 4's A minor pentatonic at the 5th fret is box 1, frets 5-8
    and 17-20, the same notes; G# minor there is boxes 1 and 2 in one, frets 4-9, and
    16-21: two fragments, never four (Dec 21)."""
    ft, _ = trainer()
    bad = []
    ft.TERM.width = lambda: 160
    c = ft.build_card({"t": "pent", "key": "G#", "lo": 5, "span": 4, "ss": 6, "scale": "minor pentatonic"})
    got = [(d.lo, d.hi) for d in c.diagrams]
    if got != [(4, 9), (16, 21)]:
        bad.append("G# minor pentatonic at the 5th fret: %s (want frets 4-9 and 16-21)" % got)
    c = ft.build_card({"t": "pent", "key": "A", "lo": 5, "span": 4, "ss": 6, "scale": "minor pentatonic"})
    got = [(d.lo, d.hi) for d in c.diagrams]
    if got != [(5, 8), (17, 20)]:
        bad.append("A minor pentatonic at the 5th fret: %s (want frets 5-8 and 17-20)" % got)
    else:
        a, b = c.diagrams
        if sorted((s, f + 12) for (s, f) in a.marks) != sorted(b.marks):
            bad.append("the copy 12 frets up isn't the same notes")
    ft.TERM.width = lambda: 60
    c = ft.build_card({"t": "pent", "key": "A", "lo": 5, "span": 4, "ss": 6, "scale": "minor pentatonic"})
    if len(c.diagrams) != 1:
        bad.append("a 60-column window still shows both")
    return bad


@check("trainer drill 4 shows the 5 pentatonic boxes, nothing added")
def _pent_boxes(args):
    """Drill 4's cards are the standard minor pentatonic boxes (Dec 21), only their own
    frets: every box inside the position and its one-fret stretch either side (the 5th
    fret: 4-9), one box, or two together in one fragment where two fit (G# minor at the
    5th: boxes 1 and 2, frets 4-9). A minor at 5, 7, 9, 12 and 14 is boxes 1 to 5, as in
    the chart."""
    ft, _ = trainer()
    bad = []
    ft.TERM.width = lambda: 60                        # no octave copies
    top = ft.SETTINGS["max_fret"]
    names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    for kind in ("minor", "major"):
        for pc in range(12):
            key = names[pc]
            minor_pc = pc if kind == "minor" else (pc + 9) % 12
            r = (minor_pc - ft.OPEN_MIDI[6]) % 12
            shapes = [set((s, f + r + 12 * k) for s, pair in box.items() for f in pair)
                      for box in ft.PENT_BOXES for k in range(-1, 3)]
            for lo in range(0, top - 3):
                fits = [sh for sh in shapes if lo - 1 <= min(f for _, f in sh) and max(f for _, f in sh) <= lo + 4
                        and min(f for _, f in sh) >= 0 and max(f for _, f in sh) <= top]
                for ss in (6, 3, 1):
                    c = ft.card_pent({"key": key, "lo": lo, "span": 4, "ss": ss, "scale": kind + " pentatonic"})
                    where = "%s %s pentatonic at %d from string %d" % (key, kind, lo, ss)
                    if len(c.diagrams) != 1:
                        bad.append("%s: %d fragments (want one)" % (where, len(c.diagrams)))
                        continue
                    got = set(c.diagrams[0].marks)
                    if fits and got != set().union(*fits):
                        bad.append("%s: notes %s, want the boxes in frets %d-%d together: %s" % (
                            where, sorted(got), lo - 1, lo + 4,
                            [(min(f for _, f in g), max(f for _, f in g)) for g in fits]))
                    if not fits and got not in shapes:
                        bad.append("%s: where no box fits, not the closest box: %s" % (where, sorted(got)))
                    for d in c.diagrams:
                        spots = sorted(d.marks)
                        if (d.lo, d.hi) != (min(f for _, f in spots), max(f for _, f in spots)):
                            bad.append("%s: frets %d-%d, more than the box's" % (where, d.lo, d.hi))
                        low = min(f for s, f in spots if s == ss)
                        if not d.marks[(ss, low)].get("start"):
                            bad.append("%s: the start isn't the lowest note on that string" % where)
                    if 1 <= lo <= top - 5 and not fits:
                        bad.append("%s: no box fits frets %d-%d" % (where, lo - 1, lo + 4))
                if bad:
                    return bad[:8]
    chart = {5: (5, 8), 7: (7, 10), 9: (9, 13), 12: (12, 15), 14: (14, 17)}
    for i, (lo, frets) in enumerate(sorted(chart.items()), 1):
        boxes = ft.pent_boxes(ft.parse_note("A"), "minor pentatonic", lo, lo + 3)
        got = [(n, (min(a for a, _ in b.values()), max(x for _, x in b.values()))) for n, b in boxes]
        if got != [(i, frets)]:
            bad.append("A minor at %d: %s (want box %d, frets %s)" % (lo, got, i, frets))
    got = [(n, min(a for a, _ in b.values())) for n, b in ft.pent_boxes(ft.parse_note("G#"), "minor pentatonic", 5, 8)]
    if got != [(1, 4), (2, 6)]:
        bad.append("G# minor at 5: %s (want box 1 from 4 and box 2 from 6)" % got)
    ft.SETTINGS["blue_notes"] = True                  # [u]: the blue note inside the box's frets
    c = ft.card_pent({"key": "A", "lo": 5, "span": 4, "ss": 6, "scale": "minor pentatonic"})
    blue = sorted(sp for sp, m in c.diagrams[0].marks.items() if m["deg"] == "b5")
    if blue != [(3, 8), (5, 6)]:
        bad.append("A minor at 5 with blue notes: Eb at %s (want the A string's 6th fret and the G string's 8th)" % blue)
    return bad


@check("trainer theory: keys, scales, diatonic chords, plan tables and rounds")
def _theory(args):
    ft, _ = trainer()
    bad = []
    expect = {"major": ["maj7", "m7", "m7", "maj7", "7", "m7", "m7b5"],
              "harmonic_minor": ["mMaj7", "m7b5", "maj7#5", "m7", "7", "maj7", "dim7"],
              "melodic_minor": ["mMaj7", "m7", "maj7#5", "7", "7", "m7b5", "m7b5"]}
    for fam, exp in expect.items():
        for pc in range(12):
            key = ft.key_note(pc, fam)
            got = [ft.diatonic(key, ft.FAMILY[fam], i, True)[1] for i in range(7)]
            if got != exp:
                bad.append("%s %s: %s" % (key, fam, got))
            notes = [str(ft.diatonic(key, ft.FAMILY[fam], i, True)[0]) for i in range(7)]
            if len({n[0] for n in notes}) != 7:
                bad.append("%s %s spelled with a letter twice: %s" % (key, fam, notes))
    sig = {"C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5, "F#": 6, "C#": 7,
           "F": -1, "Bb": -2, "Eb": -3, "Ab": -4, "Db": -5, "Gb": -6, "Cb": -7}
    for k, n in sig.items():
        sc = [str(ft.diatonic(ft.parse_note(k), ft.MAJOR, i, True)[0]) for i in range(7)]
        if sum(x.count("#") for x in sc) - sum(x[1:].count("b") for x in sc) != n:
            bad.append("%s major's key signature" % k)
    tables = {"natural_minor": (ft.SCALES["aeolian"], ft.plan_natural_minor_scales),
              "harmonic_minor": (ft.FAMILY["harmonic_minor"], ft.plan_harmonic_minor_scales),
              "melodic_minor": (ft.FAMILY["melodic_minor"], ft.plan_melodic_minor_scales),
              "major": (ft.MAJOR, ft.plan_major_scales)}
    for mode, (toks, scales) in tables.items():
        for k, sc in scales.items():
            if mode == "major" and k in ("G#", "D#"):      # spelled as Ab and Eb on purpose
                continue
            comp = [str(ft.diatonic(ft.parse_note(k), toks, i, True)[0]) for i in range(7)]
            if comp != sc:
                bad.append("plan %s %s: %s, should be %s" % (mode, k, sc, comp))
    for mode, toks in (("natural_minor", ft.SCALES["aeolian"]), ("harmonic_minor", ft.HARMONIC_MINOR),
                       ("melodic_minor", ft.MELODIC_MINOR), ("major", ft.MAJOR)):   # the plan's chord
        for kind, sev in (("triads", False), ("sevenths", True)):                   # numbers: diatonic's
            table = getattr(ft, "plan_%s_%s" % (mode, kind))
            for i, entry in enumerate(table):
                got = ft.plan_chord_parts(entry)[0].strip("\u00b0+")
                want = ft.diatonic(ft.parse_note("A"), toks, i, sev)[2].strip("+")
                if got != want:
                    bad.append("plan %s %s: %s, diatonic says %s" % (mode, kind, got, want))
    import datetime
    start = getattr(ft, "DAILY_ROUNDS_START", datetime.date(2026, 11, 28))
    days = [ft.today_plan(start + datetime.timedelta(days=n)) for n in range(576)]
    pairs = set((str(t["minor"]), t["position"]) for t in days[:144])
    if len(pairs) != 144:
        bad.append("plan: %d key and position pairs in 144 days, should be all 144" % len(pairs))
    trios = set((str(t["minor"]), t["position"], t["strings"]) for t in days)
    if len(trios) != 576:
        bad.append("plan: %d key, position and strings in 576 days, should be all 576" % len(trios))
    for n in range(12):
        t = ft.today_plan(datetime.date(2026, 11, 25) + datetime.timedelta(days=n))
        c = ft.chord_of_the_day(t)
        groups = ft.day_chord_groups(t, c)
        if groups[0][2][0] != "natural" or not 2 <= len(groups) <= 3:
            bad.append("chord of the day %s: %s" % (t["date"], groups))
    return bad


@check("trainer Mix and Review cards, Keys drills always mixed")
def _sessions(args):
    ft, _ = trainer(args.data)
    bad = []
    items = [(spec, "x", name) for name, spec in list(all_cards(ft))[:400]]
    try:
        ft.drill_sevenths(items)
        ft.drill_sevenths([(s, h) for s, h, _ in items])
    except Exception:
        bad.append("drill_sevenths: " + traceback.format_exc().splitlines()[-1])
    try:
        for _, spec, drill, why in ft.weak_items(10 ** 6):
            ft.build_card(json.loads(spec))
    except Exception:
        bad.append("Review's cards: " + traceback.format_exc().splitlines()[-1])
    dealt = {}                                   # Review: each card counts in its own drill
    real_run, ft.run_session = ft.run_session, lambda title, its, **kw: dealt.update(items=its)
    ft.TERM.tty, stdout, ft.any_key = False, sys.stdout, lambda *a, **k: None   # (no weak spots yet)
    try:
        sys.stdout = io.StringIO()
        ft.review()
    finally:
        sys.stdout, ft.run_session = stdout, real_run
    if any(len(it) < 3 or it[2] == "Review" for it in dealt.get("items", [])):
        bad.append("Review logs a card under Review, not its own drill")
    for P in ft.load_drills():                   # Keys drills 1 and 2: never in order
        if P.get("type") in ft.KEYS_IN_ORDER:
            for pick in (P.choices() or [None]):
                V = P.variant(pick) if pick else P
                cards = ft.GENERATORS[V.get("type")](random.Random(1), V, {"lo": 5, "span": 4})
                if "off" in ft.shuffle_choices(V.get("type"), cards):
                    bad.append("%s can be put in order (shuffle off)" % V.name)
    return bad


@check("trainer daily backup")
def _backup(args):
    import datetime
    import zipfile
    ft, d = trainer(args.data)
    bad = []
    day = datetime.date(2026, 9, 1)
    ft.daily_backup(day)
    first = os.path.join(ft.BACKUP_DIR, "fretboard_backup_2026-09-01.zip")
    if not os.path.exists(first):
        return ["no backup made: %s" % ft.BACKUP_PROBLEM]
    with zipfile.ZipFile(first) as z:
        for path in ft.backup_files():
            with open(path, "rb") as fh:
                if z.read(os.path.basename(path)) != fh.read():
                    bad.append("the backup's %s isn't the file" % os.path.basename(path))
    copy = os.path.join(d, "copies")
    ft.SETTINGS["backup_folder"] = copy
    for n in range(1, 100):
        ft.daily_backup(day + datetime.timedelta(days=n))
    for folder, sept in ((ft.BACKUP_DIR, "09-01"), (copy, "09-02")):    # 100 days: the last 14,
        names = sorted(os.listdir(folder))                                # and each month's first
        want = ["fretboard_backup_2026-%s.zip" % x for x in [sept, "10-01", "11-01"] +
                ["11-%d" % n for n in range(26, 31)] + ["12-0%d" % n for n in range(1, 10)]]
        if names != want:
            bad.append("%s keeps %s" % (os.path.basename(folder), names))
    with open(os.path.join(d, "in_the_way"), "w") as fh:
        fh.write("x")
    ft.SETTINGS["backup_folder"] = os.path.join(d, "in_the_way", "sub")
    ft.daily_backup(day + datetime.timedelta(days=100))
    if not ft.BACKUP_PROBLEM:
        bad.append("a backup folder that can't be made said nothing")
    return bad


@check("trainer averages and progress")
def _progress(args):
    """Stats' averages, streaks and sittings on a made-up history, then Stats, Progress and
    the Logbook drawn at three sizes: nothing too wide, nothing that breaks."""
    ft, d = trainer()
    bad = []
    today = __import__("datetime").date.today()
    day = lambda n: (today - __import__("datetime").timedelta(days=n)).isoformat()
    rows = []

    def cards(n_days_ago, start, count, secs, drill="Arpeggios L1 - The Arpeggio Shapes"):
        h, m = start
        for i in range(count):
            t = m * 60 + h * 3600 + (i + 1) * secs
            rows.append({"when": "%s %02d:%02d:%02d" % (day(n_days_ago), t // 3600, t % 3600 // 60, t % 60),
                         "drill": drill, "card": "Cmaj7, root on 6th string", "result": "ok" if i % 4 else "missed",
                         "seconds": str(secs), "early": "0", "card_seconds": "",
                         "spec": json.dumps({"t": "arp", "root": "C", "q": "maj7", "rs": 6}), "shuffle": "all"})
    cards(4, (9, 0), 1, 180)          # 3 min: not a practice day
    cards(3, (10, 0), 60, 60)         # 60 min, one sitting
    cards(1, (19, 0), 30, 60)         # 30 min, then 10 min after a break: two sittings
    cards(1, (21, 0), 10, 60)
    cards(0, (8, 0), 10, 60)          # 10 min today
    with open(os.path.join(d, "fretboard_history.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, ["when", "drill", "card", "result", "seconds", "early", "spec", "card_seconds", "shuffle"])
        w.writeheader()
        w.writerows(rows)
    ft.HISTORY_CACHE.clear()
    hist = ft.read_history()
    by_day = ft.day_seconds(hist)
    n, prac, every = ft.time_averages(by_day, day(4), day(0))
    if (n, round(prac), round(every)) != (3, 2200, 1356):
        bad.append("averages: %s practice days, %s a practice day, %s every day (want 3, 2200, 1356 s)"
                   % (n, prac and round(prac), every and round(every)))
    if ft.streaks(by_day, day(0))[:2] != (2, 2):
        bad.append("streaks: %s (want 2 now, 2 longest)" % (ft.streaks(by_day, day(0))[:2],))
    # a new longest day: longer than every day before it, in whole minutes, with one to beat
    if ft.longest_before(by_day, day(0)) != (3600.0, day(3)) or ft.longest_yet(by_day, day(0)):
        bad.append("longest day: %s, %s (want 3600 s on %s, and today isn't one)"
                   % (ft.longest_before(by_day, day(0)), ft.longest_yet(by_day, day(0)), day(3)))
    for secs, want in ((3661, True), (3629, False)):        # 61 min beats 60; 60 min ties it
        if ft.longest_yet(dict(by_day, **{day(0): secs}), day(0)) != want:
            bad.append("longest day with today at %d s: want %s" % (secs, want))
    if ft.longest_yet({day(0): 5000}, day(0)):
        bad.append("longest day on the first day: there's nothing to beat yet")
    sits = [round(s) for _, s in ft.sittings(hist)]
    if sits != [180, 3600, 1800, 600, 600]:
        bad.append("sittings: %s (want 180, 3600, 1800, 600, 600 s)" % sits)
    out = sys.stdout
    try:
        for w, h in ((80, 24), (100, 30), (140, 45)):
            shown = []
            ft.show_pages = lambda lines, back=False, also="", keep=0, start=0: shown.extend(lines)
            headless(ft, ["q"], w, h)
            sys.stdout = io.StringIO()
            ft.stats_page(hist)
            ft.progress_page(hist)
            ft.logbook_screen(hist)
            text = "\n".join(shown) + "\n" + sys.stdout.getvalue()
            sys.stdout = out
            for line in text.split("\n"):
                plain = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", line)
                if len(plain.rstrip()) > w - 1:
                    bad.append("%dx%d: %d wide: %s" % (w, h, len(plain.rstrip()), plain.strip()[:60]))
            for want in ("A practice day", "Every day", "Time a day", "Habits", "Rank, day by day",
                         "Where the time goes", "Keys and roots"):
                if want not in text:
                    bad.append("%dx%d: no \"%s\"" % (w, h, want))
    except (Exception, KeysRanOut):
        sys.stdout = out
        bad.append(traceback.format_exc()[-600:])
    finally:
        sys.stdout = out
    return bad[:20]


@check("trainer missed cards come back inside their round")
def _comes_back(args):
    """A missed card comes back 4 to 7 cards on, never past the end of its round (its
    string, in a drill going string by string); missed again or skipped on its way back
    with none of its round left, it waits for next time."""
    ft, d = trainer()
    bad = []
    for _ in range(200):
        at = ft.comes_back_at(10, 6, 2, False, True)              # missed, 2 left in its round
        if not 11 <= at <= 13:
            bad.append("missed with 2 left: back at %s (want 11 to 13)" % at)
            break
    if ft.comes_back_at(10, 6, 0, False, True) != 11:             # the round's last card
        bad.append("missed on the round's last card: not right after it")
    if ft.comes_back_at(10, 6, 0, True, True) is not None:        # missed again, round over
        bad.append("missed again with the round over: should wait for next time")
    if ft.comes_back_at(10, 6, 0, True, False) is not None:       # skipped on its way back
        bad.append("skipped on its way back with the round over: came back in the next round")
    if not 14 <= ft.comes_back_at(10, None, 0, True, False) <= 17:  # no rounds: 4 to 7 on
        bad.append("no rounds: not 4 to 7 cards on")
    return bad


@check("trainer guitar picked for you")
def _guitar_pick(args):
    """[a] (developer mode): the guitar played least over the last 14 days, the one you're
    on included, a tie to the one played longest ago. Nothing random, so pressing [a]
    over and over gives the same guitar: it can't be cycled to the one you wanted."""
    ft, d = trainer(settings="developer = yes\nguitars = A, B, C, D, E\nguitar = A")
    bad = []
    today = __import__("datetime").date.today()
    day = lambda n: (today - __import__("datetime").timedelta(days=n)).isoformat()
    # the last 14 days: A 600 s, B 900, C 300, D and E none (D's time is older, E has none)
    log = {"A": {day(0): 600}, "B": {day(1): 900, day(30): 99999}, "C": {day(2): 300}, "D": {day(20): 5000}}
    ft.save_json(ft.GUITAR_LOG_FILE, log)
    seq = []
    for _ in range(5):                           # [a] five times, the way the start screen does
        g = ft.guitar_for_me()
        ft.set_guitar(g)
        seq.append(g)
    if seq != ["E"] * 5:
        bad.append("[a] five times from A: %s (want E every time: no time, never played)" % ", ".join(map(str, seq)))
    log["E"] = {day(0): 400}                     # E played 400 s today: now D (none lately)
    ft.save_json(ft.GUITAR_LOG_FILE, log)
    if ft.guitar_for_me() != "D":
        bad.append("after playing E: %s (want D)" % ft.guitar_for_me())
    log["D"][day(0)] = 100                       # D 100 s: still the least, and it's the one you're on
    ft.save_json(ft.GUITAR_LOG_FILE, log)
    ft.set_guitar("D")
    if ft.guitar_for_me() != "D":
        bad.append("on D, the least played: %s (want D, staying put)" % ft.guitar_for_me())
    return bad


@check("trainer tempo and each guitar's drills")
def _tempo_guitar(args):
    """The history keeps the metronome's tempo (0 for off) and, in developer mode, the
    guitar. Progress's Tempo counts by time, from the first row that has a tempo; a
    guitar's drills come from its column, and before it was kept, from days the Guitar
    Log has that one guitar on."""
    ft, d = trainer(settings="developer = yes\nguitars = A, B\nguitar = A")
    bad = []
    hist = os.path.join(d, "fretboard_history.csv")
    with open(hist, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, ["when", "drill", "card", "result", "seconds", "early", "spec", "card_seconds", "shuffle"])
        w.writeheader()
        for i in range(3):                     # Dec 1: before 1.85, the Guitar Log has only B on
            w.writerow({"when": "2026-12-01 10:0%d:00" % i, "drill": "Old", "card": "x", "result": "ok",
                        "seconds": "60", "early": "0", "spec": '{"t": "arp"}', "card_seconds": "", "shuffle": ""})
    ft.save_json(ft.GUITAR_LOG_FILE, {"B": {"2026-12-01": 180}, "A": {"2026-12-02": 99}})
    ft.METRO.running = lambda: True
    ft.METRO.bpm = lambda: 90
    ft.log_card("New", "y", "ok", 30, False, {"t": "arp"}, 30)        # 60 s at 90
    ft.METRO.running = lambda: False
    ft.log_card("New", "y", "missed", 20, False, {"t": "arp"}, 0)     # 20 s, metronome off
    rows = ft.read_history()
    if [r.get("bpm") for r in rows] != ["", "", "", "90", "0"]:
        bad.append("bpm column: %s (want 3 empty, then 90 and 0)" % [r.get("bpm") for r in rows])
    if [r.get("guitar") for r in rows][3:] != ["A", "A"]:
        bad.append("guitar column: %s (want A on the new rows)" % [r.get("guitar") for r in rows])
    text = " ".join(ft.tempo_lines(rows, {}, 78))
    for want in ("75% of your time", "90 bpm", "Fastest"):
        if want not in text:
            bad.append("Tempo is missing %r: %s" % (want, text[:200]))
    gd = ft.guitar_drills(rows, ft.load_json(ft.GUITAR_LOG_FILE, {}))
    if gd != {"B": {"Old": 180.0}, "A": {"New": 80.0}}:
        bad.append("each guitar's drills: %s (want B Old 180, A New 80)" % gd)
    return bad


@check("trainer set up for the next rank")
def _rank_setup(args):
    """[r] on the start screen: rank 5 sets shuffle on; rank 6 also think time at
    instant_seconds (in beats, as many as fit at the drill's tempo); [r] again puts the
    drill's own timers back, or none if it had none."""
    ft, d = trainer()
    bad = []
    if ft.rank_setup({}, 4) is not None:
        bad.append("rank 4 offers a setup (the next rank only asks for a percent)")
    e = {"timers": {"card_timing": "seconds", "think_seconds": 8}}
    s = ft.rank_setup(e, 6)
    if not s or s[0]["think_seconds"] != ft.SETTINGS["instant_seconds"] or s[1] != ["shuffle on", "think %ds" % ft.SETTINGS["instant_seconds"]]:
        bad.append("rank 6, think 8s: %s" % (s,))
    if ft.rank_setup(e, 5, first="all") is not None:
        bad.append("rank 5 in a drill that starts in shuffle all still offers a setup")
    b = {"timers": {"card_timing": "beats", "think_beats": 8}, "metronome": {"bpm": 90}}
    s = ft.rank_setup(b, 6)
    if not s or s[0]["think_beats"] != 3:        # 2 s at 90 bpm: 3 beats
        bad.append("rank 6 in beats at 90 bpm: %s (want think 3 beats)" % (s,))
    ft.rank_try_toggle(e, 6)
    if e.get("shuffle_first") != "all" or e["timers"]["think_seconds"] != ft.SETTINGS["instant_seconds"]:
        bad.append("[r] didn't set it up: %s" % e)
    ft.rank_try_toggle(e, 6)
    if e != {"timers": {"card_timing": "seconds", "think_seconds": 8}}:
        bad.append("[r] again didn't put it back: %s" % e)
    n = {}
    ft.rank_try_toggle(n, 5)
    ft.rank_try_toggle(n, 5)
    if n:
        bad.append("a drill with no timers of its own isn't back to none: %s" % n)
    return bad


@check("trainer menu rank for a drill with versions")
def _menu_rank(args):
    """A drill you pick a version of shows a rank in the menu after you switch to a version
    with none yet (Dec 21: Key Signatures in minor had no color): the best of its
    versions', until that one has its own."""
    ft, _ = trainer()
    bad = []
    P = [x for x in ft.load_drills() if x.name.startswith("Keys L1 ")][0]
    both, minor = P.variant("both").name, P.variant("minor").name
    days = {both: {"2026-12-20": [24, 25, 0, 0, 0, 0]}}           # 96%: rank 4
    for last, want in (("minor", 4), ("both", 4), ("major", 4), (None, 4)):
        got = ft.menu_rank(P, days, {P.name: {"last_pick": last}} if last else {})
        if got != want:
            bad.append("last pick %s, both at 4: rank %s (want %s)" % (last, got, want))
    days[minor] = {"2026-12-21": [7, 10, 0, 0, 0, 0]}             # 70%: minor's own rank, 2
    got = ft.menu_rank(P, days, {P.name: {"last_pick": "minor"}})
    if got != 2:
        bad.append("minor at 2, both at 4, minor last: rank %s (want 2)" % got)
    if ft.menu_rank(P, {}, {P.name: {"last_pick": "minor"}}) is not None:
        bad.append("no rank anywhere, but the menu shows one")
    return bad


@check("trainer key signatures, key first")
def _ksig_key_first(args):
    """Drill 1's key first versions (Dec 22): a key, and you say its sharps or flats.
    Major or minor is 15 cards, both 30; Eb major and C minor are 3 flats."""
    ft, _ = trainer()
    bad = []
    P = [x for x in ft.load_drills() if x.name.startswith("Keys L1 ")][0]
    for pick, n in (("major key first", 15), ("minor key first", 15), ("both key first", 30), ("both", 15)):
        if pick not in P.choices():
            bad.append("no %s version" % pick)
            continue
        items = ft.gen_key_signatures(ft.random.Random(1), P.variant(pick), {})
        if len(items) != n:
            bad.append("%s: %d cards (want %d)" % (pick, len(items), n))
    plain = lambda lines: ft.ANSI_RE.sub("", " / ".join(lines))
    for spec, want_q, want_a in (({"n": 3, "acc": "b", "ask": "major", "from": "key"}, "Eb major", "3 flats:  Bb Eb Ab"),
                                 ({"n": 3, "acc": "b", "ask": "minor", "from": "key"}, "C minor", "3 flats:  Bb Eb Ab"),
                                 ({"n": 4, "acc": "#", "ask": "major", "from": "key"}, "E major", "4 sharps:  F# C# G# D#"),
                                 ({"n": 0, "acc": "#", "ask": "minor", "from": "key"}, "A minor", "No sharps or flats")):
        c = ft.card_ksig(spec)
        if want_q not in plain(c.prompt) or "how many sharps or flats" not in plain(c.prompt):
            bad.append("%s: question %r" % (want_q, plain(c.prompt)))
        if not plain(c.answer).startswith(want_a):
            bad.append("%s: answer %r (want %r first)" % (want_q, plain(c.answer)[:60], want_a))
    if ft.pick_name("both key first") != "major and minor, key first":
        bad.append("pick_name: %r" % ft.pick_name("both key first"))
    return bad


@check("trainer shuffle harmonic")
def _harmonic(args):
    """Shuffle harmonic (Dec 22): drill 16's cards, each once, in an order where each
    chord shares a key with the one before (or resolves to it: V7 to i, vii° to I),
    mostly down a 5th; offered only where each card is one chord; it counts as shuffled
    for ranks; and the words over the card say how the chord follows the last one."""
    ft, _ = trainer()
    bad = []
    P = [x for x in ft.load_drills() if x.name.startswith("Arpeggios L1 ")][0]
    items = ft.GENERATORS["arpeggio_shapes"](ft.random.Random(1), P, {})
    if "harmonic" not in ft.shuffle_choices("arpeggio_shapes", items):
        bad.append("drill 16 has no shuffle harmonic: %s" % (ft.shuffle_choices("arpeggio_shapes", items),))
    M = [x for x in ft.load_drills() if x.get("type") == "mode_from_key"][0]
    mitems = ft.GENERATORS["mode_from_key"](ft.random.Random(1), M, {})
    if "harmonic" in ft.shuffle_choices("mode_from_key", mitems):
        bad.append("a mode drill has shuffle harmonic")
    if ft.next_shuffle(("off", "mix", "all", "harmonic"), "all") != "harmonic" or \
            ft.next_shuffle(("off", "mix", "all", "harmonic"), "harmonic") != "off":
        bad.append("[s] doesn't go all, harmonic, off")
    related = moves = down5 = 0
    for seed in (1, 2, 3):
        order = ft.reorder(list(range(len(items))), items, "harmonic", None, ft.random.Random(seed))
        if sorted(order) != list(range(len(items))):
            bad.append("seed %d: not every card once" % seed)
            continue
        ch = [ft.harmony_chord(items[i][0]) for i in order]
        for a, b in zip(ch, ch[1:]):
            related += ft.harmony_related(a, b)
            down5 += (b[0] - a[0]) % 12 == 5
            moves += 1
    if moves and related < 0.98 * moves:
        bad.append("only %d of %d chords go with the one before" % (related, moves))
    if moves and down5 < 0.15 * moves:
        bad.append("down a 5th only %d of %d" % (down5, moves))
    first = ft.reorder(list(range(1, len(items))), items, "harmonic", None, ft.random.Random(4), after=0)
    if not ft.harmony_related(ft.harmony_chord(items[0][0]), ft.harmony_chord(items[first[0]][0])):
        bad.append("[s] mid-drill: the next card doesn't go with the one on screen")
    sp = lambda r, q: {"root": r, "q": q}
    for a, b, want in ((sp("D", "m7"), sp("G", "7"), "in C major: ii to V"),
                       (sp("G", "7"), sp("C", "m7"), "in C minor: V to i"),
                       (sp("B", "dim7"), sp("C", "maj7"), "in C major: vii\u00b0 to I"),
                       (sp("D", "m7b5"), sp("G", "7"), "in C harmonic minor: ii\u00f8 to V")):
        got = ft.harmony_note(a, b)[0]
        if got != want:
            bad.append("%s%s to %s%s: %r (want %r)" % (a["root"], a["q"], b["root"], b["q"], got, want))
    rows = [{"result": "ok", "drill": "X", "when": "2026-12-22 10:00:00", "shuffle": "harmonic", "seconds": "3"}]
    day = ft.drill_days(rows).get("X", {}).get("2026-12-22")
    if not day or day[3] != 1:
        bad.append("a harmonic card doesn't count as shuffled for the rank: %s" % (day,))
    return bad


@check("trainer shuffle on and off")
def _shuffle_on_off(args):
    """Dec 22: a drill with rounds always shuffles. Its [s] is off (by round: by mode,
    by string...) and on (every card mixed); a drill with no rounds is off (its own
    order) and on. A place saved in order is mixed by round now; shuffle = on in the
    drills file is all."""
    ft, _ = trainer()
    bad = []
    D = dict((x.get("type"), x) for x in ft.load_drills())
    items = ft.GENERATORS["mode_from_key"](ft.random.Random(1), D["mode_from_key"], {})
    ch = ft.shuffle_choices("mode_from_key", items)
    if ch != ("mix", "all"):
        bad.append("drill 5's shuffle settings: %s (want mix, all)" % (ch,))
    if [ft.shuffle_name("mode_from_key", c) for c in ch] != ["off", "on"]:
        bad.append("drill 5's [s] reads %s" % [ft.shuffle_name("mode_from_key", c) for c in ch])
    if ft.fit_shuffle("off", ch) != "mix":
        bad.append("a place saved in order isn't by round now")
    help_text = ft.shuffle_help("mode_from_key", "mix", ch)[1]
    if "off (now): by mode" not in help_text or "\non: " not in help_text:
        bad.append("[s] help: %r" % help_text[-160:])
    words = ft.shuffled_words("mode_from_key", "mix", items, ft.GROUP_OF["mode_from_key"], items[20][0])
    if words != ["mode 2 of 7", "shuffled"]:
        bad.append("header with shuffle off: %s (want mode 2 of 7, shuffled)" % words)
    if ft.shuffled_words("mode_from_key", "all", items, ft.GROUP_OF["mode_from_key"], items[20][0]) != ["shuffled"]:
        bad.append("header with shuffle on isn't just shuffled")
    ai = ft.GENERATORS["any_mode"](ft.random.Random(1), D["any_mode"], {"lo": 5, "span": 4})
    if [ft.shuffle_name("any_mode", c) for c in ft.shuffle_choices("any_mode", ai)] != ["off", "on"]:
        bad.append("a drill with no rounds: %s" % (ft.shuffle_choices("any_mode", ai),))
    Q = ft.Params("x", {"shuffle": "on"})
    if ft.drill_shuffle(Q) != "all":
        bad.append("shuffle = on reads as %r" % ft.drill_shuffle(Q))
    return bad


@check("trainer mode cards: the key, the mode stacked under it")
def _mode_line(args):
    """Dec 22: '  Key: Bb harmonic minor' over '  → [  ] Phrygian Dominant', the mode's
    name right under the key's (the arrow and the root's slot to its left), so both read
    in one place.
    The root is a blank that fills in with the answer (→ F  Phrygian Dominant), and the
    answer doesn't name it again. Which mode it is, (5th mode), only with the answer, its
    room kept, unless mode_number is on ([o] [n]). The Shape line stays on 3NPS answers."""
    ft, _ = trainer()
    bad = []
    plain = lambda x: ft.ANSI_RE.sub("", x)
    for typ in ("mode_from_key", "any_mode", "modes_3nps"):
        P = [x for x in ft.load_drills() if x.get("type") == typ][0]
        items = ft.GENERATORS[typ](ft.random.Random(2), P, {"lo": 5, "span": 4})
        for spec, _ in items[:40]:
            if spec.get("rel") != "from":
                continue
            c = ft.build_card(spec)
            q, a = [plain(x) for x in c.prompt], [plain(x) for x in c.prompt_revealed or []]
            keys = [i for i, x in enumerate(q) if x.startswith("Key: ")]
            arrows = [i for i, x in enumerate(q) if x.split(" ")[0] in ft.ARROW_LABELS]
            if len(keys) != 1 or arrows != [keys[0] + 1] or any(x.startswith("Play: ") for x in q):
                bad.append("%s: question %s" % (typ, q))
                break
            if "mode)" in q[arrows[0]] or "mode)" not in a[arrows[0]] or len(q[arrows[0]]) != len(a[arrows[0]]):
                bad.append("%s: the mode number: %r / %r" % (typ, q[arrows[0]], a[arrows[0]]))
                break
            if len(q) != len(a):
                bad.append("%s: question and answer lines differ: %s / %s" % (typ, q, a))
                break
            lines = [plain(x) for x in ft.prompt_lines(c.prompt)]
            kl, al = lines[keys[0]], lines[arrows[0]]
            arrow = al.split()[0]
            if kl.index(":") + 2 != al.index(arrow) + len(arrow) + 1 + 3:   # the mode's name right under
                bad.append("%s: the mode isn't under the key's name: %r / %r" % (typ, kl, al))   # the key's
                break
            ans = a[arrows[0]].split()
            if len(ans) < 3 or ans[1][0] not in "ABCDEFG" or q[arrows[0]].split()[1][0] in "ABCDEFG":
                bad.append("%s: the root isn't a blank that fills in: %r / %r" % (typ, q[arrows[0]], a[arrows[0]]))
                break
            if c.answer and plain(str(c.answer[0])).strip().startswith(ans[1] + " "):
                bad.append("%s: the answer says the mode's name again: %r" % (typ, plain(str(c.answer[0]))))
                break
            ft.SETTINGS["mode_number"] = True           # [o] [n]: the mode number on the card too
            on = [plain(x) for x in ft.build_card(spec).prompt]
            ft.SETTINGS["mode_number"] = False
            if "mode)" not in on[arrows[0]] or len(on[arrows[0]]) != len(q[arrows[0]]):
                bad.append("%s: mode_number on: %r" % (typ, on[arrows[0]]))
                break
    return bad


@check("trainer spelling drills")
def _spelling(args):
    """Dec 22: Spelling L1 (intervals both ways) and L2 (chords), the last drills before
    Review and Mix (in a row of their own under the columns, numbered last). Every note spelled by its letters (E up a minor
    6th is C), no double sharps or flats in the interval drill."""
    ft, _ = trainer()
    bad = []
    plain = lambda lines: ft.ANSI_RE.sub("", " / ".join(str(x) for x in lines))
    D = [x for x in ft.load_drills() if x.name.startswith("Spelling ")]
    if [x.get("type") for x in D] != ["spell_intervals", "spell_chords"]:
        return ["the drills file's Spelling drills: %s" % [x.name for x in D]]
    for P, sizes in ((D[0], {"both ways": 144, "which note": 144, "which interval": 144}),
                     (D[1], {"7th chords": 96, "triads": 48, "triads and 7th chords": 144})):
        for pick, n in sizes.items():
            items = ft.GENERATORS[P.get("type")](ft.random.Random(1), P.variant(pick), {})
            if len(items) != n:
                bad.append("%s (%s): %d cards, want %d" % (P.name, pick, len(items), n))
            if P.get("type") == "spell_intervals":
                for spec, _ in items:
                    t = ft.spell(ft.parse_note(spec["root"]), spec["ivl"])
                    if abs(t.acc) > 1 or abs(ft.parse_note(spec["root"]).acc) > 1:
                        bad.append("double sharp or flat: %s" % spec)
                        break
                asks = set(s["ask"] for s, _ in items)
                if asks != ({"note", "interval"} if pick == "both ways" else {pick.split()[1]}):
                    bad.append("%s: asks %s" % (pick, asks))
    for spec, q, a in (({"t": "ivl", "root": "E", "ivl": "b6", "ask": "note"}, "E up a minor 6th:  which note?", "C "),
                       ({"t": "ivl", "root": "E", "ivl": "b6", "ask": "interval"}, "E up to C:  which interval?", "minor 6th"),
                       ({"t": "ivl", "root": "E", "ivl": "#4", "ask": "note"}, "E up an augmented 4th", "A# "),
                       ({"t": "ivl", "root": "E", "ivl": "b5", "ask": "note"}, "E up a diminished 5th", "Bb "),
                       ({"t": "spell", "root": "F#", "q": "maj7"}, "F#maj7:  which notes?", "F# A# C# E#"),
                       ({"t": "spell", "root": "C", "q": "dim7"}, "Cdim7", "C Eb Gb Bbb"),
                       ({"t": "spell", "root": "C", "q": ""}, "C major:  which notes?", "C E G")):
        c = ft.build_card(spec)
        got_q, got_a = plain(c.prompt), " ".join(plain(c.answer).split())
        if q not in got_q:
            bad.append("%s: question %r" % (spec, got_q))
        if a.strip() not in got_a:
            bad.append("%s: answer %r (want %r)" % (spec, got_a[:90], a))
        if ft.needs_guitar(spec):
            bad.append("%s asks for a guitar" % spec["t"])
    listed = ft.menu_listed([x for x in ft.load_drills() if ft.drill_active(x)])
    names = [getattr(x, "name", "") for x in listed]
    r, m = listed.index(ft.REVIEW_ITEM), listed.index(ft.MIX_ITEM)
    sp = [i for i, x in enumerate(names) if x.startswith("Spelling ")]
    if (r, m) != (len(listed) - 2, len(listed) - 1) or sp != [r - 2, r - 1]:   # Review and Mix last, in
        bad.append("menu: Review %d, Mix %d, Spelling %s of %d" % (    # their own row (Dec 22)
            r + 1, m + 1, [i + 1 for i in sp], len(listed)))
    return bad


@check("trainer boards: an empty fret before a shape")
def _board_pad(args):
    """Dec 23: a shape that starts on its board's lowest fret gets one empty fret drawn
    before it (Dm7b5 from the 5th string: frets 4-9, its notes from 5), or the nut when
    it starts at the 1st fret; the shape itself doesn't change. In a window too narrow
    for both octaves side by side with it, they go without it rather than on 2 rows."""
    ft, _ = trainer()
    bad = []
    plain = lambda x: ft.ANSI_RE.sub("", x)
    width = ft.TERM.width
    try:
        ft.TERM.width = lambda: 150
        c = ft.build_card({"t": "arp", "root": "D", "q": "m7b5", "rs": 5})
        d = c.diagrams[0]
        rows = [plain(x) for x in ft.render(d)]
        if (d.lo, d.hi) != (5, 9) or rows[0].split()[:2] != ["4", "5"] or any((s, 4) in d.marks for s in range(1, 7)):
            bad.append("Dm7b5 from the 5th string: frets %d-%d, drawn from %r" % (d.lo, d.hi, rows[0].split()[:2]))
        blank = [plain(x) for x in ft.render(d, blank={"frets": True})]
        if [len(x) for x in blank] != [len(x) for x in rows]:
            bad.append("the question's board isn't the answer's size")
        at1 = ft.Diagram(1, 4)
        at1.add(6, 1, "1", ft.parse_note("F"))
        if "||" not in plain(ft.render(at1)[1]):
            bad.append("a shape from the 1st fret: no nut before it: %r" % plain(ft.render(at1)[1]))
        room = ft.Diagram(4, 9)
        room.add(6, 5, "1", ft.parse_note("A"))
        if plain(ft.render(room)[0]).split()[0] != "4":
            bad.append("a board with room before its shape got another fret: %r" % plain(ft.render(room)[0]))
        w = max(len(plain(x)) for x in ft.render(d, pad=False))
        ft.TERM.width = lambda: 2 * w + 10              # both fit side by side only without it
        if len(ft.render_rows([d, d])) != 1:
            bad.append("in a %d-column window the two octaves go on 2 rows" % ft.TERM.width())
    finally:
        ft.TERM.width = width
    return bad


@check("trainer menu spacing on any window")
def _menu_spacing(args):
    """Dec 23: the menu shares out the rows a window has to spare, most needed first: a
    row between the day and the drills, then Review further from the keys than from the
    drills (2 rows under it, 1 over), then a row between the keys and the ranks, the
    rule under the title, a row under the date. Nothing runs off the top of any window."""
    ft, _ = trainer(args.data)
    bad = []
    plain = lambda x: ft.ANSI_RE.sub("", x)
    real = (ft.TERM.tty, ft.TERM.width, ft.TERM.height, ft.TERM.redraw, ft.read_choice)
    shown = {}

    def draw(w, h):
        ft.TERM.tty, ft.TERM.width, ft.TERM.height = True, (lambda: w), (lambda: h)
        ft.TERM.redraw = lambda *a, **k: None

        def ask(prompt, *a, **k):
            print(prompt)
            raise EOFError
        ft.read_choice = ask
        out, keep = io.StringIO(), sys.stdout
        sys.stdout = out
        try:
            ft.main_menu()
        finally:
            sys.stdout = keep
        return [plain(x).rstrip() for x in out.getvalue().split("\n")][:-1]
    try:
        for w in (70, 100, 150, 220):
            for h in range(20, 61, 3):
                rows = draw(w, h)
                shown[(w, h)] = rows
                if len(rows) > h:
                    bad.append("%dx%d: %d rows, so the top runs off" % (w, h, len(rows)))
                if "GUITAR FRETBOARD TRAINER" not in rows[0] or "Choose a letter" not in rows[-1]:
                    bad.append("%dx%d: top %r, bottom %r" % (w, h, rows[0], rows[-1]))
        rows = draw(150, 35)
        day = [i for i, x in enumerate(rows) if "Chord of the Day:" in x]
        rev = [i for i, x in enumerate(rows) if x.strip() == "REVIEW"]
        keys = [i for i, x in enumerate(rows) if "[c] Daily Practice Plan" in x]
        if not day or rows[day[0] + 1] != "" or not rows[day[0] + 2].strip():
            bad.append("150x35: no row between the day and the drills: %r" % rows[:8])
        if not rev or not keys or rows[rev[0] - 1] != "" or not rows[rev[0] - 2].strip() or \
                keys[0] - rev[0] != 4 or rows[rev[0] + 2:keys[0]] != ["", ""]:
            bad.append("150x35: Review isn't 1 row under the drills and 2 over the keys: %r" %
                       rows[(rev or [20])[0] - 3:(keys or [30])[0] + 1])
        if ft.menu_gaps(2) != {"top": 1, "review": 1, "keys": 0, "rule": 0, "date": 0} or \
                set(ft.menu_gaps(99).values()) != {1} or set(ft.menu_gaps(-3).values()) != {0}:
            bad.append("menu_gaps: %s" % ft.menu_gaps(2))
    finally:
        ft.TERM.tty, ft.TERM.width, ft.TERM.height, ft.TERM.redraw, ft.read_choice = real
    return bad


@check("trainer harmonic minor: Brandon D'Eon's drills")
def _brandon(args):
    """Dec 22: 4 drills from Brandon D'Eon's harmonic minor masterclass. 3NPS (his level
    5): each key's modes along one string in neck order, the lowest with no open string
    up to the octave, or from the highest that fits the neck down; From Other Strings
    (level 6): 12 keys on the A and B strings, then 12 on the D and G; Which Mode Is Here
    (level 7): 7 positions a key; the Chain Exercise (level 8): no countdown, and its
    longest go from the history. And the intervals: a scale's steps, a chord's
    intervals from its root, the steps on each string of a 3NPS shape."""
    ft, _ = trainer()
    bad = []
    plain = lambda x: ft.ANSI_RE.sub("", str(x))
    D = dict((x.name, x) for x in ft.load_drills())
    want = ("Harmonic Minor L3 - 3NPS", "Harmonic Minor L4 - 3NPS From Other Strings",
            "Harmonic Minor L5 - Which Mode Is Here", "Harmonic Minor L6 - Chain Exercise")
    missing = [w for w in want if w not in D]
    if missing:
        return ["not in the drills file: %s" % missing]
    keep = ft.SETTINGS["max_fret"]
    try:
        for mf in (20, 21, 22, 24):
            ft.SETTINGS["max_fret"] = mf
            for fam in ("harmonic_minor", "major"):
                for pc in range(12):
                    key = ft.key_note(pc, fam)
                    tones = ft.scale_notes(key, ft.FAMILY[fam])
                    for ss in range(1, 7):
                        for down in (False, True):
                            run = ft.nps_chain(key, fam, ss, down, mf)
                            frets = [f for _, f in run]
                            if len(run) not in (7, 8) or len(set(m for m, _ in run)) != 7:
                                bad.append("%s %s from string %d %s, %d frets: %s" % (key, fam, ss, down, mf, run))
                                continue
                            if frets != sorted(frets, reverse=down) or abs(frets[-1] - frets[0]) > 12:
                                bad.append("%s %s string %d: not in neck order %s" % (key, fam, ss, frets))
                            if len(run) == 8 and (run[7][0] != run[0][0] or abs(frets[7] - frets[0]) != 12):
                                bad.append("%s %s string %d: the 8th isn't the octave %s" % (key, fam, ss, run))
                            for m, f in run:
                                placed = ft.nps_pattern(tones, ft.FAMILY[fam][m], 3, start_string=ss, down=down, start_fret=f)
                                fs = [x[1] for x in placed]
                                if min(fs) < 1 or max(fs) > mf or len(placed) != 3 * (ss if not down else 7 - ss):
                                    bad.append("%s mode %d at %d off the neck or short: %s" % (key, m + 1, f, fs))
                            # nothing lower (or, down, higher) on that string fits
                            if not down and frets[0] > 1:
                                for f in range(1, frets[0]):
                                    for m in range(7):
                                        if (ft.OPEN_MIDI[ss] + f) % 12 == tones[m][1].pc:
                                            fs = [x[1] for x in ft.nps_pattern(tones, ft.FAMILY[fam][m], 3, start_string=ss, start_fret=f)]
                                            if min(fs) >= 1 and max(fs) <= mf:
                                                bad.append("%s string %d: %d fits lower than %d" % (key, ss, f, frets[0]))
        ft.SETTINGS["max_fret"] = 22
        for name, keys, plan in ((want[0], 12, [(6, "up"), (1, "down")]),
                                 (want[1], 24, [(5, "up"), (2, "down"), (4, "up"), (3, "down")])):
            P = D[name]
            items = ft.GENERATORS[P.get("type")](ft.random.Random(2), P, {})
            if len(items) != keys * 8:
                bad.append("%s: %d cards" % (name, len(items)))
            for spec, sub in items:
                if spec.get("view") != "3nps" or spec.get("rel") != "from":
                    bad.append("%s: %s" % (name, spec))
                    break
                kn = int(sub.split()[1]) - 1
                if (spec["ss"], spec["dir"]) != plan[(kn // 12) * 2 + kn % 2]:
                    bad.append("%s key %d: string %s %s" % (name, kn + 1, spec["ss"], spec["dir"]))
                    break
            if ft.shuffle_choices(P.get("type"), items) != ("off", "all"):
                bad.append("%s shuffle: %s" % (name, ft.shuffle_choices(P.get("type"), items)))
            c = ft.build_card(items[0][0])
            if ("%s string" % ft.ORD[plan[0][0]]) not in plain(c.prompt[0]):
                bad.append("%s: %r" % (name, plain(c.prompt[0])))
            if not any((x.get("start") for x in c.diagrams[0].marks.values())):
                bad.append("%s: the start note isn't marked" % name)
        # A harmonic minor from the A string: B Locrian nat6 at the 2nd fret, the notes of
        # F Lydian #2 from the low E without its low E
        c = ft.build_card({"t": "scale", "key": "A", "family": "harmonic_minor", "mode": 2, "rel": "from",
                           "view": "3nps", "ss": 5, "dir": "up", "fret": 2})
        txt = " / ".join(plain(x) for x in c.answer)
        for w in ("Each string: H W | H 1\u00bd | W H | W H | H W",
                  "Same notes as F Lydian #2 from the low E, minus its 6th string"):
            if w not in txt:
                bad.append("A harmonic minor's B Locrian nat6 from the A string: no %r in %r" % (w, txt[-160:]))
        P = D[want[2]]
        items = ft.GENERATORS[P.get("type")](ft.random.Random(4), P, {})
        if len(items) != 84 or len(set(s["key"] for s, _ in items)) != 12:
            bad.append("Which Mode Is Here: %d cards" % len(items))
        for i in range(0, 84, 7):
            if sorted(s["mode"] for s, _ in items[i:i + 7]) != list(range(1, 8)):
                bad.append("Which Mode Is Here: a key without its 7 modes %s" % items[i:i + 7])
        for spec, _ in items[:14]:
            key = ft.parse_note(spec["key"])
            root = ft.scale_notes(key, ft.FAMILY["harmonic_minor"])[spec["mode"] - 1][1]
            c = ft.build_card(spec)
            asked, told = plain(c.prompt[-1]), plain(c.prompt_revealed[-1])
            if (ft.OPEN_MIDI[6] + spec["fret"]) % 12 != root.pc or "which mode?" not in asked or \
                    ft.FAMILY_MODES["harmonic_minor"][spec["mode"] - 1] not in told or str(root) not in told:
                bad.append("Which Mode Is Here %s: %r -> %r" % (spec, asked, told))
            if getattr(c, "modenum_ok", True):
                bad.append("Which Mode Is Here: the mode number setting would give the answer away")
        P = D[want[3]]
        if "chain" not in ft.NOT_DEALT or "chain_exercise" not in ft.NOT_DEALT_DRILLS:
            bad.append("Review and Mix would deal Chain Exercise cards")
        if P.get("think") != "off":
            bad.append("the Chain Exercise has a countdown: think = %s" % P.get("think"))
        items = ft.GENERATORS[P.get("type")](ft.random.Random(4), P, {})
        if len(items) != 12 or len(set(s["key"] for s, _ in items)) != 12:
            bad.append("Chain Exercise: %d cards" % len(items))
        c = ft.build_card(items[0][0])
        rows = [{"card": c.desc, "seconds": "95.2"}, {"card": c.desc, "seconds": "181.0"}, {"card": "x", "seconds": "999"}]
        real = ft.read_history
        ft.read_history = lambda: rows
        try:
            again = ft.build_card(items[0][0])
        finally:
            ft.read_history = real
        if "before now: 3:01" not in " ".join(plain(x) for x in again.answer):
            bad.append("Chain Exercise longest: %r" % [plain(x) for x in again.answer][-2:])
    finally:
        ft.SETTINGS["max_fret"] = keep
    # the intervals
    for root, toks, steps in (("C", ft.MAJOR, "W W H W W W H"),
                              ("A", ft.FAMILY["harmonic_minor"], "W H W W H 1\u00bd H"),
                              ("A", ft.SCALES["minor pentatonic"], "1\u00bd W W 1\u00bd W")):
        st = ft.answer_stack("x", ft.scale_notes(ft.parse_note(root), toks))
        got = " ".join(plain(st[-1]).split())
        if got != steps:
            bad.append("%s steps: %r, want %r" % (root, got, steps))
        cells = plain(st[2])                     # each step sits between its two notes
        if len(plain(st[-1]).rstrip()) > len(cells.rstrip()) + 4:
            bad.append("%s steps run past the notes: %r / %r" % (root, plain(st[-1]), cells))
    for q, ivl, thirds in (("maj7", "major 3rd, perfect 5th, major 7th", "major, minor, major"),
                           ("m7b5", "minor 3rd, diminished 5th, minor 7th", "minor, minor, major"),
                           ("dim7", "minor 3rd, diminished 5th, diminished 7th", "minor, minor, minor"),
                           ("m9", "minor 3rd, perfect 5th, minor 7th, major 9th", None),
                           ("", "major 3rd, perfect 5th", "major, minor")):
        txt = " / ".join(plain(x) for x in ft.answer_stack("x", ft.chord_notes(ft.parse_note("C"), q)))
        if "Intervals: " + ivl not in txt or (thirds and "In 3rds: " + thirds not in txt) or \
                (not thirds and "In 3rds" in txt):
            bad.append("C%s: %r" % (q, txt))
    return bad


@check("trainer keys off the row over the space bar")
def _bottom_row(args):
    """Dec 22: no key on the row over the space bar (z x c v b n m , . /) in a drill's
    keys, its metronome's, or the help for them: a slip off [space] does nothing.
    Missed is [k], boxes [d], the metronome [Tab], blue notes, 7ths, cross-train and
    timing under [o] settings."""
    ft, _ = trainer()
    bad = []
    row = set("zxcvbnm,./")
    for name, keys, _, _ in ft.DRILL_KEYS:
        for k in re.findall(r"\[([^\]]+)\]", keys):
            if k.lower() in row:
                bad.append("%s: [%s]" % (name, k))
    for k in ft.METRO_KEYS:
        if len(k) == 1 and k.lower() in row:
            bad.append("metronome: %r" % k)
    for k, mk in ft.EXPLORE_METRO.items():        # Explore's Ctrl+b and Ctrl+t reach the metronome
        if ft.METRO.key(mk) is None and mk not in ("t",):
            bad.append("Explore's %r gives the metronome %r, which it doesn't take" % (k, mk))
    src = open(ft.__file__, encoding="utf-8").read()   # every key the code sends the metronome
    for lit in set(re.findall(r'(?:metro_key|METRO\.key)\("((?:[^"\\]|\\.)+)"\)', src)):
        k = lit.encode().decode("unicode_escape")
        if ft.METRO.key(k) is None:
            bad.append("the code sends the metronome %r, which it doesn't take" % lit)
        if ft.METRO.running():
            ft.METRO.key("\t")
    if ft.METRO.running():
        ft.METRO.key("\t")
    shown = dict((n, k) for n, k, _, _ in ft.DRILL_KEYS)
    for name, want in (("missed it", "[k]"), ("boxes", "[d]"), ("settings", "[o]")):
        if want not in shown.get(name, ""):
            bad.append("%s is %r, want %s" % (name, shown.get(name), want))
    return bad


@check("trainer clears recent history")
def _clear_recent(args):
    """[x] in Stats: the rows that ended in the last 1, 2, 3 or 24 hours (never more)
    off the history, and their time off the Guitar Log (the row's guitar, or the day's
    one guitar from before the history kept it); older rows untouched."""
    ft, d = trainer(settings="developer = yes\nguitars = A, B\nguitar = A")
    bad = []
    if tuple(ft.CLEAR_HOURS) != (1, 2, 3, 24):
        bad.append("ranges: %s (want 1, 2, 3, 24 hours, nothing longer)" % (ft.CLEAR_HOURS,))
    now = datetime.datetime(2026, 12, 20, 12, 0, 0)
    ago = lambda h: (now - datetime.timedelta(hours=h)).strftime("%Y-%m-%d %H:%M:%S")
    hist = os.path.join(d, "fretboard_history.csv")
    rows = [(ago(30), "c1", "A"), (ago(23.5), "c2", "A"), (ago(2.5), "c3", "A"), (ago(0.5), "c4", "")]
    with open(hist, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(ft.HISTORY_FIELDS)
        for when, card, g in rows:
            w.writerow([when, "X", card, "none", "10", "0", '{"t": "arp"}', "50", "off", "0" if g else "", g])
    ft.save_json(ft.GUITAR_LOG_FILE, {"A": {ago(30)[:10]: 60, "2026-12-20": 180}})
    hits = [[r["card"] for r in ft.recent_rows(ft.read_history(), h, now)] for h in ft.CLEAR_HOURS]
    if hits != [["c4"], ["c4"], ["c3", "c4"], ["c2", "c3", "c4"]]:
        bad.append("what each range clears: %s" % hits)
        return bad
    ft.take_out_rows(ft.recent_rows(ft.read_history(), 3, now))
    left = [r["card"] for r in ft.read_history()]
    if left != ["c1", "c2"]:
        bad.append("left after clearing 3 hours: %s (want c1 c2)" % left)
    log = ft.load_json(ft.GUITAR_LOG_FILE, {})["A"]
    if log.get("2026-12-20") != 60 or log.get(ago(30)[:10]) != 60:
        bad.append("Guitar Log after: %s (want 2 x 60 s off today, the older day kept)" % log)
    return bad


@check("trainer guitar frets")
def _guitar_frets(args):
    """Developer mode: a guitar's frets from its number in brackets in the guitars line,
    or its model (Les Paul 22, PRS Custom 24 24); picking it sets max_fret, and a neck
    showing every fret still does."""
    ft, d = trainer(settings="developer = yes\nguitars = Custom Shop Stratocaster (21), Les Paul, PRS Custom 24-08, Mystery\n"
                             "guitar = Les Paul\nmax_fret = 22\nneck_frets = 22")
    bad = []
    if ft.guitar_list() != ["Custom Shop Stratocaster", "Les Paul", "PRS Custom 24-08", "Mystery"]:
        bad.append("guitar names: %s (the bracketed number isn't part of the name)" % ft.guitar_list())
    got = [ft.guitar_frets(g) for g in ft.guitar_list()]
    if got != [21, 22, 24, None]:
        bad.append("frets: %s (want 21, 22, 24, None)" % got)
    ft.set_guitar("PRS Custom 24-08")
    if (ft.SETTINGS["max_fret"], ft.SETTINGS["neck_frets"]) != (24, 24):
        bad.append("after the PRS: max_fret %s, neck_frets %s (want 24, 24)" % (ft.SETTINGS["max_fret"], ft.SETTINGS["neck_frets"]))
    ft.SETTINGS["neck_frets"] = 15
    ft.set_guitar("Custom Shop Stratocaster")
    if (ft.SETTINGS["max_fret"], ft.SETTINGS["neck_frets"]) != (21, 15):
        bad.append("after the Strat: max_fret %s, neck_frets %s (want 21, 15)" % (ft.SETTINGS["max_fret"], ft.SETTINGS["neck_frets"]))
    ft.set_guitar("Mystery")
    if ft.SETTINGS["max_fret"] != 21:
        bad.append("a guitar with no frets known changed max_fret to %s" % ft.SETTINGS["max_fret"])
    # starting on a guitar: its frets, whatever max_fret the file had
    with open(ft.SETTINGS_FILE, encoding="utf-8") as fh:
        text = fh.read()
    text = re.sub(r"(?m)^guitar = .*$", "guitar = PRS Custom 24-08", text)
    text = re.sub(r"(?m)^max_fret = .*$", "max_fret = 22", text)
    with open(ft.SETTINGS_FILE, "w", encoding="utf-8") as fh:
        fh.write(text)
    ft.load_settings()
    if ft.SETTINGS["max_fret"] != 24:
        bad.append("starting on the PRS: max_fret %s (want 24)" % ft.SETTINGS["max_fret"])
    return bad


@check("trainer logo shape")
def _logo_shape(args):
    """fretboard_trainer.py logo (the suite's opening): the chord of the day's arpeggio
    in every plan mode, the trainer's own shape rooted at the 5th fret of the low E,
    every note on the logo's 12 frets, string by string from the low E up."""
    ft, d = trainer()
    bad = []
    for mode in ft.PLAN_MODE_ORDER:
        ft.SETTINGS["plan_mode"] = mode
        got = ft.logo_shape()
        notes = got["notes"]
        if not (4 <= len(notes) <= 24) or not all(0 <= s <= 5 and 1 <= f <= 12 for s, f in notes):
            bad.append("%s: %s" % (mode, got))
        elif [5, 5] not in notes:
            bad.append("%s: the root (low E, 5th fret) isn't in %s" % (mode, got["chord"]))
        elif notes != sorted(notes, key=lambda n: (-n[0], n[1])):
            bad.append("%s: not string by string from the low E up" % mode)
    for q in set(ft.PLAN_TO_QUALITY.values()):
        if q not in ft.CHORD_TOKENS:
            bad.append("plan chord %s isn't one of the trainer's chords" % q)
    return bad


@check("trainer data files")
def _data(args):
    bad = []
    ft, d = trainer(args.data)
    prog = os.path.join(d, "fretboard_progress.json")
    with open(prog, "w", encoding="utf-8") as fh:
        fh.write('{"Keys L1 - Key Signatures (major)": {"done": 5}, "cut sho')
    state, keep = ft.session_store("_review")
    keep([], {"timers": {}})
    kept = [f for f in os.listdir(d) if f.startswith("fretboard_progress.unreadable-")]
    if len(kept) != 1:
        bad.append("an unreadable progress file wasn't kept aside: %s" % os.listdir(d))
    if not ft.DATA_WARNINGS:
        bad.append("an unreadable progress file isn't on the menu")
    H = ft.HISTORY_FILE

    def fresh():
        if not os.path.exists(H):
            return []
        with open(H, encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))

    def same(label):
        if ft.read_history() != fresh():
            bad.append("the history read differently " + label)
    same("at first")
    spec = {"t": "arp", "root": "C", "q": "maj7", "rs": 6}
    ft.log_card("Arpeggios L1 - The Arpeggio Shapes", "Cmaj7", "ok", 3.0, False, spec, 4.0, "off")
    same("after a card")
    with open(H, "a", encoding="utf-8", newline="") as fh:
        fh.write("2026-11-27 08:00:00,Keys L2 - Notes in a Key,G major,ok,2.0,0,")
    if len(ft.read_history()) != len(fresh()) - 1:
        bad.append("a half-written history row was read")
    with open(H, "a", encoding="utf-8", newline="") as fh:
        fh.write('"{}",1.0,off\r\n')
    same("after another window's card")
    spec2 = {"t": "arp", "root": "D", "q": "m7", "rs": 5}
    ft.log_card("Arpeggios L1 - The Arpeggio Shapes", "Dm7", "missed", 5.0, False, spec2, 2.0, "off")
    with open(H, "a", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerow(["2026-11-27 08:01:00", "Keys L1 - Key Signatures (major)", "3 sharps",
                                 "ok", "1.0", "0", "{}", "1.0", "off"])
    row = ft.drop_last_card("Arpeggios L1 - The Arpeggio Shapes", spec2)
    if not row or row.get("card") != "Dm7" or fresh()[-1]["drill"] != "Keys L1 - Key Signatures (major)":
        bad.append("going back a card didn't take back that window's own card")
    same("after going back a card")
    if os.path.exists(H + ".tmp"):
        bad.append("a .tmp file was left")
    return bad


@check("trainer sessions on random keys", quick=False)
def _trainer_flows(args):
    ft, _ = trainer(args.data)
    listed = ft.menu_listed([P for P in ft.load_drills() if ft.drill_active(P)])   # the menu's numbers,
    flows = []                                   # Review and Mix included
    base = args.seed * 1000                      # --seed: another set of keys
    for n, P in enumerate(listed, 1):
        flows.append(("drill:%d" % n, base + n))
        if P not in (ft.REVIEW_ITEM, ft.MIX_ITEM) and P.get("type") != "changes":
            flows.append(("study:%d" % n, base + n + 100))
    for i, s in enumerate("cehtom"):
        flows += [("screen:" + s, base + 200 + i), ("screen:" + s, base + 300 + i)]
    flows += [("plan:", base + 400), ("plan:", base + 401)]
    return run_children("trainer", flows, args.data)


@check("nmg every root, scale and chord")
def _nmg(args):
    d, path = sandbox("nmg")
    os.chdir(d)
    nm = load(path, "nm_%d" % len(sys.modules))
    nm.load_settings()
    nm.list_screen = lambda sel: ""
    bad = []
    roots = ["C", "C#", "Db", "D", "D#", "Eb", "E", "F", "F#", "Gb", "G", "G#", "Ab", "A", "A#", "Bb", "B", "Cb"]
    out = sys.stdout
    sys.stdout = Null()
    try:
        for r in roots:
            for cmd in ["%s %s" % (r, s.name) for s in nm.SCALES] + ["%s%s" % (r, c.symbol) for c in nm.CHORDS]:
                sel = nm.Selection()
                try:
                    neck = nm.Neck(sel)
                    m = nm.run_command(cmd, sel, neck)
                    nm.main_screen(sel, nm.Neck(sel), m or "", 140, 45)
                except Exception:
                    bad.append("%s: %s" % (cmd, traceback.format_exc().splitlines()[-1]))
    finally:
        sys.stdout = out
    return bad[:20]


@check("trainer and nmg read each other's chord and scale names")
def _names(args):
    ft, _ = trainer()
    d, path = sandbox("nmg")
    os.chdir(d)
    nm = load(path, "nm_names")
    C = ft.parse_note("C")
    bad = []
    for name in list(ft.SCALES) + list(ft.SCALE_ALIASES):      # the trainer's scale names in NMG
        want = sorted(str(n) for _, n in ft.scale_notes(C, ft.SCALES[ft.SCALE_ALIASES.get(name, name)]))
        sel = nm.Selection()
        msg = nm.pick_thing("C " + name, sel)
        if msg or sorted(str(n) for _, n in sel.notes()) != want:
            bad.append("NMG reads C %s differently" % name)
    for alias, q in ft.ALIASES.items():                        # the trainer's chord names in NMG
        if alias in ("", "major", "minor", "maj", "min", "mi", "M", "-", "diminished", "augmented"):
            continue                                           # (bare words: NMG's C major is the scale)
        want = sorted(str(n) for _, n in ft.chord_notes(C, q))
        sel = nm.Selection()
        msg = nm.pick_thing("C" + alias, sel)
        if msg or sel.mode != "chord" or sorted(str(n) for _, n in sel.notes()) != want:
            bad.append("NMG reads C%s differently" % alias)
    have = dict((tuple(sorted(n.pc for _, n in ft.chord_notes(C, q))), q) for q in ft.CHORD_TOKENS)
    for ch in nm.CHORDS:                                       # NMG's names for the trainer's chords
        for n in [ch.name] + list(ch.aliases or []):
            if " " in n or n in ("triad", "h", "dimtriad", "mmaj6", "minmaj6", "minormaj6"):
                continue
            sel = nm.Selection()
            nm.pick_thing("C" + n, sel)
            q = have.get(tuple(sorted(x.pc for _, x in sel.notes())))
            if q is None:
                continue
            try:
                if ft.parse_chord("C" + n)[1] != q:
                    bad.append("the trainer reads C%s differently" % n)
            except ValueError:
                bad.append("the trainer can't read C%s" % n)
    return bad


@check("rkg deals all 12 keys a round, never a half step apart")
def _rkg_order(args):
    d, path = sandbox("rkg")
    os.chdir(d)
    rk = load(path, "rk_%d" % len(sys.modules))
    random.seed(args.seed)
    m = rk.RandomKeyGenerator(rk.KEYS)
    seq = [m.go() for _ in range(12 * 500)]
    bad = []
    for i in range(0, len(seq), 12):
        if sorted(seq[i:i + 12]) != sorted(rk.KEYS):
            bad.append("round %d isn't all 12 keys: %s" % (i // 12 + 1, seq[i:i + 12]))
    for i, (a, b) in enumerate(zip(seq, seq[1:])):
        if (rk.KEYS.index(a) - rk.KEYS.index(b)) % 12 in (0, 1, 11):
            bad.append("key %d: %s right after %s" % (i + 2, b, a))
    return bad[:20]


@check("nmg, metronome, rkg on random keys", quick=False)
def _other_flows(args):
    fails = []
    for prog in ("nmg", "metronome", "rkg"):
        fails += run_children(prog, [("keys", args.seed * 1000 + s) for s in range(8)], None)
    return fails


@check("launcher finds the programs")
def _launcher(args):
    bad = []
    d = tempfile.mkdtemp(prefix="selftest-launcher-")
    shutil.copy(os.path.join(HERE, "launcher.py"), d)
    for prog, (folder, script) in PROGRAMS.items():
        os.makedirs(os.path.join(d, folder))
        for f in ("program.json", script):
            src = os.path.join(HERE, folder, f)
            if os.path.exists(src):
                shutil.copy(src, os.path.join(d, folder))
    os.makedirs(os.path.join(d, "broken"))
    with open(os.path.join(d, "broken", "program.json"), "w") as fh:
        fh.write("{not json")
    os.chdir(d)
    la = load(os.path.join(d, "launcher.py"), "la_%d" % len(sys.modules))
    finder = getattr(la, "find_programs", None)
    if finder is None:
        return ["launcher: no find_programs()"]
    programs, problems = finder(d)
    text = repr([p.name for p in programs] + [e for e, _ in problems])
    for name in ("Guitar Fretboard Trainer", "Neck Map Generator", "Metronome", "Random Key Generator",
                 "Daily Practice Plan"):
        if name not in text:
            bad.append("launcher didn't find " + name)
    if "broken" not in text:
        bad.append("launcher didn't list the broken program.json")
    # the opening: 11 rows of neck, all the same width, the box's 12 notes on the
    # strings, and the title under it
    strip = lambda s: re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", s)
    rows = [strip(r) for r in la.logo_lines(notes=la.LOGO_BOX)]
    if len(rows) != 13 or len(set(len(r) for r in rows[:11])) != 1 or rows[12] != la.LOGO_TITLE:
        bad.append("the opening's neck: %s" % rows)
    elif sum(r.count("\u25cf") for r in rows[0:11:2]) != 12:
        bad.append("the opening's box: %d notes on the strings (want 12)" % sum(r.count("\u25cf") for r in rows[0:11:2]))
    # the day's shape: the trainer's chord-of-the-day arpeggio, or the pentatonic box
    # without a trainer
    if la.today_shape(None, 1) != la.LOGO_BOX:
        bad.append("with no trainer, the opening's shape isn't the pentatonic box")
    real = os.path.join(HERE, "fretboard_trainer", "fretboard_trainer.py")
    if os.path.isfile(real):
        here = la.HERE
        la.HERE = HERE
        try:
            shape = la.today_shape(la.today_shape_start(), 20)
        finally:
            la.HERE = here
        if shape == la.LOGO_BOX or not all(0 <= s <= 5 and 1 <= f <= 12 for s, f in shape):
            bad.append("the day's shape from the trainer: %s" % (shape,))
    # a key in the opening: a program's number opens it, q only ends the opening
    if la.pick(programs, True, "1") is not programs[0] or la.pick(programs, True, "a") != "about":
        bad.append("a key in the opening doesn't act like on the menu")
    # About: every program's version
    out = io.StringIO()
    old, sys.stdout = sys.stdout, out
    old_in, sys.stdin = sys.stdin, io.StringIO("")
    try:
        la.about(programs)
    finally:
        sys.stdout, sys.stdin = old, old_in
    for p in programs:
        v = la.program_version(p)
        if p.args:
            continue
        if not v or p.name not in out.getvalue() or v not in out.getvalue():
            bad.append("About doesn't show %s %s" % (p.name, v))
    return bad


@check("sync_check.py")
def _sync(args):
    p = subprocess.run([sys.executable, os.path.join(HERE, "sync_check.py")], cwd=HERE,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if p.returncode:
        return [p.stdout[-1500:]]
    ft, _ = trainer(None)                        # its Today line is the trainer's today
    t = ft.today_plan()
    want = "Today: %s minor, position %s fret, triads on %s." % (t["minor"], t["position"], t["strings"])
    return [] if want in p.stdout else ["sync_check.py says %r, the trainer %r"
                                        % (p.stdout.strip().splitlines()[-1], want)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--data")
    ap.add_argument("--only")
    ap.add_argument("--child", nargs=3)
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    if args.data:
        args.data = os.path.abspath(args.data)
    if args.child:
        prog, flow, seed = args.child
        return child(prog, flow, int(seed), args.data)
    failed = 0
    t00 = time.time()
    for name, quick, fn in CHECKS:
        if (args.quick and not quick) or (args.only and args.only not in name):
            continue
        t0 = time.time()
        here = os.getcwd()
        try:
            problems = fn(args) or []
        except Exception:
            problems = ["the check itself failed:\n" + traceback.format_exc()]
        os.chdir(here)
        status = "ok  " if not problems else "FAIL"
        print("%s %-55s %5.1fs" % (status, name, time.time() - t0))
        if args.verbose and USED_BY:
            for u in USED_BY:
                print("      %s %s seed %d: keys used %s" % u)
            del USED_BY[:]
        for p in problems:
            print("      " + p.replace("\n", "\n      "))
        failed += bool(problems)
    print("\n%s in %.0fs" % ("Everything passed" if not failed else "%d check%s failed" % (failed, "s" * (failed > 1)),
                            time.time() - t00))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main() or 0)
