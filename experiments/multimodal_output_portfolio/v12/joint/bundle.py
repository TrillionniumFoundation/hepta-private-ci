"""Create a standalone synthetic CPU script from the public pieces."""
from pathlib import Path

root = Path(__file__).resolve().parent
source = (root / "train.py").read_text().split('if __name__ == "__main__":')[0]
for old, new in [
    ("def fit(seed, mode, train):", "def fit(seed, mode, train, active_risk):"),
    ("loss = risk +", "loss = int(active_risk)*risk +")
]:
    assert source.count(old) == 1
    source = source.replace(old, new)
print(source + (root / "stopping.py").read_text(), end="")
