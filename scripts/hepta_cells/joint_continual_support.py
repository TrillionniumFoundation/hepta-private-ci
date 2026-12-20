"""Frozen synthetic data, real MEM/GRU operators and retained owner transitions."""

from collections import defaultdict
from pathlib import Path

import numpy as np

from .bundle import Bundle, OPTIONAL, REQUIRED
from .component_types import (
    Budget,
    GroupQualification,
    Partition,
    Qualification,
    digest,
)
from .deterministic import NumericAlgorithm
from .lifecycle import CellOwner
from .population import CellSpec, LINEAGES, PopulationPlan
from .semantic import (
    CallableFeatureBackend,
    LocalHead,
    LocalObjective,
    SemanticBinding,
    SemanticCell,
    SharedSemanticPool,
    _digest,
)
from .semantic_component import SemanticComponent, semantic_bundle
from .temporal import TemporalConfig, TemporalKernel
from .temporal_component import TemporalComponent


BUDGET = Budget(max_work_units=1000000, max_elapsed_ms=60000)
TOTAL = 100000000
ROLES = {"warmup": 1, "old": 2, "train": 3, "gate": 4, "confirmation": 5}


def panel(
    p,
    seed,
    rho_index,
    task,
    batch,
    role,
    rows,
    *,
    family=0,
    clock=None,
    sealed=False,
    reveal=True,
):
    if (
        reveal
        and role in ("train", "gate")
        and (clock is None or clock < batch + p["feedback_delay_batches"])
    ):
        raise ValueError("feedback has not been released")
    if role == "confirmation" and not sealed:
        raise ValueError("confirmation cannot be generated before model sealing")
    key = [seed, rho_index, task, batch, ROLES[role], family]
    rng = np.random.default_rng(np.random.SeedSequence(key + [0]))
    t, rho = p["episode_length"], p["correlations"][rho_index]
    innovations = (
        rng.normal(size=(rows, t, 2))
        if family == 0
        else rng.laplace(size=(rows, t, 2)) / np.sqrt(2)
    )
    if family == 1:
        innovations = innovations * [1.5, 0.65] + [0.35, -0.35]
    x = innovations.copy()
    for j in range(1, t):
        x[:, j] = rho * x[:, j - 1] + np.sqrt(1 - rho * rho) * innovations[:, j]
    context = np.broadcast_to(np.eye(3)[task], (rows, 3))
    features = np.concatenate(
        (x[:, 0], context, (context[:, :, None] * x[:, 0, None]).reshape(rows, 6)),
        axis=1,
    )
    episodes = np.concatenate(
        (x, np.broadcast_to(context[:, None], (rows, t, 3))), axis=2
    )
    labels = None
    if reveal:
        teacher = np.random.default_rng(np.random.SeedSequence([seed, task, 7001]))
        angles = teacher.uniform(-np.pi, np.pi, 2)
        a, b = np.stack((np.cos(angles), np.sin(angles)), axis=1)
        history = np.sum(
            x[:, 1:] * ((-1.0) ** np.arange(t - 1))[None, :, None], axis=1
        ) / np.sqrt(t - 1)
        logit = 1.2 * (x[:, 0] @ a + history @ b)
        uniform = np.random.default_rng(np.random.SeedSequence(key + [1])).uniform(
            size=rows
        )
        labels = (uniform < np.exp(-np.logaddexp(0.0, -logit))).astype(np.int64)
    return dict(
        features=features,
        episodes=episodes,
        labels=labels,
        role=role,
        task=task,
        batch=batch,
        clock=clock,
    )


def costs(p, n):
    t, d, h, a, k = p["episode_length"], 5, p["hidden_dim"], 1, 2
    head = (h + a) * h + h * k
    return dict(
        mem_forward=n * 11 * k,
        pred_forward=n * (3 * t * (d * h + h * h) + head),
        pred_step=n * (t * (6 * d * h + 9 * h * h) + 3 * head + 1),
    )


def initial_pair(p, seed):
    binding = SemanticBinding(
        *(digest(["joint-continual-input-v1", name]) for name in REQUIRED[:5])
    )
    pool = SharedSemanticPool()
    pool.register_backend(
        CallableFeatureBackend(
            binding, 11, lambda rows: np.asarray(rows), lambda: binding.base
        )
    )
    cell = SemanticCell(
        "mem",
        binding,
        LocalHead.initialize(11, 2),
        LocalObjective("cross_entropy", 2, "released-label"),
    )
    mem = SemanticComponent(pool, cell, semantic_bundle(cell, "joint:mem:initial"))
    kernel = TemporalKernel(
        "pred", TemporalConfig(5, 1, 2, hidden_dim=p["hidden_dim"], seed=seed)
    )
    fields = {name: digest(["joint-continual-pred-v1", name]) for name in REQUIRED}
    fields.update({name: None for name in OPTIONAL})
    fields.update(
        base=kernel.kernel_sha256,
        heads=kernel.heads_sha256,
        composition=kernel.config.sha256,
    )
    return mem, TemporalComponent(
        kernel, Bundle("joint:pred:initial", 1, fields), "boot"
    )


