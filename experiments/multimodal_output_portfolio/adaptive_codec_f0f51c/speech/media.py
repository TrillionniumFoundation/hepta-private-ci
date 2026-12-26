"""Observation-only experts and actual short-horizon speech prediction outputs.

All four terminal choices consume the same trained prediction library.
A and V extend separate observations to slot 16. Neither sees targets.
"""

import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SCRIPTS = (b"Kids are talking by the door", b"Dogs are sitting by the door")
FREQUENCIES = np.array(
    [0, 5, 10, 16, 24, 34, 47, 62, 80, 104, 132, 163, 198, 238, 285, 339, 401]
)
BANDS = np.repeat(np.arange(16), np.diff(FREQUENCIES))
ACQUIRE = (0, 1, 2, 3)


def roster(root, actors, partial=False):
    """Bind rows to separate archive members and audit identical raw contents."""
    seen = {}
    count = 0
    for actor in actors:
        with zipfile.ZipFile(Path(root) / f"index{actor:02d}.bin") as archive:
            members = [
                m
                for m in archive.infolist()
                if m.filename.startswith(f"Actor_{actor:02d}/01-01-")
                and m.filename.endswith(".mp4")
            ]
        if (
            len(members) != 60
            or len({m.filename for m in members}) != 60
            or len({m.header_offset for m in members}) != 60
        ):
            raise ValueError("independent archive paths required")
        for j in range(0, 60, 4):
            path = Path(root) / f"actor{actor:02d}" / f"part{j:02d}.npz"
            if partial and not path.exists():
                continue
            with np.load(path, allow_pickle=False) as z:
                for m, crc, digest, script in zip(
                    members[j : j + 4], z["crc"], z["sha"], z["script"], strict=True
                ):
                    if int(crc) != m.CRC or int(script) + 1 != int(
                        Path(m.filename).name.split("-")[4]
                    ):
                        raise ValueError("archive mismatch")
                    claim = (actor, int(script), int(crc), m.file_size)
                    if seen.setdefault(str(digest), claim) != claim:
                        raise ValueError(
                            "identical media crossed speakers or changed label"
                        )
                    count += 1
    return {
        "entries": count,
        "unique": len(seen),
        "within_speaker_repeats": count - len(seen),
    }


def load(root, actors, partial=False):
    """Never use actor number or observation order as a feature."""
    actors = tuple(actors)
    if len(set(actors)) != len(actors):
        raise ValueError("speaker repeated")
    manifest = roster(root, actors, partial)
    fields = {k: [] for k in ("wav", "frames", "times", "script", "sha", "actor")}
    for person in actors:
        paths = sorted((Path(root) / f"actor{person:02d}").glob("part??.npz"))
        if not paths or (
            not partial
            and [f.name for f in paths] != [f"part{i:02d}.npz" for i in range(0, 60, 4)]
        ):
            raise ValueError("missing speech members")
        for path in paths:
            with np.load(path, allow_pickle=False) as src:
                for k, chunks in fields.items():
                    chunks.append(np.full(4, person) if k == "actor" else src[k])
    out = {k: np.concatenate(v) for k, v in fields.items()}
    n = len(out["actor"])
    if (
        manifest["entries"] != n
        or len(np.unique(out["sha"])) != manifest["unique"]
        or out["wav"].shape != (n, 28, 800)
        or out["frames"].shape != (n, 28, 32, 32, 3)
        or out["times"].shape != (n, 28)
        or out["wav"].dtype != np.int16
        or out["frames"].dtype != np.uint8
        or not np.isin(out["script"], [0, 1]).all()
    ):
        raise ValueError("input integrity")
    clock = out["times"] * 10
    if not ((clock >= np.arange(28)) & (clock < np.arange(1, 29))).all():
        raise ValueError("frame not in causal window")
    return out


def bands(wave):
    a = np.fft.rfft(wave.astype(np.float64) / 32768, axis=-1)
    power = np.add.reduceat(np.abs(a) ** 2, FREQUENCIES[:-1], axis=-1)
    return a, np.log1p(np.sqrt(power / np.diff(FREQUENCIES)) * 20.0)


def small(frames):
    # 32^2 RGB to 8^2 intensity.
    return (
        frames.reshape(len(frames), -1, 8, 4, 8, 4, 3)
        .mean((3, 5, 6))
        .reshape(len(frames), -1, 64)
        / 255.0
    )


@dataclass(frozen=True)
class Observation:
    audio: np.ndarray
    visual: np.ndarray
    initial: np.ndarray
    revealed: np.ndarray
    mask: int


def observe(data, mask, disclosure):
    if type(mask) is not int or mask not in ACQUIRE or type(disclosure) is not bool:
        raise ValueError("unexpected information state")
    n = len(data["wav"])
    # With disclosure the first letter is a genuine, explicitly visible text cue.
    # The undisclosed case must be invariant to any script-label intervention.
    cue = (
        np.array([SCRIPTS[int(i)][0] for i in data["script"]])
        if disclosure
        else np.zeros(n, dtype=int)
    )
    return Observation(
        data["wav"][:, : 16 if mask & 1 else 12],
        data["frames"][:, : 16 if mask & 2 else 12],
        data["frames"][:, 11],
        cue,
        mask,
    )


