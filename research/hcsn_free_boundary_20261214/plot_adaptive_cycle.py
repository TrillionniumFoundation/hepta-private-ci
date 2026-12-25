"""Plot retained finite periodic-orbit diagnostics without recomputing science."""
import hashlib
import io
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


HERE = Path(__file__).resolve().parent
source = HERE / "adaptive_cycle_reference_v4.json"
raw = source.read_bytes()
result = json.loads(raw)
assert result["status"] == "pass"
digest = hashlib.sha256(raw).hexdigest()
fig, axes = plt.subplots(1, 3, figsize=(14, 4.4), constrained_layout=True)
colors = ["#697989", "#087e8b"]
for row, color in zip(result["rows"], colors):
    t = np.array(row["phase_times"])
    x = np.array(row["phase_margin"])
    state = np.array(row["phase_states"])
    b = np.array(row["phase_log_boundary"])
    label = ("Fixed" if row["amplitude"] == 0 else "Adaptive")+f"; T={row['last_periods'][-1]:.3f}"
    axes[0].plot(t, x, color=color, label=label, linewidth=2)
    axes[1].plot(x, state[:, 1], color=color, linewidth=2)
    axes[2].plot(t, b*1e3, color=color, linewidth=2)
for axis in axes:
    axis.grid(alpha=.2)
    axis.spines[["top", "right"]].set_visible(False)
axes[0].axhline(0, color="#999999", linewidth=.7, linestyle="--")
axes[0].set(xlabel="Model time", ylabel="Log margin x", title="Repeated crossing of x=0")
axes[0].legend(frameon=False, fontsize=9)
axes[1].set(xlabel="Log margin x", ylabel="Recovery state h", title="Late numerical cycle")
axes[2].set(xlabel="Model time", ylabel="1000 log(B/B0)", title="An independently moving boundary")
fig.suptitle("HCSN adaptive-boundary candidate: finite FP64 diagnosis", fontsize=14)
fig.supxlabel("One retained late cycle per configuration; no interval trajectory certificate", fontsize=10)
svg_buffer, png_buffer = io.BytesIO(), io.BytesIO()
fig.savefig(svg_buffer, format="svg", metadata={"Description": f"Source SHA256 {digest}"})
fig.savefig(png_buffer, format="png", dpi=180, metadata={"SourceSHA256": digest})
plt.close(fig)
svg_bytes = ("\n".join(line.rstrip() for line in svg_buffer.getvalue().decode().splitlines())+"\n").encode()
for name, content in [("adaptive_cycle_v4.svg", svg_bytes), ("adaptive_cycle_v4.png", png_buffer.getvalue())]:
    path = HERE/name
    temporary = path.with_suffix(path.suffix+".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)
(HERE/"adaptive_cycle_plot_identity.json").write_text(json.dumps({"source": source.name,
    "source_sha256": digest, "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "artifacts": {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                  for name in ("adaptive_cycle_v4.svg", "adaptive_cycle_v4.png")},
    "new_scientific_execution": False}, indent=2)+"\n")
