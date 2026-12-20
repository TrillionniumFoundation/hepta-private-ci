"""Recompute saved four-combination confirmation risks without training.

This extends the primary cold verifier using the same saved model trajectories
and confirmation labels. Gate and prequential labels are still unretained.
"""

import argparse
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np

try:
    from . import joint_continual_verify as core
except ImportError:
    import joint_continual_verify as core


def split_margins(model, data):
    semantic = model["cell"].head.predict(data["features"])
    temporal = model["kernel"]._model.forward(
        data["episodes"], np.zeros((len(semantic), 1))
    )
    return semantic[:, 1] - semantic[:, 0], temporal[:, 1] - temporal[:, 0]


def recompute(source, candidate, data):
    m0, q0 = split_margins(source, data)
    m1, q1 = split_margins(candidate, data)
    risks = []
    for mem, pred in ((m0, q0), (m1, q0), (m0, q1), (m1, q1)):
        signed = np.where(data["labels"] == 1, -(mem + pred), mem + pred)
        risks.append(float(np.mean(np.logaddexp(0.0, signed))))
    interaction = risks[3] - risks[1] - risks[2] + risks[0]
    bound = float(np.mean(np.abs((m1 - m0) * (q1 - q0)))) / 4
    core.require(
        np.isfinite(risks + [interaction, bound]).all()
        and abs(interaction) <= bound + 1e-10,
        "recomputed logistic interaction bound failed",
    )
    return dict(nll=risks, interaction=interaction, bound=bound)


def check(actual, wanted):
    core.require(
        set(actual)
        == {"release_batch", "task", "family", "nll", "interaction", "bound"},
        "interaction fields differ",
    )
    for key in ("nll", "interaction", "bound"):
        core.near(actual[key], wanted[key], "interaction " + key + " differs")


def verify(root, source, require_confirmation=False):
    primary = core.verify(root, source, require_confirmation)
    protocol = core.read(root / "PROTOCOL.json")["protocol"]
    seal = core.read(root / "SEALED_MODELS.json")
    case_counts = []
    for case in seal["cases"]:
        seed, rho = case["seed"], case["rho"]
        directory = root / f"{seed}-{rho}"
        record = core.read(directory / "CONFIRMATION.json")
        model_rows = {row["name"]: row for row in case["models"]}
        restored, panels, count = {}, {}, 0
        for arm in protocol["arms"]:
            for actual in record["arms"][arm]["interactions"]:
                batch, task = actual["release_batch"], actual["task"]
                family = protocol["confirmation_families"].index(actual["family"])
                key = (task, family)
                if key not in panels:
                    with np.load(
                        directory / f"confirmation-{task}-{family}.npz",
                        allow_pickle=False,
                    ) as data:
                        panels[key] = {name: data[name] for name in data.files}
                pair = []
                for tag in ("source", "candidate"):
                    name = f"{arm}-{batch}-{tag}"
                    if name not in restored:
                        restored[name] = core.restore(
                            directory / "models", model_rows[name], protocol, seed
                        )
                    pair.append(restored[name])
                check(actual, recompute(pair[0], pair[1], panels[key]))
                count += 1
        case_counts.append(dict(seed=seed, correlation_index=rho, panels=count))
    core.require(
        primary["input_sha256"]
        == {
            str(p.relative_to(root)): core.sha(p)
            for p in root.rglob("*")
            if p.is_file()
        },
        "input artifacts changed during interaction verification",
    )
    core.require(
        all(
            core.sha(source / "scripts" / name) == value
            for name, value in primary["source_manifest"].items()
        ),
        "frozen replay source changed",
    )
    return dict(
        status="VERIFIED",
        primary=primary,
        interaction_panels=sum(row["panels"] for row in case_counts),
        cases=case_counts,
        primary_verifier_sha256=core.sha(Path(core.__file__)),
        inferential_claims=False,
        limits="Saved confirmation primary, phase, row and four-combination interaction risks recomputed. Training/gate receipts checked; gate/prequential labels remain unretained. No training replay, label custody or physical-total-cost proof.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--require-confirmation", action="store_true")
    args = parser.parse_args()
    root, source, output = (
        args.run.resolve(),
        args.source.resolve(),
        args.output.resolve(),
    )
    core.require(
        not output.is_relative_to(root) and not output.exists(),
        "output must be new and outside the run",
    )
    started = time.perf_counter()
    try:
        result = verify(root, source, args.require_confirmation)
    except Exception as error:
        result = dict(status="REJECTED", error=f"{type(error).__name__}: {error}")
    result.update(
        verifier_sha256=core.sha(Path(__file__)),
        python=platform.python_version(),
        numpy=np.__version__,
        wall_seconds=time.perf_counter() - started,
    )
    with output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
    print(
        json.dumps({k: v for k, v in result.items() if k not in ("primary", "cases")})
    )
    return 0 if result["status"] == "VERIFIED" else 1


if __name__ == "__main__":
    sys.exit(main())
