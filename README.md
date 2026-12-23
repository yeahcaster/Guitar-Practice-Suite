# Guitar Practice Suite

**[Download](https://github.com/yeahcaster/Guitar-Practice-Suite/releases/download/latest/Guitar-Practice-Suite.zip)** (the launcher and every program, ready to run; needs Python 3)

One launcher for all of the guitar practice programs. Press a program's number to open it, and it runs exactly as if you had started it on its own. Quit it and you're back at the launcher.

```
                         GUITAR PRACTICE SUITE 1.8
                         ═════════════════════════

  [1]   Daily Practice Plan        Today's key, position, triads and chord of the day, on the neck

  [2]   Guitar Fretboard Trainer   Timed drills you play on the guitar: scales, arpeggios, theory, metronome

  [3]   Neck Map Generator         Any scale or chord on the neck, its chords on top, a metronome

  [4]   Random Key Generator       All 12 keys in a random order, no repeats, by hand or on auto

  [5]   Metronome                  A desk metronome in the terminal: tempo, beats, rhythms, tap tempo, volume

  [a] about   [q] quit

  Open:
```

The menu sits in the middle of the window, with the title centered over it and a blank row between programs when there's room. In a narrow window a program's description goes under its name. Daily Practice Plan is part of Guitar Fretboard Trainer (`[c]` on its menu), so `[1]` opens the trainer straight on it. Out of habit you can also press the letter a program already uses for it: `[c]` opens Daily Practice Plan and `[m]` the Metronome, as on the trainer's menu. They aren't shown, so the menu stays just the numbers (each comes from `key` in that program's `program.json`).

When the launcher starts, it plays a short opening first, about 3 seconds: a 12-fret neck drops in from the top, a shape plays on it a note at a time from the low E up, and the title fades in under it, the shape still on the neck. The shape changes every day: it's the chord of the day's arpeggio (Daily Practice Plan's, in the mode picked last there), the trainer's own shape for it, always rooted at the 5th fret of the low E, so only the shape changes. The trainer works it out (`fretboard_trainer.py logo`) while the neck drops in; without the trainer, or if it's slow, it's the A minor pentatonic box. Any key skips the opening, and a key that's on the menu (a program's number, or its letter) opens that program right away. It plays only when the launcher starts, not when you come back from a program, and only in a window with colors that's 60 x 16 or bigger. `[a]` is About: every program's version, who made it, and the thanks, laid out like a film's credits.

## The programs

Each program runs on its own too, and is its own repo (private for now).

| Program | What it does | Its own repo |
| --- | --- | --- |
| Daily Practice Plan | What to work on today, with harmonic context: the key of the day, a position, triad strings, the chords of the key, and the chord of the day drawn on its scale. Part of Guitar Fretboard Trainer (`[c]` on its menu), so it comes with it | [Guitar Fretboard Trainer](https://github.com/yeahcaster/Guitar-Fretboard-Trainer#daily-practice-plan) |
| Guitar Fretboard Trainer | Drills you play with the guitar in your hands: it says what to play, counts down while you find it, then shows the answer on a fretboard diagram. Ranks, review, stats, Explore and a metronome | [Guitar Fretboard Trainer](https://github.com/yeahcaster/Guitar-Fretboard-Trainer) |
| Neck Map Generator | The fretboardgenerator.com fretboard in the terminal (it used to be called Fretboard Generator, then Neck Map), with the site's wrong notes fixed, a Modal Chord Chart, chords on the scale and a metronome | [Neck Map Generator](https://github.com/yeahcaster/Neck-Map-Generator) |
| Random Key Generator | All 12 keys in a random order with no repeats, for running a drill through every key: press for the next one, or turn on auto for a new key every few seconds | [Random Key Generator](https://github.com/yeahcaster/Random-Key-Generator) |
| Metronome | A desk metronome in the terminal: tempo in pendulum steps, beats and rhythms, tap tempo, volume, a swinging pendulum | [Metronome](https://github.com/yeahcaster/Metronome) |

## Download

**Everything:** download **Guitar-Practice-Suite.zip** from the [newest release](https://github.com/yeahcaster/Guitar-Practice-Suite/releases/latest). It has the launcher and every program, ready to run (it needs Python 3). Unzip it, then double-click `launcher.py` on Windows, or run `python3 launcher.py` on a Mac.

Don't use the green **Code > Download ZIP** button on this page, or the "Source code" files on the release. Each program lives in its own repo (linked in here as a git submodule), and GitHub leaves submodules out of those downloads, so you'd get empty program folders.

The program repos are private for now, so the links to them in the table above only work for people with access to them, and so does cloning with git:

```
git clone --recurse-submodules https://github.com/yeahcaster/Guitar-Practice-Suite
```

## Running it

Needs Python 3.6 or newer. No other installs.

```
python launcher.py
```

On Windows you can double-click `launcher.py`, or run `py launcher.py` in Windows Terminal. Use a real console window (not IDLE): the programs' colors and single-key controls need one.

Press a program's number to run it, and `[q]` or `[Esc]` to quit. With more than 9 programs, you type the number and press `[Enter]`.

Every program fits itself to the window. 120 x 40 or bigger shows everything with room to spare, and they all still work down to 80 x 24 (the Mac Terminal default): long lists scroll, long screens come in pages, and a screen too short for everything gives up its spacing and puts its keys on fewer lines before anything is cut off.

### Keys in every program

The same rules in every program of the suite, and every screen shows its keys in brackets, like `[q]`: a letter (or a number in a list of 9 or fewer) acts the moment you press it, `[q]` or `[Esc]` goes back or quits, `[Q]` (Shift+q) quits to the terminal from any screen (inside a program it closes the launcher too), `[Enter]` only finishes something you typed (a number above 9, a fret, a chord name), and any key goes on from a screen you've read. Lists of keys go A to Z by what they do, after the main keys (like the answer key in a drill or the arrows in Neck Map Generator) and with quit last, and every screen's title is in the middle at the top. The Key, Position and Chord of the Day have their own colors wherever a program names them: the key light blue, the position pink, the chord yellow (the color every chord name has).

Every program still runs on its own from its folder, and it runs the same way from the launcher: it starts in its own folder, in its own process, so its settings files end up where they always do. If a program crashes, the launcher says so and waits, so you can read the error. Ctrl+C in a program only stops that program.

## How the menu finds the programs

Every folder next to `launcher.py` that has a `program.json` in it is in the menu. This is the Guitar Fretboard Trainer's:

```json
{
    "name": "Guitar Fretboard Trainer",
    "description": "Timed drills you play on the guitar: scales, arpeggios, theory, metronome",
    "run": "fretboard_trainer.py",
    "order": 2,
    "also": [
        {
            "name": "Daily Practice Plan",
            "description": "Today's key, position, triads and chord of the day, on the neck",
            "args": ["plan"],
            "order": 1
        }
    ]
}
```

| Key | |
| --- | --- |
| `name` | What the menu calls it. Required. |
| `run` | The file to start, inside that folder. Required. A `.py` file runs with the same Python as the launcher. |
| `description` | One line shown next to the name. Optional. |
| `order` | Its place in the menu, lowest first. Optional: programs without one go after the numbered ones, A to Z. |
| `args` | Words to start it with. Optional: `["plan"]` runs `fretboard_trainer.py plan`. |
| `also` | More menu items from the same folder, each with its own `name`, `description`, `args`, `order` and `key` (and `run`, if it starts another file). Optional. |
| `key` | A letter that opens it too, besides its number, not shown in the menu: the letter the programs already use for it (`"m"` for the Metronome, `"c"` for Daily Practice Plan). Optional; never `q`, which quits. |

`launcher.py` never needs editing. The menu is built fresh every time it's shown, and if a `program.json` has a typo or points at a file that isn't there, the menu lists that folder under "Left out of the menu" with what's wrong.

### Adding a program to the suite

1. Give the program its own repo, with a `program.json` in it.
2. In this repo, add it as a submodule, then commit and push:

```
git submodule add -b main https://github.com/yeahcaster/NEW-REPO.git new_folder_name
```

The menu picks it up.

## Programs that work together

Guitar Fretboard Trainer (with Daily Practice Plan in it) and Neck Map Generator share the same key of the day. The trainer's menu shows today's plan (key, position, triad strings, and the chord of the day with where it comes from) and its position drills suggest today's position; Neck Map Generator's `[d]` key jumps to today's key and `[c]` to today's chord on it, and so does `[t]` in the trainer's Explore. Each program still works it out by itself, so each one still runs on its own. The chord of the day is built on the same note in all four of Daily Practice Plan's modes (natural minor's v is the relative major's iii, harmonic minor raises its 7th, and melodic minor its 6th and 7th).

Guitar Fretboard Trainer, Neck Map Generator and Metronome have the same metronome, word for word: the code between the lines `# ======== METRONOME: ...` and `# ======== END OF METRONOME ========` is copied into each, so each program still runs on its own. A change made in one gets copied to the others. The same goes for the 24 Segovia Scales in Guitar Fretboard Trainer (drill 39, Explore and Daily Practice Plan) and Neck Map Generator (between `# ======== SEGOVIA SCALES: ...` and `# ======== END OF SEGOVIA SCALES ========`), and for the chord homes in both, every scale a chord fits inside, for the `Also inside:` line under a chord drawn on a scale (between `# ======== CHORD HOMES: ...` and `# ======== END OF CHORD HOMES ========`).

[`sync_check.py`](sync_check.py) checks all of that: that the programs agree on the day (same start date and keys) and on its colors, that Neck Map Generator's chord tone colors are Guitar Fretboard Trainer's own codes, that the metronome code, the Segovia scales and the chord homes are the same everywhere, and that each program's version in its code (the one it shows on screen) is the top row of its README's version table. Run it yourself with `python sync_check.py` (on GitHub it runs before the release zip is built, when that's switched on).

[`selftest.py`](selftest.py) is for whoever works on the programs (it isn't in the zip). It builds every card of every drill and checks it shows only its chord's or scale's notes, checks the theory (keys, scales, the diatonic chords, every arpeggio shape), the data files and the drill renames, that the trainer and Neck Map Generator read each other's chord and scale names, and runs every drill, its study mode, Mix, Review and every screen of each program on scripted keys at different window sizes. Everything runs on copies in a temp folder, so your practice data is never touched. `python selftest.py` runs it all (a few minutes), `--quick` the fast checks, `--data DIR` the trainer's checks on a copy of the practice data in DIR, `--seed N` other random keys for the sessions (a few runs cover more). Or double-click [`run_selftest.py`](run_selftest.py): it runs the whole self-test with that computer's own Python (Windows or Mac) and saves what it printed in `selftest_report.txt`. On GitHub it runs after the sync check.

## Staying up to date

This repo points at a specific version of each program. The [Update programs and build the download](.github/workflows/update-and-build.yml) workflow moves every program up to the newest version in its own repo, commits that here, checks that the programs still agree (`sync_check.py`) and pass the self-test (`selftest.py`), and rebuilds the release zip. It's switched off for now, while the program repos are private (this repo's own token can't read them); the file says how to turn the daily and on-change runs back on. Until then, the release zip is built with `share/make_share.py` and uploaded by hand; the one there now is from Dec 20, 2026 (launcher 1.10, Guitar Fretboard Trainer 1.92, Neck Map Generator 1.32, Metronome 1.11, Random Key Generator 7.4).

GitHub turns off daily workflows in a repo that has had no commits for 60 days. If that happens, it emails you, and the same Actions page has a button to turn it back on.

## Sharing it

The READMEs here are for whoever works on the programs. To give the suite to someone, the zip gets READMEs for players instead: [`share/make_share.py`](share/make_share.py) turns a built Guitar-Practice-Suite folder into the one to share. It puts [`share/README.txt`](share/README.txt) in place of this README (what the programs are for, how to set them up, a first time through), takes the developer parts out of each program's README.md (Part of the Guitar Practice Suite, the private download line, Versions, Neck Map Generator's website comparison and checks, old names and version notes, with links to the repos pointing to the programs' folders instead), and leaves out `sync_check.py` and the self-test. If a README changes so that one of its changes can't find its text, it stops and says which, and it checks that no developer words are left. The workflow runs it before it zips.

```
python3 share/make_share.py Guitar-Practice-Suite
```

## License

All rights reserved (see [LICENSE](LICENSE)). You can download it and use it for your own practice, but not share, publish or sell it, or a changed version of it, without permission.

## Versions

Each version is a commit in this repo's history. Click a file link to see or download the launcher as it was at that version.

| Version | Date | What changed | File |
| --- | --- | --- | --- |
| 1.11 | Dec 22, 2026 | Opening a program says so right away (`Opening Guitar Fretboard Trainer...`), so the blank window while it loads doesn't look like a crash, and the launcher starts each program as a module, so Python keeps its compiled copy and doesn't read the whole file again every time (the trainer opens about 0.3 s faster). In the programs: Guitar Fretboard Trainer 1.104 to 1.107 (no keys on the row over the space bar, a settings screen, shuffle off or on, the mode stacked under the key, the Spelling drills, shorter drill names), Neck Map Generator 1.33, Metronome 1.12 and Random Key Generator 7.5 (`[Tab]` starts and stops the metronome) | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/93173e66119bd3e680cd9e1aca45b3d22b6cf77a/launcher.py) |
| 1.10 | Dec 20, 2026 | The opening's shape changes every day: the chord of the day's arpeggio, in the same place on the neck. The neck drops in from the top, a little faster, and the title fades in from black. In the programs: Guitar Fretboard Trainer 1.92 (`fretboard_trainer.py logo`) | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/80bdcde6daa9cac6335678d3a232338a72face8e/launcher.py) |
| 1.9 | Dec 20, 2026 | The opening's pentatonic box stays on the neck when the title comes up. In the programs: Guitar Fretboard Trainer 1.90 and Neck Map Generator 1.32 (`[Shift+↑/↓]` does what `[PgUp]` `[PgDn]` do) | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/3159283a2636524f32a3ca4e0eb6e36dc0bac7f6/launcher.py) |
| 1.8 | Dec 15, 2026 | An opening when the launcher starts (about 3 seconds, any key skips it, a program's key opens it right away): a neck draws itself, plays the A minor pentatonic box, and the title comes up. `[a]` About: every program's version, who made it, and the thanks. In the programs: Guitar Fretboard Trainer 1.87, Neck Map Generator 1.31, Metronome 1.11, Random Key Generator 7.4 | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/13beb4d697d9/launcher.py) |
| 1.7 | Nov 28, 2026 | `run_selftest.py`: double-click it to run the self-test with the computer's own Python (it passes on Windows), and it saves what it printed in `selftest_report.txt`. `selftest.py` also checks Daily Practice Plan's rounds, the trainer's daily backup, that Review's cards count in their own drills, that Keys drills 1 and 2 are always mixed, and that `sync_check.py`'s Today line is the trainer's. In the programs: Guitar Fretboard Trainer 1.74, Neck Map Generator 1.29, Metronome 1.10, Random Key Generator 7.4 | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/caf544566c7a/launcher.py) |
| 1.6 | Nov 27, 2026 | `selftest.py`, for whoever works on the programs (not in the zip): every card of every drill, the theory, the data files, and each program run on scripted keys at different window sizes, on copies in a temp folder. In the programs: Guitar Fretboard Trainer 1.61 (`Cm(maj7)`, Settings held to a range, clearer Explore errors), Neck Map Generator 1.22 (`Cø7` and `CΔ`, slash chords) | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/a28c42cc1f83/launcher.py) |
| 1.5 | Nov 22, 2026 | `[c]` opens Daily Practice Plan and `[m]` the Metronome, not shown in the menu (`key` in `program.json`). In the programs: Guitar Fretboard Trainer 1.39 (help sorted by option or key, Settings and Stats as tables, today's time under a card, the metronome in Daily Practice Plan), Neck Map Generator 1.15 (help sorted by option or key) | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/3f9c77ba99d7/launcher.py) |
| 1.4 | Nov 21, 2026 | The launcher clears the screen only in a real terminal (not in IDLE). In the programs: Guitar Fretboard Trainer 1.25 (the Logbook in Stats, the name under the empty board, cards in time sound like the metronome, smooth scrolling), Neck Map Generator 1.9 (Segovia Scales in an 80-column window) | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/25ebd78bb513/launcher.py) |
| 1.3 | Nov 19, 2026 | Daily Practice Plan is part of Guitar Fretboard Trainer 1.17 now (no `daily_practice_plan` folder), and its menu item opens the trainer straight on it; `program.json` can add more menu items (`also`) and start a program with words after it (`args`) | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/5823675533d4/launcher.py) |
| 1.2 | Nov 19, 2026 | In the programs: Guitar Fretboard Trainer 1.16 (ranks 6 and 7, drill 5's Play line, missed cards back before their round is over), Daily Practice Plan 2.8, Neck Map Generator 1.6 (`[Tab]` fills in names) | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/579773ec29e6/launcher.py) |
| 1.1 | Nov 19, 2026 | The 24 Segovia Scales in three programs, word for word the same (sync_check.py checks them): Guitar Fretboard Trainer 1.15 (drill 32, and Explore), Daily Practice Plan 2.7 and Neck Map Generator 1.5 (`[g]`) | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/70af029cdf39/launcher.py) |
| 1.0 | Nov 19, 2026 | Neck Map is now Neck Map Generator (in the `neck_map_generator` folder). In the programs: Daily Practice Plan 2.6, Guitar Fretboard Trainer 1.14, Neck Map Generator 1.3, Random Key Generator 7.2, Metronome 1.5 | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/71678a0fdf01/launcher.py) |
| 0.9 | Nov 18, 2026 | Fretboard Generator is now Neck Map (in the `neck_map` folder), so "Fretboard" is only in the trainer's name; the menu just says `Open:`. In the programs: Guitar Fretboard Trainer 1.8 (its menu grouped by family: keys and scales, arpeggios, chords; cards that line up their labels; answers with the degrees over the notes), Neck Map 1.0 | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/a4c4c6909fce/launcher.py) |
| 0.8 | Nov 18, 2026 | The Key, Position and Chord of the Day in the same colors in every program, and the sync check makes sure of it; the programs' names written with spaces on this page. In the programs: Guitar Fretboard Trainer 1.7 (an empty fretboard on the question, cards in time on `[i]`, `[c]` opens Daily Practice Plan), Fretboard Generator 0.9, Metronome 1.2 (its screen in a box), Daily Practice Plan 2.2 | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/c1e3916a8c91/launcher.py) |
| 0.7 | Nov 18, 2026 | The menu in the middle of the window, with the title centered and room between programs. In the programs: titles centered, keys A to Z by what they do, and a tempo you can type for the shared metronome (Guitar Fretboard Trainer 1.6, Fretboard Generator 0.8, Metronome 1.1, Daily Practice Plan 2.1, Random Key Generator 7) | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/ed6fe4a6781f/launcher.py) |
| 0.6 | Nov 18, 2026 | New names (Daily Practice Plan, Guitar Fretboard Trainer, Random Key Generator), Metronome joins the suite, the sync check also checks that the shared metronome code is the same in every program, keys in brackets on the menu | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/4895460bd7d1/launcher.py) |
| 0.5 | Nov 18, 2026 | The sync check also checks that each program's version matches its README | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/f99dc8746845/launcher.py) |
| 0.4 | Nov 17, 2026 | Today's Plan (was Daily Practice) and Random Key Machine (was Random Scale Machine): new folder and file names | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/c1616dfb7a15/launcher.py) |
| 0.3 | Nov 17, 2026 | Q in any program closes the launcher too: a program that ends with exit code 20 sends you straight back to the terminal | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/47f27ea2531f/launcher.py) |
| 0.2 | Nov 16, 2026 | Any key after a program error; the same keys in every program; sync check covers the chord of the day | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/c3e83f8fa820/launcher.py) |
| 0.1 | Nov 15, 2026 | First version: a menu built from each program's program.json, the four programs as submodules, a daily update and a release zip with everything in it | [launcher.py](https://github.com/yeahcaster/Guitar-Practice-Suite/blob/98832c67ac75/launcher.py) |