def propose(pair, data, p, tag, meter, *, warmup=False):
    if data["labels"] is None or data["role"] not in ("warmup", "train"):
        raise ValueError("candidate requires released training labels")
    if (
        data["role"] == "train"
        and data["clock"] < data["batch"] + p["feedback_delay_batches"]
    ):
        raise ValueError("candidate received future feedback")
    mem, pred = pair
    ms = p["warmup_steps"] if warmup else p["mem_steps"]
    ps = p["warmup_steps"] if warmup else p["pred_steps"]
    m, mr = mem.propose(
        list(data["features"]),
        data["labels"],
        artifact_id=tag + ":mem",
        evaluation_profile=digest(p),
        steps=ms,
        learning_rate=p["mem_learning_rate"],
    )
    allowed = np.eye(2, dtype=bool)[data["labels"]]
    kernel, pr = pred.kernel.train_candidate(
        data["episodes"],
        np.zeros((len(allowed), 1)),
        allowed,
        updates=ps,
        lr=p["pred_learning_rate"],
        clip=p["gradient_clip"],
    )
    fields = dict(
        pred.bundle.components, base=kernel.kernel_sha256, heads=kernel.heads_sha256
    )
    bundle = pred.bundle.successor(
        tag + ":pred",
        fields,
        pr["data_sha256"],
        digest(["joint-gru-adam", ps, p["pred_learning_rate"], p["gradient_clip"]]),
        digest(p),
    )
    c = costs(p, len(allowed))
    meter["training_dense_mac"] += (2 * ms + 2) * c["mem_forward"] + ps * c["pred_step"]
    meter["training_examples_per_cell"] += len(allowed)
    meter["mem_steps"] += ms
    meter["pred_steps"] += ps
    return (m, TemporalComponent(kernel, bundle, pred.episode_id)), dict(
        mem=mr.training_receipt, pred=pr
    )


def margins(pair, data, p, meter, scope):
    # Existing batched GRU forward is the same fresh-state operator as observe/predict.
    m = pair[0]._cell.head.predict(data["features"])
    q = pair[1].kernel._model.forward(data["episodes"], np.zeros((len(m), 1)))
    c = costs(p, len(m))
    meter[scope + "_dense_mac"] += c["mem_forward"] + c["pred_forward"]
    return m[:, 1] - m[:, 0], q[:, 1] - q[:, 0]


def losses(margin, labels):
    values = np.logaddexp(0.0, np.where(labels == 1, -margin, margin))
    if not np.isfinite(values).all():
        raise ValueError("nonfinite scoring loss")
    return dict(
        nll=float(np.mean(values)), error=float(np.mean((margin > 0) != labels))
    )


def combinations(source, candidate, data, p, meter, scope):
    m0, q0 = margins(source, data, p, meter, scope)
    m1, q1 = margins(candidate, data, p, meter, scope)
    risks = [
        losses(m + q, data["labels"])["nll"]
        for m, q in ((m0, q0), (m1, q0), (m0, q1), (m1, q1))
    ]
    interaction = risks[3] - risks[1] - risks[2] + risks[0]
    bound = float(np.mean(np.abs((m1 - m0) * (q1 - q0)))) / 4
    if abs(interaction) > bound + 1e-10:
        raise ValueError("additive logistic interaction bound violated")
    return dict(nll=risks, interaction=interaction, bound=bound)


