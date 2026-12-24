"""Review the linker inputs and both HIA class-addition runs without a compiler."""

from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

FILES = {
    "moment_pair.hepta": "13735829a18622d57488d1f6c9cb873e7caf7560bdfc244fb559af0f709876ee",
    "moment_bridge.c": "c022efea4daaa984eb82de9c9d177afc6876cf6b79a7f700ee04214653f76324",
    "hia_moments.py": "4d6ebfc3412ca24e29eca241b4b1f91fbbb5c5e8f4e5c04b6d2ee80b7a2d4e2c",
    "quantized_write.py": "86b492562d028f9f72539e74e7d19418965bcc5ad4a56806aa59224e8b576091",
    "quantized_digits.json": "590828033d71fc0f6a76ce6be3e970b19560484ff6982b86debe8db3833f3ef6",
    "quantized_fashion.json": "8adca8ffe94ac9994dc2e0e11decd9aaddf4b7cfd88e0ebc4697a88586f8dfd3",
}


def main():
    for name, expected in FILES.items():
        assert sha256(Path(name).read_bytes()).hexdigest() == expected
    a = json.loads(Path("hia_moments.json").read_bytes())
    assert a["object"] == "405f54e027cf0b9a261899453ffd7caba05f16807399fc3aea996ba6cc31fb4a"
    assert a["cases"] == 30420 and [s["n"] for s in a["summaries"]] == [83, 531, 65535]
    for s in a["summaries"]:
        d = 8 * s["width"] + 1
        assert (
            s["payload"] == 4 * (d * (d + 1) // 2 + 10 * d) and len(bytes.fromhex(s["hash"])) == 32
        )
    for name in ("digits", "fashion"):
        d = json.loads(Path(f"quantized_{name}.json").read_text())
        ref = json.loads(Path(f"retention_{name}.json").read_text())
        assert d["domain"] == name and d["object"] == a["object"] and d["dataset"] == ref["dataset"]
        assert d["max"] == d["n"] * 65025 and d["n"] == 55000
        assert len(d["parts"]) == 6 and [sum(d["parts"][:3]), sum(d["parts"][3:])] == ref["n"][0]
        assert d["bytes"] == 4 * d["values"] == 547884 and len(bytes.fromhex(d["digest"])) == 32
        assert (
            max(d["relative"]) < 0.001 and min(d[k] for k in ("built", "merged", "reference")) > 0
        )
        assert [r["seed"] for r in d["results"]] == [11, 37, 83, 127, 211]
        for method in ["training_only", "both"]:
            same = 0
            for r, t in zip(d["results"], ref["results"], strict=True):
                assert r["seed"] == t["seed"] and r["residual"] < 1e-8
                row = r[method]
                assert len(bytes.fromhex(row["pred"])) == 32
                for k, n in zip(("valid", "test"), ref["n"][1:], strict=True):
                    assert all(0 <= u <= m for u, m in zip(row[k], n, strict=True))
                if row["pred"] == t["scores"]["merged"]["pred"]:
                    assert row["test"] == t["scores"]["merged"]["test"]
                    same += 1
            print(
                name,
                method,
                "accuracy",
                mean(sum(r[method]["test"]) for r in d["results"]) / 100,
                "identical to unquantized",
                same,
            )


if __name__ == "__main__":
    main()
