from pathlib import Path
import sys

from ..direct_packed.report import main
from .bench import METHODS


if __name__=="__main__":
    main(Path(__file__).resolve().parent,METHODS,sys.argv[1:])
