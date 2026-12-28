"""Change only the two negative-step constants in the original BP kernel."""
from hashlib import sha256
from pathlib import Path
from struct import pack,unpack
import sys

PIN="5f99628ea078a51b37c5f9061efa0d10bf2d3bdf80187bb52f985c36e28fe1b1"


def code(denominator):
    src=Path(__file__).with_name("context_train.hepta").read_bytes()
    if sha256(src).hexdigest()!=PIN or denominator not in (4,8,16):
        raise ValueError("base or rate")
    old=b'move_minus_lr:u64 = const() {"value":13808036457517940736}'
    word=unpack("<Q",pack("<d",-1./denominator))[0]
    if src.count(old)!=2:
        raise ValueError("optimizer")
    return src.replace(old,old.replace(b"13808036457517940736",str(word).encode("ascii")))


if __name__=="__main__":
    sys.stdout.buffer.write(code(int(sys.argv[1])))
