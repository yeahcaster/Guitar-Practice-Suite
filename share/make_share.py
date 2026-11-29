"""Turns a built Guitar-Practice-Suite folder into the one to share.

    python3 share/make_share.py DIR

DIR is the folder the zip is made from: launcher.py and LICENSE at the top, each program
in its own folder. The READMEs on GitHub are for whoever works on the programs (how to
get the private repos, program.json, sync_check.py, every version). The zip gets READMEs
for players instead:

  - README.txt (from share/README.txt) in place of the suite's README.md: what the
    programs are for, how to set them up and a first time through.
  - Each program's README.md without its developer parts: Part of the Guitar Practice
    Suite, the private-repo download line, the Versions table, Neck Map Generator's
    website comparison and checks, old names, and links to the private repos (they point
    to the other programs' folders instead).
  - No sync_check.py, selftest.py or run_selftest.py.

Every change below has to find its text. If a README changes so one doesn't, this stops
and says which, so nothing meant for developers slips into the zip unnoticed. After
the changes it checks that none of the developer words are left.
"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# Each program's folder in the zip, and its repo's name on GitHub.
PROGRAMS = {
    "fretboard_trainer": "Guitar-Fretboard-Trainer",
    "neck_map_generator": "Neck-Map-Generator",
    "metronome": "Metronome",
    "random_key_generator": "Random-Key-Generator",
}

# Only for developers: left out of the zip.
DEV_FILES = ["README.md", "README_PUBLIC.md", "sync_check.py", "selftest.py", "run_selftest.py",
             "selftest_report.txt", "PARKED_IDEAS.txt"]

# Sections every program README loses (its heading to the next ## heading).
DROP_SECTIONS = ["Part of the Guitar Practice Suite", "Versions"]

RUNNING_LINE = ("It opens from the suite's menu (see README.txt, one folder up), or on its own "
                "as below. On a Mac, type `python3` where it says `python`.")

# Each program's own changes: (old text, new text). Every old text has to be there.
CHANGES = {
    "fretboard_trainer": [
        (" (A whole-neck map for the key of the day is parked for now.)", ""),
        ("; runs from before 1.22 get theirs from your history", ""),
        (" (Before 1.31 it went in bars; your bars became beats, 4 to a bar.)", ""),
        (re.compile(r" \(It used to be a program of its own, Daily Practice Plan, .*?\[archived\]\([^)]*\)\.\)"), ""),
        ("They're personal practice data, so they're not tracked in this repo. ", ""),
    ],
    "neck_map_generator": [
        (re.compile(r"It used to be called Fretboard Generator, then Neck Map\..*?GitHub sends the old links here\.\n\n"), ""),
        (" (an old `neck_map_settings.txt` or `fretboard_generator_settings.txt` gets renamed to it, so your settings carry over)", ""),
        (" It's personal, so it's not tracked in this repo.", ""),
        ("section:What's different from the website", ""),
        ("section:How it was checked", ""),
    ],
    "metronome": [
        (" It's not tracked in this repo.", ""),
        ("section:How the click works", ""),
    ],
    "random_key_generator": [
        (re.compile(r" \(Up to version 4 it was called Random Scale Machine.*?GitHub sends the old links here\.\)"), ""),
    ],
}

# None of these may be left in a README in the zip.
DEV_WORDS = re.compile(r"github|this repo|program\.json|sync_check|selftest|Private for now|"
                       r"\bparked\b|developer|Guitar Log|## Versions|git clone|used to be|"
                       r"\b(before|since|up to) [12]\.\d+\b", re.I)


class Missing(Exception):
    pass


def drop_section(text, heading):
    """text without the ## heading's section: the heading to the next ## heading (or the end)."""
    m = re.search(r"^## %s\n.*?(?=^## |\Z)" % re.escape(heading), text, re.S | re.M)
    if not m:
        raise Missing("no section \"## %s\"" % heading)
    return text[:m.start()] + text[m.end():]


def change(text, old, new):
    if isinstance(old, str) and old.startswith("section:"):
        return drop_section(text, old[len("section:"):])
    if isinstance(old, str):
        if old not in text:
            raise Missing("can't find: %s" % old[:80])
        return text.replace(old, new)
    text2, n = old.subn(new, text, count=1)
    if not n:
        raise Missing("can't find: %s" % old.pattern[:80])
    return text2


def share_readme(folder, text):
    """A program's README.md for players."""
    for heading in DROP_SECTIONS:
        text = drop_section(text, heading)
    # The download line for the private repo, and the suite's menu in its place
    text = change(text, re.compile(r"(## Running it\n\n)Private for now: [^\n]*\n\n"),
                  r"\g<1>%s\n\n" % RUNNING_LINE)
    for old, new in CHANGES.get(folder, []):
        text = change(text, old, new)
    # Links to the private repos point to the programs' folders in the zip
    text = re.sub(r"\]\(https://github\.com/yeahcaster/Guitar-Practice-Suite/?\)", "](../README.txt)", text)
    for other, repo in PROGRAMS.items():
        text = re.sub(r"\]\(https://github\.com/yeahcaster/%s/?\)" % repo, "](../%s/README.md)" % other, text)
    return text.rstrip("\n") + "\n"


def main(argv):
    if len(argv) != 2 or not os.path.isdir(argv[1]):
        print(__doc__.split("\n\n")[1])
        return 2
    top = argv[1]
    problems = []
    for name in DEV_FILES:
        path = os.path.join(top, name)
        if os.path.exists(path):
            os.remove(path)
    if os.path.isdir(os.path.join(top, "share")):
        shutil.rmtree(os.path.join(top, "share"))
    with open(os.path.join(HERE, "README.txt"), encoding="utf-8") as fh:
        text = fh.read()
    with open(os.path.join(top, "README.txt"), "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(text)                           # Windows line ends, for Notepad
    for folder in PROGRAMS:
        readme = os.path.join(top, folder, "README.md")
        if not os.path.exists(readme):
            problems.append("%s: no README.md" % folder)
            continue
        for name in ("README_PUBLIC.md",):
            if os.path.exists(os.path.join(top, folder, name)):
                os.remove(os.path.join(top, folder, name))
        with open(readme, encoding="utf-8") as fh:
            text = fh.read()
        try:
            text = share_readme(folder, text)
        except Missing as e:
            problems.append("%s/README.md: %s" % (folder, e))
            continue
        with open(readme, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    for root, dirs, files in os.walk(top):
        for name in files:
            if name.lower().startswith("readme"):
                path = os.path.join(root, name)
                with open(path, encoding="utf-8") as fh:
                    for n, line in enumerate(fh, 1):
                        for m in DEV_WORDS.finditer(line):
                            problems.append("%s line %d: \"%s\"" % (os.path.relpath(path, top), n, m.group()))
    if problems:
        print("make_share.py: the folder isn't ready to share:")
        for p in problems:
            print("  " + p)
        return 1
    print("Ready to share: %s" % top)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
