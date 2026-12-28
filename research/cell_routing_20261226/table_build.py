"""Switch only the update rule. Reuse the exact word ABI, scoring and rollout functions."""
from hashlib import sha256
from pathlib import Path
import sys

from signed_build import build, check

ROOT = Path(__file__).resolve().parent
BASE = "ddac46889918575f9ef810637e6c9b8c6063fbcdfb5d7e99bb4c6143a5664d1e"


def assemble():
    original = (ROOT/"native_train.hepta").read_bytes()
    check(sha256(original).hexdigest()==BASE, "word entry")
    header = original[:original.index(b"fn learn_all(")]
    header = header.replace(b"cell_word_online_v1", b"cell_word_table_v1")
    dot = original[original.index(b"fn dot_product("):original.index(b"fn train_one(")]
    decode = original[original.index(b"fn rollout("):]
    return header + (ROOT/"table_core.hepta").read_bytes() + dot + decode


if __name__=="__main__":
    tool,compiler,probe,helpers,output = (Path(s).resolve() for s in sys.argv[1:])
    entry = output.with_suffix(".hepta")
    with entry.open("xb") as sink:
        sink.write(assemble())
    build(tool, compiler, probe, helpers, output, entry)
