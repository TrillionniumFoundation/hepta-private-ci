"""Generate a scoped offline example from the already tested Hepta life-cycle driver."""
from hashlib import sha256
from pathlib import Path
import sys

SOURCE = "0e492a88e76c43b0af630ab6b9971be9b6e07f0e0843c05ff6212a57739c8a0c"
HOST = "dc55b0baa8bbcc36c60da2e4a41211b7dfcd1dcfea9c806e0cd16aba00584d35"
VOCAB = "ecd18724d5bb54b8473a274eaac766a586f551d4d083a1d52a494da6c49329f8"
HERE = Path(__file__).resolve().parent


def source():
    raw = (HERE/"native_life.rs").read_bytes()
    if sha256(raw).hexdigest()!=SOURCE or sha256((HERE/"native_life.py").read_bytes()).hexdigest()!=HOST:
        raise ValueError("base")
    edits = [
        ("Offline public prefix example.","Synthetic set membership, one view and one tool per Cell."),
        ('d("first-tool-vs-reply")','d(&format!("tool-membership:{}", self.domain))'),
        ('d("public-prefix-first64-little-endian")',
         'd(&format!("vocab:'+VOCAB+':stride4:{}", self.domain))'),
        ('"binary-readout"','"view-membership"'),
        ('"public-fixture"', '"public-synthetic-books"'),
        ('!matches!(s.domain.as_str(), "retail" | "airline")',
         """!matches!(s.domain.split('-').collect::<Vec<_>>().as_slice(),
           ["books","gold" | "script" | "free" | "once" | "single", "0" | "1" | "2" | "3", "A" | "B" | "C" | "D"])"""),
    ]
    text = raw.decode()
    for a,b in edits:
        if text.count(a)!=1:
            raise ValueError("edit "+a)
        text = text.replace(a,b)
    return text


if __name__=="__main__":
    with Path(sys.argv[1]).open("x") as f:
        f.write(source())
