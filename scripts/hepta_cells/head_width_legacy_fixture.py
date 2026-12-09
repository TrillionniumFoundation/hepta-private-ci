"""Emit interoperability fixtures using only the pinned original source tree."""

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def main():
    source, output = map(Path, sys.argv[1:3])
    sys.path.insert(0, str(source / "scripts"))
    from hepta_pred1.models import Model
    from hepta_cells.bundle import Bundle, OPTIONAL, REQUIRED
    from hepta_cells.cfc import CfCModel
    from hepta_cells.component_types import digest
    from hepta_cells.stem_contract import TimeContract, TimedTemporalComponent
    from hepta_cells.temporal import TemporalConfig, TemporalKernel

    output.mkdir(parents=True, exist_ok=False)
    x = np.asarray(
        [[[0.25, 1.0, 0.5], [-0.25, 1.0, 1.0]], [[0.5, 1.0, 0.25], [0.125, 1.0, 0.75]]]
    )
    action = np.asarray([[0.25, -0.25], [-0.125, 0.5]])
    allowed = np.eye(3, dtype=bool)[[0, 2]]
    records = dict(
        source_commit="3ade4c445f1994baae54ef4988320e32a5e3a98a",
        python=sys.version,
        numpy=np.__version__,
        models={},
        temporal={},
        timed={},
        legacy_model_adam_steps=0,
        independent_scientific_tasks=0,
    )
    for kind in ("single_step", "gru", "diag_ssm", "dual_timescale", "cfc"):
        factory = CfCModel if kind == "cfc" else Model
        model = factory(kind, 3, 2, 3, 4, 41)
        constructor = f"constructor-{kind}.npz"
        constructor_sha = model.save(output / constructor)
        model.fit_step(x, action, allowed)
        trained = f"trained-{kind}.npz"
        trained_sha = model.save(output / trained)
        records["legacy_model_adam_steps"] += model.steps
        records["models"][kind] = dict(
            constructor=constructor,
            constructor_sha256=constructor_sha,
            trained=trained,
            trained_sha256=trained_sha,
            config_keys=list(model.config),
        )
        if kind not in ("gru", "diag_ssm", "cfc"):
            continue
        config = TemporalConfig(3, 2, 3, hidden_dim=4, seed=41, kind=kind)
        kernel = TemporalKernel("head-width-legacy-" + kind, config)
        kernel._model = model
        state = kernel.initial_state("legacy")
        for index, observation in enumerate(x[0]):
            state = kernel.observe(
                state, observation, episode_id="legacy", cursor=index
            )
        path = f"temporal-{kind}.npz"
        checksum = kernel.checkpoint(output / path, state)
        records["temporal"][kind] = dict(
            path=path,
            sha256=checksum,
            cell_id=kernel.cell_id,
            config=asdict(config),
            config_sha256=config.sha256,
            state=state,
            weights_sha256=kernel.weights_sha256,
            optimizer_sha256=kernel.optimizer_sha256,
            prediction=kernel.predict(state, action[0], episode_id="legacy").tolist(),
        )
        fields = {name: digest(name) for name in REQUIRED}
        fields.update({name: None for name in OPTIONAL})
        fields.update(
            base=kernel.kernel_sha256,
            heads=kernel.heads_sha256,
            composition=config.sha256,
        )
        component = TimedTemporalComponent(
            kernel,
            Bundle("head-width-legacy-" + kind, 1, fields),
            "legacy",
            TimeContract(1, "owner", "clock", "boot"),
            0,
        )
        directory = "timed-" + kind
        timed_state = component.initial_state()
        receipt = component.checkpoint(output / directory, timed_state)
        records["timed"][kind] = dict(
            directory=directory,
            manifest_sha256=receipt["manifest_sha256"],
            identity=component.identity.digest,
            state=timed_state,
        )
    (output / "records.json").write_text(
        json.dumps(records, sort_keys=True, indent=2) + "\n"
    )
    manifest = {
        p.relative_to(output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in output.rglob("*")
        if p.is_file()
    }
    (output / "FILES.json").write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    )
    print(
        json.dumps(
            dict(
                status="emitted",
                files=len(manifest),
                legacy_model_adam_steps=records["legacy_model_adam_steps"],
            )
        )
    )


if __name__ == "__main__":
    main()
