"""Actor-level uncertainty conditional on the scripts and fitted models."""

from pathlib import Path
import numpy as np
import pandas as pd


def summarize(root):
    rows = {}
    for panel in ["av", "av_extra"]:
        frame = pd.read_csv(root / (panel + ".csv"))
        grp = frame.groupby(["views", "mode", "method"])
        assert len(frame) == 60 and len(grp) == 36
        key = ["views", "mode", "method", "seed"]
        assert not frame.duplicated(key).any()
        rows[panel] = frame.set_index(key).sort_index()
        print(panel)
        pd.set_option("display.width", 150)
        pd.set_option("display.max_columns", None)
        print(
            (
                100
                * grp[
                    ["known_skill", "novel_skill", "known_to_audio", "novel_to_audio"]
                ].mean()
            ).round(3)
        )
    # The same training/validation samples and seed must give the same checkpoint.
    cols = ["epoch", "parameters"]
    assert rows["av"][cols].equals(rows["av_extra"][cols])
    df = pd.read_csv(root / "av_actors.csv")
    assert len(df) == 264 and df["actor"].nunique() == 11
    means = df.groupby(["views", "mode", "actor"]).skill
    assert (means.size() == 3).all()
    scores = means.mean().unstack(["views", "mode"])
    full = "motion+still+text"
    contrast = {
        "dual-full minus dual-motion": scores[full, "dual"] - scores["motion", "dual"],
        "dual-full minus tanh-full": scores[full, "dual"] - scores[full, "tanh"],
        "dual-full minus transformer-full": scores[full, "dual"]
        - scores[full, "transformer"],
        "dual-motion minus tanh-motion": scores["motion", "dual"]
        - scores["motion", "tanh"],
        "dual-motion minus transformer-motion": scores["motion", "dual"]
        - scores["motion", "transformer"],
    }
    index = np.random.default_rng(85).integers(11, size=(50000, 11))
    for name, diff in contrast.items():
        estimates = diff.to_numpy()[index].mean(axis=1)
        print(
            name,
            "wins",
            int((diff > 0).sum()),
            "pp",
            np.round(
                100 * np.r_[diff.mean(), np.quantile(estimates, [0.025, 0.975])], 3
            ),
        )


if __name__ == "__main__":
    summarize(Path(__file__).parent)
