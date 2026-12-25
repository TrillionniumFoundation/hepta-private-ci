"""Standalone data-free T4 check of the refreshed model. Never submits a HAR run."""

from pathlib import Path

for name in ("paired", "feedback"):
    for line in Path(name + ".py").read_text().splitlines():
        if line.startswith('if __name__ == "__main__"'):
            break
        if line.startswith("from paired import"):
            continue
        if line.startswith("CURVE = "):
            line = "CURVE = " + Path("curve.json").read_text().strip()
        print(line)
print(
    'Path("feedback.json").write_text(json.dumps(check_feedback("cuda"),allow_nan=False,indent=2))'
)
