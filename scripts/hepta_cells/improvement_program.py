"""Finite improvement programs learned from task outcomes, not manual RSI claims."""

from dataclasses import asdict, dataclass
import hashlib
import json
import time

import numpy as np

from .subspace_retention import fit_new_context, product, ridge_strength


@dataclass(frozen=True)
class Program:
    """A bounded policy for allocating observations and choosing a new function."""

    residual_threshold: object = None
    shared_rows: int = 16
    private_rows: int = 16
    development_rows: int = 128
    private_scale: float = 1.0
    ridge: float = 0.0

    def __post_init__(self):
        object.__setattr__(self, "ridge", ridge_strength(self.ridge))
        if self.residual_threshold is not None and (
            type(self.residual_threshold) not in (int, float)
            or not np.isfinite(self.residual_threshold)
            or not 0 <= self.residual_threshold <= 2
        ):
            raise ValueError("bounded finite residual threshold required")
        for name, high in (
            ("shared_rows", 16),
            ("private_rows", 16),
            ("development_rows", 128),
        ):
            if (
                type(getattr(self, name)) is not int
                or not 4 <= getattr(self, name) <= high
            ):
                raise ValueError("bounded observation allocation required")
        if (
            type(self.private_scale) not in (int, float)
            or not 0 < self.private_scale <= 1
        ):
            raise ValueError("finite positive damped function update required")

    def specification(self):
        """Serialize old programs byte-for-byte and bind every nonzero penalty."""
        values = asdict(self)
        if self.ridge == 0:
            del values["ridge"]
        return values

    @property
    def digest(self):
        return hashlib.sha256(
            json.dumps(self.specification(), sort_keys=True).encode()
        ).hexdigest()


def predicted(model, task, features, budget, *, kind):
    head = model.head(task)
    return (
        product(
            product(features, head.first, budget, kind=kind),
            head.second,
            budget,
            kind=kind,
        )
        + head.bias
    )


def apply_program(initial, train, development, program, budget, *, parameter_price):
    """Only TRAIN residuals and allocated inner-development labels affect fitting.

    Private scaling is a real damped minimum-norm update from the zero function:
    With optional ridge, the dual inverse includes the declared n * ridge shift.
    Every fit, residual probe and attempted selection is charged, including losers.
    """
    started, cpu, before = time.perf_counter_ns(), time.process_time_ns(), budget.used
    x, y = train
    if len(x) < max(program.shared_rows, program.private_rows):
        raise ValueError("allocated training observations are unavailable")
    shared, fit = fit_new_context(
        initial,
        "B",
        x[: program.shared_rows],
        y[: program.shared_rows],
        budget,
        organization="shared",
        ridge=program.ridge,
    )
    proposals, fits = [("shared", shared)], [fit]
    residual = None
    if program.residual_threshold is not None:
        probe = predicted(
            shared, "B", x[: program.shared_rows], budget, kind="training"
        )
        residual = float(np.mean((probe - y[: program.shared_rows]) ** 2))
    shortcut = (
        program.residual_threshold is not None
        and residual <= program.residual_threshold
    )
    scores, extra_scalar_multiplies = {}, 0
    if shortcut:
        selected, name = shared, "shared"
    else:
        private, fit = fit_new_context(
            initial,
            "B",
            x[: program.private_rows],
            y[: program.private_rows],
            budget,
            organization="private",
            ridge=program.ridge,
        )
        # The appended group belongs only to this proposal; old factors are immutable.
        group = private.groups[private._group("B")]
        group.first = group.first * program.private_scale
        extra_scalar_multiplies = int(group.first.size)
        fit.update(
            model_digest=private.digest, private_update_scale=program.private_scale
        )
        proposals.append(("private", private))
        fits.append(fit)
        dx, dy = development
        if len(dx) < program.development_rows:
            raise ValueError("allocated development observations are unavailable")
        for label, model in proposals:
            prediction = predicted(
                model, "B", dx[: program.development_rows], budget, kind="validation"
            )
            mse = float(np.mean((prediction - dy[: program.development_rows]) ** 2))
            scores[label] = dict(
                mse=mse,
                score=mse + parameter_price * (model.parameters - initial.parameters),
            )
        name, selected = min(proposals, key=lambda item: scores[item[0]]["score"])
    return (
        selected,
        proposals,
        dict(
            program=program.specification(),
            program_digest=program.digest,
            initial_digest=initial.digest,
            selected_digest=selected.digest,
            selected_organization=name,
            train_residual_mse=residual,
            shared_shortcut=shortcut,
            fits=fits,
            scores=scores,
            dense_mac=budget.counts.copy(),
            dense_mac_used=budget.used - before,
            scalar_multiplies_outside_dense_mac=extra_scalar_multiplies,
            committed_parameter_count=selected.parameters,
            source_scope="only supplied training and allocated inner-development observations",
            wall_ns=time.perf_counter_ns() - started,
            parent_cpu_ns=time.process_time_ns() - cpu,
        ),
    )


