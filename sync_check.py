#!/usr/bin/env python3
"""
Guitar Practice Suite: sync check

Daily Practice Plan, Guitar Fretboard Trainer and Neck Map Generator each work
out "today" on their own (the key of the day, the position, the triad strings and the
chord of the day, built on the same note in all 3 of Daily Practice Plan's modes), so
each one still runs by itself. They only agree because they use the same start date
and the same lists. This checks that they still do. They also show the Key,
Position and Chord of the Day in the same colors (DAY_COLORS); this checks those too.

Guitar Fretboard Trainer, Neck Map Generator and Metronome have the same
metronome code, between the lines "# ======== METRONOME: ..." and "# ======== END OF METRONOME".
This checks that it's word for word the same in all three. Guitar Fretboard Trainer,
Daily Practice Plan and Neck Map Generator have the same Segovia scales (the lines
"# ======== SEGOVIA SCALES: ..." and "# ======== END OF SEGOVIA SCALES"); this checks
those too.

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
DAILY = os.path.join(HERE, "daily_practice_plan", "daily_practice_plan.py")
TRAINER = os.path.join(HERE, "fretboard_trainer", "fretboard_trainer.py")
GENERATOR = os.path.join(HERE, "neck_map_generator", "neck_map_generator.py")
METRONOME = os.path.join(HERE, "metronome", "metronome.py")
METRO_START = "# ======== METRONOME: the same in every program that has one ========"
METRO_END = "# ======== END OF METRONOME ========"
SEG_START = "# ======== SEGOVIA SCALES: the same in every program that has one ========"
SEG_END = "# ======== END OF SEGOVIA SCALES ========"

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


def segovia_problems():
    out = []
    blocks = []
    for label, path in (("Guitar Fretboard Trainer", TRAINER), ("Daily Practice Plan", DAILY),
                        ("Neck Map Generator", GENERATOR)):
        if not os.path.exists(path):
            continue
        b = metronome_block(path, SEG_START, SEG_END)
        if b is None:
            out.append("%s doesn't have the shared Segovia scales (the SEGOVIA SCALES lines)." % label)
        else:
            blocks.append((label, b))
    for label, b in blocks[1:]:
        if b != blocks[0][1]:
            out.append("The Segovia scales in %s aren't the same as in %s." % (label, blocks[0][0]))
    return out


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
    problems = version_problems() + metronome_problems() + segovia_problems()
    for path in (DAILY, TRAINER, GENERATOR):
        if not os.path.exists(path):
            print("Can't find %s" % os.path.relpath(path, HERE))
            return 1

    daily_tree = load(DAILY)
    d_top = assignments(daily_tree)
    daily = {
        "start date": d_top.get("REFERENCE_DATE"),
        "keys": d_top.get("KEYS"),
        "positions": d_top.get("FRET_POSITIONS"),
        "triad string sets": [tuple(x) for x in d_top.get("STRING_SETS") or []],
        "chords per key": len(d_top.get("major_sevenths") or []),
        "Major mode chord of the day shift": d_top.get("MAJOR_CHORD_SHIFT"),
    }
    trainer_top = assignments(load(TRAINER))
    trainer = {
        "start date": trainer_top.get("DAILY_START"),
        "keys": trainer_top.get("DAILY_KEYS"),
        "positions": trainer_top.get("DAILY_POSITIONS"),
        "triad string sets": [tuple(x) for x in trainer_top.get("DAILY_STRING_SETS") or []],
        "chords per key": trainer_top.get("DAILY_CHORDS"),
        "Major mode chord of the day shift": trainer_top.get("DAILY_MAJOR_CHORD_SHIFT"),
    }
    gen_top = assignments(load(GENERATOR))
    generator = {"start date": gen_top.get("DAILY_START"), "keys": gen_top.get("DAILY_KEYS")}

    # The "of the day" colors (Key, Position and Chord of the Day): the same everywhere.
    daily["of the day colors"] = d_top.get("DAY_COLORS")
    trainer["of the day colors"] = trainer_top.get("DAY_COLORS")
    generator["of the day colors"] = gen_top.get("DAY_COLORS")

    for label, other in (("Guitar Fretboard Trainer", trainer), ("Neck Map Generator", generator)):
        for k, v in other.items():
            if v != daily[k]:
                problems.append("%s's %s don't match Daily Practice Plan's:\n      Daily Practice Plan: %r"
                                "\n      %s: %r" % (label, k, daily[k], label, v))

    # Major mode: the trainer and generator use the key 3 half steps above the
    # minor key. Daily Practice Plan spells it out key by key; check it's the same notes.
    rel = d_top.get("relative_major_key") or {}
    for minor in daily["keys"] or []:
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
    day = (datetime.date.today() - daily["start date"]).days
    print("Daily Practice Plan, Guitar Fretboard Trainer and Neck Map Generator agree (the day and its "
          "colors), the metronome code and the Segovia scales are the same everywhere, and the "
          "version numbers match.")
    print("Today: %s minor, position %s fret, triads on %s." % (
        daily["keys"][day % len(daily["keys"])], daily["positions"][day % len(daily["positions"])],
        daily["triad string sets"][day % len(daily["triad string sets"])][0]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
