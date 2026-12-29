"""Copy to the distribution root next to packed/, pred/, drive/, patch/ and tools/."""
from pathlib import Path
from tools.hcsn.stem_host_20261228.cli import main


if __name__=='__main__':
    main(Path(__file__).resolve().parent)
