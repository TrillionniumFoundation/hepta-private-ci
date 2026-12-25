"""Package only the pinned price formulas and the memory experiment for a cloud run."""

from pathlib import Path

here = Path(__file__).resolve().parent
price = (here.parent / "quotes.py").read_text().split("def receive(")[0]
price = price.replace(
    "from paired import CENTER, SCALE, RHO", "CENTER,SCALE=0.121,0.086"
)
program = (
    (here / "noise_gpu.py")
    .read_text()
    .replace("from quotes import DQ, Q0, velocity", "")
)
print(price + program)
