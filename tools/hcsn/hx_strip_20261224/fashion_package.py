"""A fresh domain with frozen choices and prefix-only normalization."""

from pathlib import Path
import sys

from contract_package import change
from prefix_package import build_prefix

# DATA ADAPTER
import gzip
import struct

SOURCES = {
    "train-images-idx3-ubyte.gz": (
        26421880,
        "3aede38d61863908ad78613f6a32ed271626dd12800ba2636569512369268a84",
    ),
    "train-labels-idx1-ubyte.gz": (
        29515,
        "a04f17134ac03560a47e3764e11b92fc97de4d1bfaf8ba1a3aa29af54cc90845",
    ),
    "t10k-images-idx3-ubyte.gz": (
        4422102,
        "346e55b948d973a97e58d2351dde16a484bd415d4595297633bb08f03db6a073",
    ),
    "t10k-labels-idx1-ubyte.gz": (
        5148,
        "67da17c76eaffca5446c3361aaab5c3cd6d1c2608764d35dfb1850b086bf8dd5",
    ),
}
DATA = [value[1] for value in SOURCES.values()]


def images():
    arrays = []
    for name, (n, digest) in SOURCES.items():
        url = "https://storage.googleapis.com/tensorflow/tf-keras-datasets/" + name
        for attempt in range(3):
            try:
                with urlopen(url, timeout=45) as stream:
                    raw = stream.read(n + 1)
                if len(raw) != n or hashlib.sha256(raw).hexdigest() != digest:
                    raise ArithmeticError("fashion source")
                break
            except (OSError, ArithmeticError):
                if attempt == 2:
                    raise
        data = gzip.decompress(raw)
        size = 60000 if name.startswith("train") else 10000
        image = "images" in name
        dims = (size, 28, 28) if image else (size,)
        header = struct.pack(">I", 2051 if image else 2049) + b"".join(
            struct.pack(">I", v) for v in dims
        )
        if not data.startswith(header):
            raise ValueError(name)
        arrays.append(np.frombuffer(data, dtype=np.uint8, offset=len(header)).reshape(dims).copy())
    x, y, e, z = arrays
    if not ((np.bincount(y) == 6000).all() and (np.bincount(z) == 1000).all()):
        raise ArithmeticError("class counts")
    j, k = train_test_split(np.arange(60000), test_size=5000, stratify=y, random_state=1224)
    return x[j], y[j], x[k], y[k], e, z


BUDGETS = [7, 14, 27, 54, 108]
FASHION = (
    [f"boundary_{a}_{n}" for n in BUDGETS for a in ("write", "bp")]
    + [f"{kind}_write_{n}" for n in (7, 108) for kind in ("affine", "tanh")]
    + ["boundary_full_108", "tanh_full_108"]
)

# BUILD ADAPTER


def build_fashion():
    head = build_prefix()
    adapter = (
        Path(__file__).read_text().split("# DATA ADAPTER\n", 1)[1].split("# BUILD ADAPTER\n", 1)[0]
    )
    code = head[: head.index("def images():")] + adapter + head[head.index("def evaluate(fn,") :]
    i = code.index("    sd, mean = torch.std_mean(values[0]")
    j = code.index("    x = values[0]", i)
    code = code[:i] + """    for i in (0,2,4):
        values[i]=values[i].reshape(-1,8,98)
""" + code[j:]
    i = code.index("        modes = [")
    j = code.index("        random.Random(s).shuffle", i)
    code = (
        code[:i]
        + """        modes = FASHION.copy() if not smoke else ["boundary_write_1","boundary_bp_1","boundary_full_108","tanh_full_108","affine_write_1"]
"""
        + code[j:]
    )
    body = change(
        code,
        [
            (
                '    kind="boundary"\n    source="local"\n    style,count=mode.split("_")',
                '    source="local"\n    kind,style,count=mode.split("_")',
            ),
            (
                "    order=[groups]\n    x = extract(raw)",
                """    if style!="full":
        order=[groups]
    grey,loc=torch.std_mean(raw,correction=0)
    raw=(raw-loc)/grey
    x = extract(raw)""",
            ),
            (
                "        return (extract(q) - center) / sd",
                "        return (extract((q-loc)/grey) - center) / sd",
            ),
            (
                "        for threshold in (90, 95, 96, 97, 98):",
                "        for threshold in (75, 80, 85, 90):",
            ),
            ('with open("prefix.json",', 'with open("fashion.json",'),
        ],
    )
    compile(body, "fashion.py", "exec")
    return body


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_fashion())
