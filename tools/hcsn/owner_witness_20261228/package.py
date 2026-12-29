"""Produce a portable Python suffix for the existing offline source loader."""
import argparse
import base64
import zlib
from hashlib import sha256
from pathlib import Path


def suffix():
    here = Path(__file__).resolve().parent
    body=(here/'build.py').read_text()+'\n'+(here/'trial.py').read_text()
    body+='\nrun_checked(roots,pins,provided,files,'+repr((here/'guard.rs').read_text())+',materialize,cargo)\n'
    compressed=base64.b64encode(zlib.compress(body.encode(),9)).decode()
    return ('\nimport base64,zlib\nexec(zlib.decompress(base64.b64decode('+repr(compressed)+')))\n').encode()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    path=parser.parse_args().output
    with path.open('xb') as f:
        f.write(suffix())
    print(len(path.read_bytes()), sha256(path.read_bytes()).hexdigest())
