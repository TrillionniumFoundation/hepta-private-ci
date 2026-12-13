"""Emit the self-contained imperfectly shared states CPU experiment."""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent


def source():
    return (ROOT/"belief.py").read_text().split('if __name__')[0]+(ROOT/"sharing.py").read_text().split("\n",2)[2]


if __name__=="__main__":
    sys.stdout.write(source())
