#!/usr/bin/env python3
"""
Guitar Practice Suite: sync check

Guitar Fretboard Trainer (Daily Practice Plan is part of it) and Neck Map Generator
each work out "today" on their own (the key of the day), so each one still runs by
itself. They only agree because they use the same start date and the same keys.
This checks that they still do. They also show the Key, Position and Chord of the
Day in the same colors (DAY_COLORS); this checks those too, and that Daily Practice
Plan's relative majors are 3 half steps up from the day's minor keys. Neck Map
Generator draws chord tones (root, 3rd, 5th, 7th) and several chords at once with
Guitar Fretboard Trainer's own color codes (its TRAINER_CODES, the trainer's
STYLE_CODES); this checks that they're the same codes.

Guitar Fretboard Trainer, Neck Map Generator and Metronome have the same
metronome code, between the lines "# ======== METRONOME: ..." and "# ======== END OF METRONOME".
This checks that it's word for word the same in all three. Guitar Fretboard Trainer
and Neck Map Generator have the same Segovia scales (the lines
"# ======== SEGOVIA SCALES: ..." and "# ======== END OF SEGOVIA SCALES"), and the same
chord homes, every scale a chord fits inside, for the "Also inside:" line under a chord
drawn on a scale (the lines "# ======== CHORD HOMES: ..." and "# ======== END OF CHORD
HOMES"); this checks those too.

It also checks version numbers: a program with a VERSION in its code (the one it
shows on screen) must have that version at the top of its README's version list
(README.md on GitHub, or a README.txt with a VERSIONS list), and the first lines
of the code must not name a different one.

It reads the programs' code without running them. On GitHub it runs before every
download zip is built; if the programs disagree, the run fails and GitHub emails
you. You can run it yourself too:

    py sync_check.py

Exit code 0 = they agree, 1 = they don't (the differences are printed).
"""

import ast
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TRAINER = os.path.join(HERE, "fretboard_trainer", "fretboard_trainer.py")
GENERATOR = os.path.join(HERE, "neck_map_generator", "neck_map_generator.py")
METRONOME = os.path.join(HERE, "metronome", "metronome.py")
METRO_START = "# ======== METRONOME: the same in every program that has one ========"
METRO_END = "# ======== END OF METRONOME ========"
SEG_START = "# ======== SEGOVIA SCALES: the same in every program that has one ========"
SEG_END = "# ======== END OF SEGOVIA SCALES ========"
HOMES_START = "# ======== CHORD HOMES: the same in every program that has one ========"
HOMES_END = "# ======== END OF CHORD HOMES ========"

NATURAL = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def pitch_class(name):
    pc = NATURAL[name[0].upper()]
    for ch in name[1:]:
        pc += {"#": 1, "x": 2, "b": -1}[ch]
    return pc % 12


def value(node):
    """A literal (list, tuple, dict, number, string), or a date(...) call as a date."""
    if isinstance(node, ast.Call):
        args = [ast.literal_eval(a) for a in node.args]
        return datetime.date(*args)
    return ast.literal_eval(node)


def assignments(tree, inside=None):
    """name -> value for simple assignments, at the top of the file or inside one function."""
    body = tree.body
    if inside:
        body = next(n.body for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == inside)
    out = {}
    for n in body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                out[n.targets[0].id] = value(n.value)
            except (ValueError, TypeError, SyntaxError):
                pass
    return out


def load(path):
    with open(path, encoding="utf-8") as fh:
        return ast.parse(fh.read(), path)


def readme_version(folder):
    """The newest version in the folder's README: the top row of README.md's version
    table (the row after | Version | ...), or the first line under VERSIONS in a
    README.txt. None when there's no README or it has no version list."""
    for name in ("README.md", "README.txt"):
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines):
            if re.match(r"\|\s*Version\s*\|", line):
                for row in lines[i + 1:]:
                    cells = [c.strip() for c in row.strip().strip("|").split("|")]
                    if cells and re.match(r"^\d", cells[0]):
                        return cells[0]
            if line.strip() == "VERSIONS":
                for row in lines[i + 1:]:
                    m = re.match(r"^\s+(\d+(?:\.\d+)*)\s{2,}", row)
                    if m:
                        return m.group(1)
    return None


def version_problems():
    """Each program's VERSION against its README, and its first lines."""
    out = []
    progs = [("Guitar Practice Suite", os.path.join(HERE, "launcher.py"), HERE)]
    for folder in sorted(os.listdir(HERE)):
        pj = os.path.join(HERE, folder, "program.json")
        if os.path.exists(pj):
            with open(pj, encoding="utf-8") as fh:
                info = json.load(fh)
            progs.append((info.get("name", folder), os.path.join(HERE, folder, info.get("run", "")),
                          os.path.join(HERE, folder)))
    for name, code, readme in progs:
        if not os.path.exists(code):
            continue
        with open(code, encoding="utf-8") as fh:
            text = fh.read()
        ver = assignments(ast.parse(text, code)).get("VERSION")
        if ver is None:
            continue                     # no version in the code: the README is the only place
        top = readme_version(readme)
        if top is not None and top != ver:
            out.append("%s's code says version %s, its README's version table starts at %s."
                       % (name, ver, top))
        for m in re.finditer(r"%s (\d+(?:\.\d+)*)" % re.escape(name), "\n".join(text.splitlines()[:8]),
                             re.IGNORECASE):
            if m.group(1) != ver:
                out.append("%s's first lines say version %s, but VERSION is %s." % (name, m.group(1), ver))
    return out


