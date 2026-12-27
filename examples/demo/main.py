"""A deliberately unfinished reading queue for the replay."""

import sys


def queue(slugs):
    return list(slugs)


if __name__ == "__main__":
    print(" ".join(queue(sys.argv[1:])))
