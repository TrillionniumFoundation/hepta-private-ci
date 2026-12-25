"""Same validation rule across additive, product, gated, residual and recurrent controls."""

from hashlib import sha256
from pathlib import Path
import json
from check_restart_char import check_rows
from restart_pair_package import build


def validate():
    assert (
        sha256(build().encode()).hexdigest()
        == "37490d698c89ddb2fd72470cb001c1069d29d7f8b35aa7986f808b2073de12e6"
    )
    data = Path("pair_t4.json").read_bytes()
    assert data.endswith(b"\n") and len(data) == 102826
    assert (
        sha256(data[:-1]).hexdigest()
        == "e3b15e8678bb739b7da166d0a2013d8099d075844a40dda7cb5536289d9f7927"
    )
    obj = json.loads(data)
    sizes = {"zshift": 31585, "gru": 31569, "attn": 31745}
    for mode in ("add", "mul", "plus"):
        for channel in ("tanh", "z", "zt", "point"):
            sizes[mode + "_" + channel] = 31651 if mode == "add" else 31615
    sizes["add_lif"] = 31651
    sizes["mul_gate"] = 31615
    check_rows(obj, sizes, [127, 239, 347])
    values = {
        k: sum(a["history"][a["epoch"]]["valid"] for a in obj["results"] if a["kind"] == k) / 3
        for k in sizes
    }
    assert all(a["epoch"] == 3 and max(a["checks"]) == 0.0 for a in obj["results"])
    for group in (
        list(sizes),
        [k for k in sizes if "_" in k],
        [k for k in sizes if k.endswith("_z")],
    ):
        print("selected", min(group, key=values.get))
    assert min(values, key=values.get) == "gru"
    assert min((k for k in values if k.endswith("_z")), key=values.get) == "mul_z"


if __name__ == "__main__":
    validate()