def features(obs):
    """Physical and temporal features, last observed static frame and movement."""
    _, log = bands(obs.audio)
    vision = small(obs.visual)
    history = log[:, -8:].reshape(len(log), 4, 2, 16).mean(2).reshape(len(log), 64)
    early = small(obs.initial[:, None])[:, 0]
    last = vision[:, -1]
    delta = vision[:, -2:].mean(1) - vision[:, -5:-3].mean(1)
    return np.hstack((history, early, last, delta))


@dataclass(frozen=True)
class Outputs:
    script: np.ndarray
    audio: np.ndarray
    video: np.ndarray
    image: np.ndarray
    prob: np.ndarray
    design: np.ndarray


@dataclass(frozen=True)
class Expert:
    mask: int
    mean: np.ndarray
    sd: np.ndarray
    bias: np.ndarray
    coef: np.ndarray

    def predict(self, obs):
        if obs.mask != self.mask:
            raise ValueError("wrong evidence grant")
        x = np.clip((features(obs) - self.mean) / self.sd, -5.0, 5.0)
        out = self.bias + x @ self.coef
        prob = np.clip(out[:, 0] + 0.5, 0.0, 1.0)
        if not np.isin(obs.revealed, [0, ord("K"), ord("D")]).all():
            raise ValueError("invalid textual prefix")
        prob = np.where(obs.revealed == 0, prob, obs.revealed == ord("D"))
        script = (prob > 0.5).astype(np.uint8)
        # Last observed phase, ridge-predicted band energies. Quantize actual waveform.
        phase, current = bands(obs.audio[:, -4:])
        ratio = np.expm1(
            np.clip(out[:, 1:].reshape(-1, 4, 16), 0.0, 10.0)
        ) / np.maximum(np.expm1(current), 1.0e-4)
        pred = np.fft.irfft(
            phase * np.minimum(16.0, ratio)[:, :, BANDS], n=800, axis=-1
        )
        pcm = np.clip(np.rint(32768 * pred), -32768, 32767).astype("<i2")
        # Strong persistence baseline. The encoder sees motion but these two
        # inexpensive visual experts deliberately do not hallucinate motion.
        frame = obs.visual[:, -1].copy()
        video = np.repeat(frame[:, None], 4, axis=1)
        desc = np.hstack(
            (
                x,
                prob[:, None],
                np.abs(prob[:, None] - 0.5),
                (obs.revealed != 0)[:, None],
            )
        )
        return Outputs(script, pcm, video, frame, prob, desc)


def train_expert(data, mask):
    obs = observe(data, mask, False)
    x = features(obs)
    mean = x.mean(0)
    sd = np.maximum(x.std(0), 1e-5)
    z = np.clip((x - mean) / sd, -5.0, 5.0)
    _, spec = bands(data["wav"][:, 16:20])
    labels = np.hstack(
        (data["script"][:, None].astype(float) - 0.5, spec.reshape(len(x), -1))
    )
    bias = labels.mean(0)
    coef = np.linalg.solve(z.T @ z + 128 * np.eye(z.shape[1]), z.T @ (labels - bias))
    return Expert(mask, mean, sd, bias, coef)


def scores(out, target):
    """All metrics use the realized byte/PCM/RGB outputs."""
    text = (out.script == target["script"]).astype(float)

    def error(a, b):
        return np.mean(
            ((a.astype(float) - b.astype(float)) / 255.0) ** 2,
            axis=tuple(range(1, a.ndim)),
        )

    still = error(out.image, target["frames"][:, 20])
    motion = error(out.video, target["frames"][:, 16:20])
    _, a = bands(out.audio)
    _, b = bands(target["wav"][:, 16:20])
    spectral = np.mean((a - b) ** 2, (1, 2))
    return np.column_stack(
        (text, 1 / (1 + still / 0.0025), 1 / (1 + spectral), 1 / (1 + motion / 0.0025))
    )


def subset(data, index):
    return {k: v[index] for k, v in data.items()}


def evaluate_panel(experts, data):
    # The first dimension is the two controlled text tasks, followed by clips.
    forecasts = [
        [experts[m].predict(observe(data, m, visible)) for m in ACQUIRE]
        for visible in (False, True)
    ]
    x = np.concatenate(
        [np.stack([f.design for f in rows], axis=1) for rows in forecasts]
    )
    q = np.concatenate(
        [np.stack([scores(f, data) for f in rows], axis=1) for rows in forecasts]
    )
    return x, q


def crossfit(data, folds):
    people = np.unique(data["actor"])
    if len(people) % folds or folds < 2:
        raise ValueError("complete balanced speaker folds required")
    n = len(data["actor"])
    x = np.full((2 * n, 4, 259), np.nan)
    q = np.full((2 * n, 4, 4), np.nan)
    for held in np.split(people, folds):
        take = np.isin(data["actor"], held)
        train = subset(data, ~take)
        test = subset(data, take)
        experts = [train_expert(train, m) for m in ACQUIRE]
        idx = np.tile(take, 2)
        x[idx], q[idx] = evaluate_panel(experts, test)
    if not np.isfinite(x).all() or not np.isfinite(q).all():
        raise ValueError("incomplete crossfit")
    return x, q
