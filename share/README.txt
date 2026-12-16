GUITAR PRACTICE SUITE
=====================

Five practice programs for the guitar, with one menu that opens them. They run in a
terminal window on Windows, a Mac or Linux, and they're made for practicing with the
guitar in your hands: they tell you what to play, show you where it is on the neck,
and keep track of how you're doing.

They're for players who know some scales and chord shapes but keep landing in the
same boxes and the same keys, and want to know the whole neck: every scale, mode and
arpeggio in every key and position, and the theory behind them.


WHAT'S IN IT
------------

  Daily Practice Plan        What to work on today: a key, a position on the neck,
                             the strings for triads, and a chord of the day drawn on
                             the neck. The same all day, something new tomorrow.

  Guitar Fretboard Trainer   Timed drills you play: it names something to play (A
                             Dorian from the 5th string, the iii chord of Eb as an
                             arpeggio), counts down while you find it and play it,
                             then shows the answer on a fretboard diagram. It keeps
                             track of what you miss and how fast you are, so the
                             next session starts where you need it. Daily Practice
                             Plan is part of it.

  Neck Map Generator         Any scale or chord on the whole neck, with the chords
                             that fit it, to keep on screen while you play.

  Random Key Generator       All 12 keys in a random order, for taking any exercise
                             through every key: one at a time when you press a key,
                             or a new one every few seconds.

  Metronome                  Tempo, beats and rhythms, tap tempo and volume.


SETTING IT UP
-------------

1. Install Python 3 if the computer doesn't have it. It's free, and it's the only
   thing to install.
     Windows:  install the Python Install Manager, from the Microsoft Store or from
               python.org/downloads. Then open Windows Terminal and type python:
               the first time, it may ask a few setup questions, then it installs
               the newest Python.
     Mac:      the macOS installer from python.org/downloads.
     Linux:    it's usually there already (python3).

2. Unzip Guitar-Practice-Suite.zip somewhere you'll keep it, like Documents. Keep
   the folders inside it together.

3. Start it.
     Windows:  double-click launcher.py in the Guitar-Practice-Suite folder. It
               opens in a console window. If it opens in a text editor instead,
               right-click it, then Open with, then Python. Or right-click inside
               the folder, pick Open in Terminal, and type:  py launcher.py
     Mac:      open Terminal, type cd and a space, drag the Guitar-Practice-Suite
               folder onto the Terminal window, press Return, then type:
               python3 launcher.py
     Linux:    in a terminal, in the folder:  python3 launcher.py

4. Make the window big. Everything works at 80 x 24 (characters by lines), but
   120 x 40 or bigger shows everything at once. Windows Terminal: Settings,
   Startup, Launch size. Mac Terminal: drag the window's corner, or Settings,
   Profiles, Window.

The programs need a real terminal window for their colors and one-key controls. A
Python editor like IDLE won't do.


USING IT
--------

It starts with a short opening, about 3 seconds; any key skips it. Then the menu
lists the programs by number. Press one to open it. When you quit a program,
you're back at the menu. [a] on the menu is About: each program's version and the
credits.

The keys work the same way in every program:

  - Each screen shows its keys in brackets, like [q]. Press the key: most act right
    away, with no [Enter].
  - [q] or [Esc] goes back, or quits. [Q] (Shift+q) quits everything, from any
    screen.
  - [Enter] finishes something you typed, like a number above 9 or a chord name.
  - [?] shows all the keys in Guitar Fretboard Trainer and Neck Map Generator.

A good first time through:

1. Daily Practice Plan [1]: today's key, position and chord, and the chords in the
   key. [q] goes back.

2. Guitar Fretboard Trainer [2]: type a drill's number and press [Enter]. Its start
   screen says what the drill is: press [space] to start. Each card says what to
   play and counts down while you find it and play it, then shows the answer on the
   fretboard. Press [space] if you got it or [m] if you missed it, and [Enter] for
   the next card. [p] pauses, [?] shows every key, and [q] stops (it remembers where
   you were). Good drills to start with: 1 Key Signatures, 4 Shapes in the Same
   Position (the pentatonics), 5 The 7 Modes and 12 The Arpeggio Shapes. Once you've
   played a few, 38 Mix, Picked for You (at the bottom of the list) deals the cards
   and drills you need most.

3. Neck Map Generator [3]: press [Enter], type a scale or chord (A dorian, Gm7, Bb
   major) and press [Enter], and it's drawn on the whole neck. [z] and [x] put the
   scale's chords on it one at a time.

4. Random Key Generator [4]: [space] for the next key, [a] to have them come on
   their own.

5. Metronome [5]: [space] starts and stops it, [←] [→] change the tempo, [t] taps
   it.


SOUND
-----

The metronome clicks on Windows. On a Mac or Linux the beat shows on the screen,
with no sound.


YOUR PRACTICE
-------------

Each program keeps its settings in its own folder, and Guitar Fretboard Trainer
keeps your progress and every card you've played there too. Nothing goes online.

Every day the trainer backs up your progress, history and settings, in
fretboard_trainer/backups: the last 14 days and the first of each month. To keep a
copy off the computer too, set backup_folder in its Settings ([o] on its menu) to a
folder that syncs, like one in OneDrive, Google Drive or Dropbox.

To move to another computer, copy the whole Guitar-Practice-Suite folder.


MORE
----

Each program's folder has a README.md with everything about it: every drill, key
and setting. It opens in any text editor (a Markdown viewer shows its pictures too).

If something looks wrong:
  - Squeezed or cut off: make the window bigger.
  - Odd characters, or no colors on Windows: use Windows Terminal (it comes with
    Windows 11, and it's free in the Microsoft Store for Windows 10).
  - "python" isn't found on Windows: install the Python Install Manager (step 1 of
    Setting it up), then open a new terminal window and try again.


LICENSE
-------

All rights reserved (see LICENSE). If you were given access, you can use it for your
own practice, but not share, publish or sell it, or a changed version of it, without
permission.