class StudyOwner:
    def __init__(self, path, pair, p, *, update_rules=None):
        if update_rules is not None and (
            type(update_rules) is not dict or set(update_rules) != {"mem", "pred"}
        ):
            raise ValueError("an explicit learning rule is required for each plastic cell")
        self.p = p
        self.meter = defaultdict(int)
        components = {
            name.lower(): NumericAlgorithm("dot", digest(["joint-frozen", name]))
            for name in LINEAGES
        }
        components.update(zip(("mem", "pred"), pair))
        specs = []
        for lineage in LINEAGES:
            name = lineage.lower()
            route = (
                ("shared_semantic", "shared_head", "heads")
                if name == "mem"
                else ("stateful_temporal", "gru", "kernel_and_heads")
                if name == "pred"
                else ("deterministic", "numerical", "frozen")
            )
            rule = (
                _digest(
                    "local-head-sgd-v1",
                    p["mem_steps"],
                    p["mem_learning_rate"],
                    "cross_entropy",
                )
                if name == "mem"
                else digest(
                    [
                        "joint-gru-adam",
                        p["pred_steps"],
                        p["pred_learning_rate"],
                        p["gradient_clip"],
                    ]
                )
            )
            specs.append(
                CellSpec(
                    name,
                    lineage,
                    route[0],
                    route[1],
                    components[name].identity.digest,
                    "joint:" + name,
                    trainable=route[2],
                    update_rule=(update_rules or {}).get(name, rule)
                    if name in ("mem", "pred")
                    else None,
                    evaluation_profile=digest(p) if name in ("mem", "pred") else None,
                    min_observations=p["train_rows"] * p["episode_length"]
                    if name == "pred"
                    else 1,
                    budget=BUDGET,
                    total_work_units=TOTAL,
                )
            )
        self.owner = CellOwner(
            path,
            population=PopulationPlan(
                "principal:joint-study", "agent:joint-study", tuple(specs)
            ),
        )
        for name, component in components.items():
            self.owner.create(
                self.partition(name, "boot"),
                component,
                budget=BUDGET,
                total_work_units=TOTAL,
            )

    @staticmethod
    def partition(name, run):
        return Partition("principal:joint-study", "agent:joint-study", name, run)

    def observe(self, pair, data):
        if (
            data["role"] != "train"
            or data["clock"] < data["batch"] + self.p["feedback_delay_batches"]
        ):
            raise ValueError("owner observation must bind released training data")
        mem, pred = pair
        mp = self.partition("mem", f"batch:{data['batch']}")
        self.owner.create(mp, mem, budget=BUDGET, total_work_units=TOTAL)
        receipts = [
            self.owner.step(mp, mem, "inputs", {"inputs": data["features"].tolist()})
        ]
        pp = self.partition("pred", f"batch:{data['batch']}")
        bound = TemporalComponent(pred.kernel, pred.bundle, pp.run_id)
        self.owner.create(pp, bound, budget=BUDGET, total_work_units=TOTAL)
        for row, episode in enumerate(data["episodes"]):
            if row:
                self.owner.reset(pp, bound, bound.identity.digest)
            for cursor, event in enumerate(episode):
                receipts.append(
                    self.owner.step(
                        pp,
                        bound,
                        f"{row}:{cursor}",
                        dict(
                            operation="observe",
                            observation=event.tolist(),
                            cursor=cursor,
                        ),
                    )
                )
        if any(r["status"] != "committed" or not r["state_applied"] for r in receipts):
            raise ValueError("training observation did not commit")
        c = costs(self.p, len(data["labels"]))
        h = self.p["hidden_dim"]
        self.meter["observation_dense_mac"] += c["mem_forward"] + len(
            data["labels"]
        ) * 3 * self.p["episode_length"] * (5 * h + h * h)
        self.meter["owner_work_units"] += sum(r["work_units"] for r in receipts)
        return (mem, bound), (mp, pp)

    def adopt(self, source, candidate, partitions, selected, evaluation):
        before = {
            tuple(r)
            for r in self.owner.db.execute(
                "SELECT partition,request FROM population_consumed"
            )
        }
        snapshot = self.owner.population_snapshot()
        versions = {row["cell_id"]: row for row in snapshot["versions"]}
        required = set()
        for i in selected:
            version = versions[partitions[i].cell_id]
            if version["identity"] != source[i].identity.digest:
                raise ValueError("candidate source population is stale")
            required.update(
                self.owner._population.observations(
                    partitions[i].cell_id, source[i].identity, version["logical_epoch"]
                )
            )
        receipts = []
        if len(selected) == 2 and evaluation["arm"] == "joint":
            q = GroupQualification(
                snapshot["digest"],
                tuple(
                    sorted(
                        (
                            partitions[i].digest,
                            source[i].identity.digest,
                            candidate[i].identity.digest,
                        )
                        for i in selected
                    )
                ),
                digest(evaluation),
            )
            self.owner.qualify_group = lambda value: value == q
            receipts.append(
                self.owner.adopt_group(
                    tuple((partitions[i], candidate[i]) for i in selected), q
                )
            )
        else:
            for i in selected:
                q = Qualification(
                    source[i].identity.digest,
                    candidate[i].identity.digest,
                    digest(evaluation),
                )
                self.owner.qualify = lambda value: value == q
                receipts.append(self.owner.adopt(partitions[i], candidate[i], q))
        after = {
            tuple(r)
            for r in self.owner.db.execute(
                "SELECT partition,request FROM population_consumed"
            )
        }
        if not before <= after or after - before != required:
            raise ValueError(
                "adoption consumption differs from actual committed observations"
            )
        return tuple(
            candidate[i] if i in selected else source[i] for i in range(2)
        ), dict(receipts=receipts, consumed=len(after - before))


def save_pair(root, name, pair):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    with (root / (name + "-mem.npz")).open("xb") as stream:
        np.savez_compressed(
            stream, first=pair[0]._cell.head.first, bias=pair[0]._cell.head.bias
        )
    checksum = pair[1].kernel.checkpoint(
        root / (name + "-pred.npz"), pair[1].kernel.initial_state("sealed")
    )
    return dict(
        name=name,
        identities=[c.identity.digest for c in pair],
        bundles=[c.bundle.record() for c in pair],
        pred_checkpoint_sha256=checksum,
        optimizer_sha256=pair[1].kernel.optimizer_sha256,
    )
