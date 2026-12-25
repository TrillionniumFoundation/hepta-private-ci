"""Build a single Colab source with the same fixed pricing coefficients as CPU."""

from pathlib import Path

parts = []
for name in ("paired", "write", "sensors", "bench"):
    for line in Path(name + ".py").read_text().splitlines():
        if line.startswith(('if __name__ == "__main__"',)):
            break
        if line.startswith(
            ("from paired import", "from write import", "from sensors import")
        ):
            continue
        if line.startswith("CURVE = "):
            line = "CURVE = " + Path("curve.json").read_text().strip()
        parts.append(line)
print("\n".join(parts))
print('run("cuda", "result.json")')