def mutations(parent, generation):
    """The search space is frozen; numerical task outcomes choose its descendants."""
    if generation == 1:
        changes = [dict(residual_threshold=x) for x in (0.01, 0.05, 0.2, 0.8)]
    elif generation == 2:
        changes = (
            [dict(shared_rows=x) for x in (8, 12)]
            + [dict(private_rows=x) for x in (8, 12)]
            + [dict(development_rows=x) for x in (16, 32)]
            + [dict(private_scale=0.75)]
        )
    else:
        raise ValueError("only the predeclared two mutation rounds are implemented")
    return [Program(**(parent.specification() | change)) for change in changes]


def panel(
    seed,
    family,
    residual,
    role,
    *,
    width,
    old_rows,
    new_rows,
    development_rows,
    fitness_rows,
    noise,
    partition,
):
    """Synthetic source groups; family/residual metadata never enters a program.

    The controller receives arrays only. Latent laws are used solely here to
    generate declared numerical targets, not to estimate a task's residual.
    """
    if family not in ("gaussian", "correlated_gaussian", "student_t5", "rademacher"):
        raise ValueError("unknown predeclared source family")
    if role not in ("train", "development", "fitness") or not 0 <= residual <= 1:
        raise ValueError("explicit source role and bounded residual required")
    latent = np.random.default_rng(np.random.SeedSequence([seed, 137511]))
    axes, _ = np.linalg.qr(latent.normal(size=(width, 3)))
    shared = (axes[:, :1] + axes[:, 1:2]) / np.sqrt(2)
    laws = dict(
        A0=axes[:, :1],
        A1=axes[:, 1:2],
        B=np.sqrt(1 - residual**2) * shared + residual * axes[:, 2:3],
    )
    result = {}
    for task, law in laws.items():
        rows = (
            (old_rows if task.startswith("A") else new_rows)
            if role == "train"
            else development_rows
            if role == "development"
            else fitness_rows
        )
        identity = f"meta-v1:{partition}:{seed}:{family}:{residual}:{task}:{role}"
        rng = np.random.default_rng(
            int.from_bytes(hashlib.sha256(identity.encode()).digest()[:8], "big")
        )
        if family == "student_t5":
            x = rng.standard_t(5, (rows, width)) * np.sqrt(3 / 5)
        elif family == "rademacher":
            x = rng.choice((-1.0, 1.0), (rows, width))
        else:
            x = rng.normal(size=(rows, width))
            if family == "correlated_gaussian":
                x[:, 1:] = 0.6 * x[:, :-1] + 0.8 * x[:, 1:]
        clean = x @ law
        result[task] = dict(
            features=x,
            targets=clean + rng.normal(0, noise, clean.shape),
            clean_targets=clean,
            source_group=identity,
        )
    return result
