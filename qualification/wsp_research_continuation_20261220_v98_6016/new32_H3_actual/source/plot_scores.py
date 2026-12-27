"""Plot already audited H3 saved counts; no scoring/model/tokenizer calls."""
import argparse, hashlib, json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

PIN = "1855c44c0606908825630b1054a533da1e64f64ec417753d8cf9187d08947769"
ARMS = ("parent", "E3", "Adam_C82")
FORMATS = ("train", "qa", "arrow", "word_answer", "capital_field", "capital_instruction")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--audit", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    raw = Path(a.audit).read_bytes()
    assert len(raw) == 104774 and hashlib.sha256(raw).hexdigest() == PIN
    data = json.loads(raw)
    assert data["complete"] and data["checks_completed"] == 297
    out = Path(a.output); out.mkdir(mode=0o700, exist_ok=False)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "svg.hashsalt": "H3-fixed-saved-results-601614"})
    fig, axs = plt.subplots(2, 2, figsize=(13.2, 8.3), constrained_layout=True)
    labels = ["train", "qa", "arrow", "word\nanswer", "capital\nfield*", "capital\ninstruction*"]
    panels = [(axs[0, 0], "Strict first line (primary uses starred formats)", "strict_firstline_exact"),
              (axs[0, 1], "Author-prefix score (secondary)", "correct"),
              (axs[1, 0], "Strict full generation (secondary)", "strict_fullgeneration_exact")]
    arrays = {}
    for ax, title, metric in panels:
        matrix = [[data["author_prefix_scores"][arm + "/" + f]["correct"] if metric == "correct"
                   else data["strict_scores"][arm + "/" + f][metric] for f in FORMATS] for arm in ARMS]
        arrays[metric] = matrix
        im = ax.imshow(matrix, vmin=0, vmax=32, cmap="Blues", aspect="auto", interpolation="nearest")
        ax.set_title(title, loc="left", fontsize=11, pad=10)
        ax.set_xticks(range(6), labels)
        ax.set_yticks(range(3), ["Parent", "E3", "Adam C82"])
        ax.tick_params(length=0)
        for i, row in enumerate(matrix):
            for j, v in enumerate(row):
                ax.text(j, i, str(v), ha="center", va="center", fontsize=12,
                        color="white" if v >= 19 else "#102A43", fontweight="bold")
        for col in (4, 5):
            ax.add_patch(Rectangle((col - .5, -.5), 1, 3, fill=False,
                                   edgecolor="#C35A00", linewidth=1.6))
        for spine in ax.spines.values(): spine.set_visible(False)
        fig.colorbar(im, ax=ax, fraction=.035, pad=.025, ticks=[0, 8, 16, 24, 32], label="Correct / 32")
    ax = axs[1, 1]
    ppl = [data["PPL"][x]["saved_perplexity"] for x in ARMS]
    ax.axhline(ppl[0], color="#6A737D", linewidth=1, linestyle="--", zorder=0)
    for i, (value, color) in enumerate(zip(ppl, ("#69727C", "#1864AB", "#8B4FB5"))):
        ax.scatter(i, value, s=100, color=color, zorder=3)
        ax.annotate(f"{value:.6f}", (i, value), xytext=(0, 11), textcoords="offset points",
                    ha="center", fontsize=11)
    ax.set_xticks(range(3), ["Parent", "E3", "Adam C82"])
    ax.set_xlim(-.45, 2.45); ax.set_ylim(17.30, 17.45)
    ax.set_ylabel("Perplexity (zoomed axis; lower is better)")
    ax.set_title("Same 24 WikiText windows: both edits regress", loc="left", fontsize=11, pad=10)
    ax.grid(axis="y", alpha=.22)
    ax.spines["right"].set_visible(False); ax.spines["top"].set_visible(False)
    fig.suptitle("H3: fixed 32 entities, three existing endpoints\n"
                 "Primary strict-first-line counts: Parent 28/64 · E3 31/64 · Adam 26/64",
                 fontsize=14, fontweight="bold")
    fig.supxlabel("* Predeclared primary formats. Same H2 cohort; not independent confirmation. No population inference.", fontsize=9)
    png, svg = out / "H3_ALL_FORMATS_AND_PPL.png", out / "H3_ALL_FORMATS_AND_PPL.svg"
    fig.savefig(png, dpi=180, metadata={"Description": "Fixed H3 saved results, source SHA " + PIN})
    fig.savefig(svg, metadata={"Date": None, "Description": "Fixed H3 saved results, source SHA " + PIN})
    plt.close(fig)
    manifest = {"schema": "H3-static-figure-source-v1", "audit": {"bytes": len(raw), "sha256": PIN},
                "matrices": arrays, "PPL": dict(zip(ARMS, ppl)), "matplotlib": matplotlib.__version__,
                "new_target_or_scoring_calls": 0, "artifacts": {p.name: {"bytes": p.stat().st_size,
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in (png, svg)}}
    (out / "FIGURE_PROVENANCE.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    print(json.dumps(manifest, sort_keys=True))

if __name__ == "__main__": main()
