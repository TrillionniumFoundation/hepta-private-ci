"""SOURCE_ONLY: constructed image+speech contexts and real HCSN prefix tables.

The caller loads pinned inputs and explicit context checkpoints once.
No owner, checkpoint loader, optimizer, sampling, or execution is here.
Ordinal pairing defines a new task; it does not assert natural alignment.
"""
from dataclasses import dataclass
import torch
from context_stream import ContextStream
from training_models import terminal

KINDS = ("image", "speech")
MAX_PREFIX = 2
MACS = {
    "image": {"encode": 53760, "advance": 8192, "decode": 58368},
    "speech": {"encode": 196608, "advance": 8192, "decode": 270336},
}


@dataclass(frozen=True)
class CompositeState:
    image_steps: int
    speech_steps: int
    budget: int
    ticks_left: int

    def __post_init__(self):
        values = (self.image_steps, self.speech_steps, self.budget, self.ticks_left)
        if any(type(v) is not int or not 0 <= v <= 2 for v in values):
            raise ValueError("fixed two-prefix, two-call, two-tick domain")
        if self.image_steps + self.speech_steps + self.budget != 2:
            raise ValueError("hard call budget conservation")
        elapsed = 2 - self.ticks_left
        if max(self.image_steps, self.speech_steps) > elapsed:
            raise ValueError("one advancement per modality and elapsed tick")

    @property
    def forced_stop(self):
        return self.budget == 0 or self.ticks_left == 0

    def child(self, image_advance, speech_advance):
        if (type(image_advance) is not int or image_advance not in (0, 1)
                or type(speech_advance) is not int or speech_advance not in (0, 1)
                or self.forced_stop):
            raise ValueError("a joint mask at a nonterminal state")
        spent = image_advance + speech_advance
        if (spent > self.budget
                or self.image_steps + image_advance > MAX_PREFIX
                or self.speech_steps + speech_advance > MAX_PREFIX):
            raise ValueError("joint mask exceeds prefix or call budget")
        return CompositeState(
            self.image_steps + image_advance,
            self.speech_steps + speech_advance,
            self.budget - spent,
            self.ticks_left - 1,
        )


@dataclass(frozen=True)
class FixedMask:
    """A deterministic execution action; not a Bernoulli allocation endpoint."""
    image_advance: int
    speech_advance: int

    def __post_init__(self):
        if any(type(v) is not int or v not in (0, 1)
               for v in (self.image_advance, self.speech_advance)):
            raise ValueError("two exact deterministic execution bits")

    @property
    def mask(self):
        return self.image_advance, self.speech_advance


