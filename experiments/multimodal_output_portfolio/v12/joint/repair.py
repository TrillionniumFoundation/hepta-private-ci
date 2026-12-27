"""Build the positive-coordinate model and use independent confirmation draws."""
from pathlib import Path
import sys

path = Path(__file__).resolve().parent
raw = (path/"train.py").read_text()
init = """
@torch.no_grad()
def initialize_positive(heads, rows):
    # Estimate log row contributions and relative log column contributions
    # on available cells only. All anchors here are observed training labels.
    seen, ys = rows
    for m in (2,3):
        assert torch.all(ys[m] > 0)
        complete = torch.full((64, ys[m].shape[-1]), torch.nan)
        complete[seen] = ys[m].log()
        table = complete.unflatten(0, (4, 4, 4))
        columns = (table - table[:, :1]).nanmean(0, keepdim=True)
        rows_fit = (table - columns).nanmean(1, keepdim=True)
        heads.u[m].copy_(rows_fit)
        heads.v[m].copy_(columns)

"""
for old, new in [
    ("z = u * v", "z = (u + v).exp()"),
    ("def fit(seed, mode, train):", init+"def fit(seed, mode, train):"),
    ("    warm = {", "    initialize_positive(net.heads, rows)\n    warm = {"),
    ("14073031", "14073231"), ("14073032", "14073232"),
]:
    assert raw.count(old) == 1
    raw = raw.replace(old, new)
if "--stop" in sys.argv:
    raw = raw.split('if __name__ == "__main__":')[0]
    raw = raw.replace("def fit(seed, mode, train):","def fit(seed, mode, train, active_risk):")
    raw = raw.replace("loss = risk +","loss = int(active_risk)*risk +")
    raw += (path/"stopping.py").read_text().replace("14073131","14073331").replace("14073132","14073332")
print(raw, end="")
