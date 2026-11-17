#!/usr/bin/env python3
"""
Guitar Practice Suite: sync check

Daily Practice, Fretboard Trainer and Fretboard Generator each work out "today"
on their own (the key of the day, the position, the triad strings and the chord
of the day, built on the same note in all 3 of Daily Practice's modes), so each
one still runs by itself. They only agree because they use
the same start date and the same lists. This checks that they still do.

It reads the programs' code without running them. On GitHub it runs before every
download zip is built; if the programs disagree, the run fails and GitHub emails
you. You can run it yourself too:

    py sync_check.py

Exit code 0 = they agree, 1 = they don't (the differences are printed).
"""

import ast
import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DAILY = os.path.join(HERE, "daily_practice", "daily_practice.py")
TRAINER = os.path.join(HERE, "fretboard_trainer", "fretboard_trainer.py")
GENERATOR = os.path.join(HERE, "fretboard_generator", "fretboard_generator.py")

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


def main():
    problems = []
    for path in (DAILY, TRAINER, GENERATOR):
        if not os.path.exists(path):
            print("Can't find %s" % os.path.relpath(path, HERE))
            return 1

    daily_tree = load(DAILY)
    d_main = assignments(daily_tree, inside="main")
    d_top = assignments(daily_tree)
    daily = {
        "start date": d_main.get("reference_date"),
        "keys": d_main.get("keys"),
        "positions": d_main.get("fret_positions"),
        "triad string sets": [tuple(x) for x in d_main.get("string_sets") or []],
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

    for label, other in (("Fretboard Trainer", trainer), ("Fretboard Generator", generator)):
        for k, v in other.items():
            if v != daily[k]:
                problems.append("%s's %s don't match Daily Practice's:\n      Daily Practice: %r\n      %s: %r"
                                % (label, k, daily[k], label, v))

    # Major mode: the trainer and generator use the key 3 half steps above the
    # minor key. Daily Practice spells it out key by key; check it's the same notes.
    rel = d_top.get("relative_major_key") or {}
    for minor in daily["keys"] or []:
        if minor not in rel:
            problems.append("Daily Practice has no relative major for %s." % minor)
        elif pitch_class(rel[minor]) != (pitch_class(minor) + 3) % 12:
            problems.append("Daily Practice's relative major of %s is %s, not 3 half steps up."
                            % (minor, rel[minor]))

    if problems:
        print("The programs don't agree on Daily Practice's plan:\n")
        for p in problems:
            print("  - " + p)
        return 1
    day = (datetime.date.today() - daily["start date"]).days
    print("Daily Practice, Fretboard Trainer and Fretboard Generator agree.")
    print("Today: %s minor, position %s fret, triads on %s." % (
        daily["keys"][day % len(daily["keys"])], daily["positions"][day % len(daily["positions"])],
        daily["triad string sets"][day % len(daily["triad string sets"])][0]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
