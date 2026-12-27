"""Exercise the queue through its public command, including output order."""

from pathlib import Path
import subprocess
import sys


def main():
    for slugs in (["sun", "rain"], ["sun", "rain", "sun"]):
        actual = subprocess.check_output(
            [sys.executable, "main.py", *slugs],
            cwd=Path(__file__).parent,
            text=True,
        ).strip()
        if actual != "sun rain":
            print(f"FAIL expected sun rain but got {actual}")
            return 1
    print("PASS order and duplicate checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