def metronome_block(path, start=METRO_START, end=METRO_END):
    """The shared code between start and end in a program (the metronome, to start), or
    None if it isn't there."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read().replace("\r\n", "\n")
    if start not in text or end not in text:
        return None
    return text[text.index(start):text.index(end)]


def shared_problems(start, end, what, marker):
    """A block the trainer and Neck Map Generator share word for word: missing, or not
    the same in both."""
    out = []
    blocks = []
    for label, path in (("Guitar Fretboard Trainer", TRAINER), ("Neck Map Generator", GENERATOR)):
        if not os.path.exists(path):
            continue
        b = metronome_block(path, start, end)
        if b is None:
            out.append("%s doesn't have the shared %s (the %s lines)." % (label, what, marker))
        else:
            blocks.append((label, b))
    for label, b in blocks[1:]:
        if b != blocks[0][1]:
            out.append("The %s in %s aren't the same as in %s." % (what, label, blocks[0][0]))
    return out


def segovia_problems():
    return shared_problems(SEG_START, SEG_END, "Segovia scales", "SEGOVIA SCALES")


def homes_problems():
    """The chord homes: every scale a chord fits inside (the "Also inside:" line)."""
    return shared_problems(HOMES_START, HOMES_END, "chord homes", "CHORD HOMES")


def metronome_problems():
    out = []
    blocks = []
    for label, path in (("Guitar Fretboard Trainer", TRAINER), ("Neck Map Generator", GENERATOR),
                        ("Metronome", METRONOME)):
        if not os.path.exists(path):
            continue
        b = metronome_block(path)
        if b is None:
            out.append("%s doesn't have the shared metronome code (the METRONOME lines)." % label)
        else:
            blocks.append((label, b))
    for label, b in blocks[1:]:
        if b != blocks[0][1]:
            a_lines, b_lines = blocks[0][1].splitlines(), b.splitlines()
            n = next((i for i, (x, y) in enumerate(zip(a_lines, b_lines)) if x != y),
                     min(len(a_lines), len(b_lines)))
            out.append("The metronome code in %s isn't the same as in %s (from its line %d on)."
                       % (label, blocks[0][0], n + 1))
    return out


def main():
    problems = version_problems() + metronome_problems() + segovia_problems() + homes_problems()
    for path in (TRAINER, GENERATOR):
        if not os.path.exists(path):
            print("Can't find %s" % os.path.relpath(path, HERE))
            return 1

    trainer_top = assignments(load(TRAINER))
    trainer = {"start date": trainer_top.get("DAILY_START"), "keys": trainer_top.get("DAILY_KEYS"),
               "of the day colors": trainer_top.get("DAY_COLORS")}
    gen_top = assignments(load(GENERATOR))
    generator = {"start date": gen_top.get("DAILY_START"), "keys": gen_top.get("DAILY_KEYS"),
                 "of the day colors": gen_top.get("DAY_COLORS")}
    for k, v in generator.items():
        if v != trainer[k]:
            problems.append("Neck Map Generator's %s don't match Guitar Fretboard Trainer's:\n"
                            "      Guitar Fretboard Trainer: %r\n      Neck Map Generator: %r" % (k, trainer[k], v))
    # the chord tone colors: Neck Map Generator uses the trainer's codes, word for word
    styles = trainer_top.get("STYLE_CODES") or {}
    codes = gen_top.get("TRAINER_CODES")
    if not codes:
        problems.append("Neck Map Generator has no TRAINER_CODES (the trainer's chord tone colors).")
    for k, v in sorted((codes or {}).items()):
        if styles.get(k) != v:
            problems.append("Neck Map Generator's %s color isn't Guitar Fretboard Trainer's:\n"
                            "      Guitar Fretboard Trainer: %r\n      Neck Map Generator: %r" % (k, styles.get(k), v))

    # Daily Practice Plan's Major mode uses the key 3 half steps above the minor key.
    # It spells it out key by key; check it's the same notes.
    rel = trainer_top.get("plan_relative_major_key") or {}
    for minor in trainer["keys"] or []:
        if minor not in rel:
            problems.append("Daily Practice Plan has no relative major for %s." % minor)
        elif pitch_class(rel[minor]) != (pitch_class(minor) + 3) % 12:
            problems.append("Daily Practice Plan's relative major of %s is %s, not 3 half steps up."
                            % (minor, rel[minor]))

    if problems:
        print("The programs don't agree:\n")
        for p in problems:
            print("  - " + p)
        return 1
    day = (datetime.date.today() - trainer["start date"]).days
    positions = trainer_top.get("DAILY_POSITIONS")
    strings = trainer_top.get("DAILY_STRING_SETS")
    # the trainer's plan_turns: each round of 12 days moves the position and strings along
    since = max(0, (datetime.date.today() - trainer_top.get("DAILY_ROUNDS_START", datetime.date.today())).days)
    rounds, spans = since // len(trainer["keys"]), since // (len(trainer["keys"]) * len(positions))
    pos_day = day + trainer_top.get("DAILY_ROUND_SHIFT", 0) * rounds
    str_day = day + rounds + spans
    print("Guitar Fretboard Trainer and Neck Map Generator agree (the day and its colors, the chord tone colors), the "
          "metronome code, the Segovia scales and the chord homes are the same everywhere, and the version numbers "
          "match.")
    print("Today: %s minor, position %s fret, triads on %s." % (
        trainer["keys"][day % len(trainer["keys"])], positions[pos_day % len(positions)],
        strings[str_day % len(strings)][0]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
