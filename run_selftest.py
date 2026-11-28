"""Double-click this to run the self-test (selftest.py) with this computer's own Python,
on Windows or a Mac. What it prints also goes in selftest_report.txt, next to it, and the
window waits for Enter at the end. Anything after the name goes to selftest.py:
py run_selftest.py --quick"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    report = os.path.join(HERE, "selftest_report.txt")
    print("Running the self-test with this computer's Python (%s). It takes a few minutes...\n"
          % sys.version.split()[0])
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    with open(report, "w", encoding="utf-8") as out:
        p = subprocess.Popen([sys.executable, "-u", os.path.join(HERE, "selftest.py")] + sys.argv[1:],
                             cwd=HERE, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             universal_newlines=True, encoding="utf-8", errors="replace")
        for line in p.stdout:
            print(line, end="")
            out.write(line)
            out.flush()
        p.wait()
    print("\n(saved in selftest_report.txt)")
    try:
        input("Press Enter to close.")
    except EOFError:
        pass
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())
