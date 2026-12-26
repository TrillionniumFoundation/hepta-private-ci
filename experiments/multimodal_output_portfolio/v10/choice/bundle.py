"""Reconstruct the exact two cloud payloads."""
from pathlib import Path
import sys


def source(provider):
    root=Path(__file__).resolve().parent
    base=(root/"belief.py").read_text()
    if provider=="kaggle":
        return base
    if provider=="colab":
        return base.split('if __name__')[0]+(root/"partial.py").read_text().split("\n",2)[2]
    raise ValueError(provider)


if __name__=="__main__":
    sys.stdout.write(source(sys.argv[1]))