class CompositePrefixTable:
    """One complete parameter generation and one constructed context.

    The journal survives failed prepare; the outer owner must persist it in
    finally. FAILED tables cannot retry. Tensors and reconstructions are private.
    """

    def __init__(self, loaded, predictors, split, ordinal, fence, mean_image,
                 checkpoint_binding):
        if split not in ("train", "validation", "test"):
            raise ValueError("frozen development split")
        if type(ordinal) is not int or not 0 <= ordinal < 64:
            raise ValueError("all original 64 ordinals, no metric selection")
        if set(predictors) != set(KINDS):
            raise ValueError("both actual modalities")
        if any(p.architecture != "context" or p.head is None
               for p in predictors.values()):
            raise ValueError("g001/original is not a context checkpoint")
        if (type(checkpoint_binding) is not dict
                or checkpoint_binding.get("architecture") != "context"
                or checkpoint_binding.get("generation") != fence.generation
                or checkpoint_binding.get("parameter_identities") != fence.values
                or checkpoint_binding.get("implicit_head_initialization") is not False
                or checkpoint_binding.get("head_origin") != "complete_context_checkpoint"
                or type(checkpoint_binding.get("checkpoint_sha256")) is not str
                or len(checkpoint_binding["checkpoint_sha256"]) != 64
                or any(c not in "0123456789abcdef"
                       for c in checkpoint_binding["checkpoint_sha256"])):
            raise ValueError("explicit full body+ContextHead checkpoint binding")
        if (mean_image.shape != (1, 28, 28)
                or mean_image.dtype != torch.float64
                or mean_image.device.type != "cpu"):
            raise ValueError("train-only frozen mean image")
        data = loaded["datasets"][split]
        self.metadata = {
            "task": "constructed_ordinal_image_speech_prefix_v1",
            "same_semantic_multimodal_context": False,
            "old_task_mixture_reinterpreted_as_joint": False,
            "generation": fence.generation, "split": split, "ordinal": ordinal,
            "source_rows": {k: data[k]["rows"][ordinal] for k in KINDS},
            "input_manifest": loaded["before"]["INPUT_MANIFEST.json"],
            "checkpoint_binding": checkpoint_binding,
        }
        if any(p.kind != k for k, p in predictors.items()):
            raise ValueError("modality-key identity")
        self.fence, self.predictors = fence, predictors
        self.inputs = {k: data[k]["source"][ordinal:ordinal + 1] for k in KINDS}
        self.targets = {k: data[k]["target"][ordinal:ordinal + 1] for k in KINDS}
        self.lengths = {
            "image": None,
            "speech": data["speech"]["lengths"][ordinal:ordinal + 1],
        }
        self.baselines = {
            "image": mean_image, "speech": torch.zeros_like(self.targets["speech"]),
        }
        self.streams = {}
        self.nodes = {k: [] for k in KINDS}
        self.journal = {"status": "CREATED", "attempts": [], "primary_error": None}
        self._mean_version = (id(mean_image), mean_image._version)

    def _retain_node(self, kind, reconstruction, states):
        y, mse = terminal(kind, reconstruction, self.targets[kind], self.lengths[kind])
        if y.shape != (1,) or mse.shape != (1,):
            raise ValueError("one joint context, not a 128-task mixture")
        self.nodes[kind].append({
            "reconstruction": reconstruction, "terminal": y[0],
            "mse": mse[0], "states": states,
        })

    def prepare(self):
        if self.journal["status"] != "CREATED":
            raise RuntimeError("no retry or reuse of a prepared/failed table")
        self.journal["status"] = "STARTED"
        try:
            self.fence.check(content=True)
            for kind in KINDS:
                predictor = self.predictors[kind]
                stream = ContextStream(
                    predictor.model, predictor.head, kind, self.metadata["generation"]
                )
                self.streams[kind] = stream
                attempt = {"kind": kind, "events": stream.events, "complete": False}
                self.journal["attempts"].append(attempt)
                stream.encode_once(self.inputs[kind], self.lengths[kind])
                self._retain_node(kind, self.baselines[kind], stream.states)
                for _ in range(MAX_PREFIX):
                    stream.advance_one()
                    out = stream.decode()
                    self._retain_node(kind, out["reconstruction"], out["states"])
                attempt["complete"] = True
            self.fence.check(content=True)
            if (id(self.baselines["image"]), self.baselines["image"]._version) != self._mean_version:
                raise ValueError("frozen baseline changed")
            self.journal["status"] = "COMPLETE"
            return self
        except BaseException as error:
            self.journal["status"] = "FAILED"
            self.journal["primary_error"] = {
                "type": type(error).__name__, "message": str(error)
            }
            raise

    def _ready(self, state):
        if self.journal["status"] != "COMPLETE" or type(state) is not CompositeState:
            raise ValueError("only a complete table and exact state")
        if any(len(self.nodes[k]) != 3 for k in KINDS):
            raise ValueError("complete 0/1/2 prefixes for both modalities")
        self.fence.check()
        if (id(self.baselines["image"]), self.baselines["image"]._version) != self._mean_version:
            raise ValueError("frozen baseline changed")

    def outputs(self, state):
        self._ready(state)
        return (
            self.nodes["image"][state.image_steps]["reconstruction"],
            self.nodes["speech"][state.speech_steps]["reconstruction"],
        )

    def terminal_value(self, state):
        self._ready(state)
        # The same old units, now two simultaneous outputs:
        # -.25 - .5*MSE_image - .25*MSE_speech.
        return (
            self.nodes["image"][state.image_steps]["terminal"]
            + self.nodes["speech"][state.speech_steps]["terminal"]
        ) / 2

    def gate_features(self, state):
        self._ready(state)
        pieces = [self.streams[k].context for k in KINDS]
        for kind, step in (("image", state.image_steps), ("speech", state.speech_steps)):
            pieces.extend(v for pair in self.nodes[kind][step]["states"] for v in pair)
        tail = pieces[0].new_tensor([[
            state.image_steps / 2, state.speech_steps / 2,
            state.budget / 2, state.ticks_left / 2,
        ]])
        features = torch.cat([*pieces, tail], dim=1)
        if features.shape != (1, 324) or not bool(torch.isfinite(features).all()):
            raise ValueError("two contexts, full fast state, and physical budget")
        return features

    def completed_work(self):
        events = [e for a in self.journal["attempts"] for e in a["events"]]
        complete = [e for e in events if e["status"] == "SUCCEEDED"]
        return {
            "api_started": len(events), "api_completed": len(complete),
            "declared_dense_macs": sum(
                e["declared_dense_macs_for_completed_call"] for e in complete
            ),
            "failed_model_kernel_work_unknown": any(
                e.get("failed_model_kernel_work_unknown", False) for e in events
            ),
            "status": self.journal["status"],
        }
