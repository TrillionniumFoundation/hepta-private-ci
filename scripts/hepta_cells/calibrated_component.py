"""Frozen MEM/GRU inference with a constrained scalar semantic readout.

The exact existing SemanticComponent/heads route is reused. Alpha is a readout
parameter, not an additional post-head transform: the Bundle calibration field
keeps its original no-post-head-transform meaning. Source changes require a
different provider binding, not a local alpha update. This is stateless full-
episode inference; no recurrent stream is migrated or trained here.
"""

import numpy as np

from .bundle import REQUIRED, validate_local_update
from .component_types import CellError, digest
from .semantic import (
    CallableFeatureBackend,
    LocalHead,
    LocalObjective,
    SemanticBinding,
    SemanticCell,
    SharedSemanticPool,
)
from .semantic_component import SemanticComponent, semantic_bundle
from .temporal_component import TemporalComponent


class CalibratedCombiner:
    """Build immutable scalar-readout candidates over one pinned source pair.

    Source identities bind actual parameters, source bundles and configuration.
    The host must separately retain and verify their checkpoint files. Local
    work-unit accounting remains the existing semantic policy; ``costs`` adds
    attempted source calls and dense MAC of returned source operators. Partial
    failed-call arithmetic is unmeasured; these are not hardware FLOPs/energy.
    """

    def __init__(self, pair):
        if (
            type(pair) is not tuple
            or len(pair) != 2
            or type(pair[0]) is not SemanticComponent
            or type(pair[1]) is not TemporalComponent
        ):
            raise CellError("the canonical frozen MEM/GRU pair is required")
        self._mem, self._pred = pair
        expected_binding = SemanticBinding(
            *(digest(["joint-continual-input-v1", name]) for name in REQUIRED[:5])
        )
        if self._mem._cell.binding != expected_binding:
            raise CellError(
                "only the original identity MEM provider without a domain is admitted"
            )
        head, config = self._mem._cell.head, self._pred.kernel.config
        if (
            head.first.shape != (11, 2)
            or head.second is not None
            or (
                config.kind,
                config.input_dim,
                config.action_dim,
                config.output_dim,
                config.hidden_dim,
            )
            != ("gru", 5, 1, 2, 6)
        ):
            raise CellError(
                "only the original 11-to-2 MEM and 6-event GRU profile is admitted"
            )
        self._profile = self._current_profile()
        source = digest(self._profile)
        self.binding = SemanticBinding(
            base=source,
            model=digest(["frozen-mem-gru-pair", source]),
            encoder=digest(["full-episode-six-by-five-to-sum-margin-v1", source]),
            tokenizer=digest("numeric-episode-no-tokenizer-v1"),
            numeric_profile=digest("float64-binary-margin-zero-action-fresh-hidden-v1"),
        )
        self._costs = {
            "source_forward_calls": 0,
            "source_rows": 0,
            "source_dense_mac": 0,
        }
        self._backend = CallableFeatureBackend(
            self.binding,
            1,
            self._encode,
            lambda: digest(self._current_profile()),
            (*head.arrays, *self._pred.kernel._model.params.values()),
        )
        self.pool = SharedSemanticPool()
        self.pool.register_backend(self._backend)

    def _current_profile(self):
        return {
            "schema": "hepta.calibrated-combiner.v1",
            "source_identities": [
                self._mem.identity.digest,
                self._pred.identity.digest,
            ],
            "input": "6x5 numeric episode; two public constant one-hot contexts",
            "combination": "MEM margin plus fresh-hidden GRU margin; zero action",
            "readout": "logits=[0,alpha*(m+q)]; zero margin selects class zero",
        }

    @property
    def profile(self):
        self._backend.assert_frozen()
        return self._current_profile()

    @property
    def costs(self):
        return dict(self._costs)

    def _encode(self, inputs):
        episodes = np.asarray(inputs, dtype=np.float64)
        if (
            episodes.ndim != 3
            or episodes.shape[1:] != (6, 5)
            or not np.isfinite(episodes).all()
        ):
            raise CellError("finite complete six-event episodes required")
        context, first = episodes[:, 0, 2:], episodes[:, 0, :2]
        task = np.argmax(context, axis=1)
        if (
            np.any(task > 1)
            or not np.array_equal(context, np.eye(3)[task])
            or not np.array_equal(
                episodes[:, :, 2:],
                np.broadcast_to(context[:, None], (len(episodes), 6, 3)),
            )
        ):
            raise CellError(
                "public context must be original task zero/one throughout the episode"
            )
        features = np.concatenate(
            (first, context, (context[:, :, None] * first[:, None]).reshape(-1, 6)),
            axis=1,
        )
        n = len(episodes)
        self._costs["source_forward_calls"] += 1
        m = self._mem._cell.head.predict(features)
        self._costs["source_dense_mac"] += n * 11 * 2
        self._costs["source_forward_calls"] += 1
        q = self._pred.kernel._model.forward(episodes, np.zeros((len(episodes), 1)))
        self._costs["source_dense_mac"] += n * (3 * 6 * (5 * 6 + 6 * 6) + 7 * 6 + 6 * 2)
        self._costs["source_rows"] += n
        return ((m[:, 1] - m[:, 0]) + (q[:, 1] - q[:, 0]))[:, None]

    def model(self, alpha, artifact_id, *, cell_id="calibration", bundle=None):
        self._backend.assert_frozen()
        if type(alpha) is not float or not np.isfinite(alpha) or not 0 <= alpha <= 1:
            raise CellError("alpha must be a finite canonical float in [0,1]")
        cell = SemanticCell(
            cell_id,
            self.binding,
            LocalHead(np.array([[0.0, alpha]]), np.zeros(2)),
            LocalObjective(
                "cross_entropy", 2, "independent-binary-profile-admission-v1"
            ),
        )
        return SemanticComponent(
            self.pool,
            cell,
            semantic_bundle(cell, artifact_id) if bundle is None else bundle,
        )

    def candidate(
        self, source, alpha, *, artifact_id, dataset, update_rule, evaluation_profile
    ):
        self._backend.assert_frozen()
        if (
            type(source) is not SemanticComponent
            or source._cell.binding != self.binding
        ):
            raise CellError("alpha update cannot change its source pair or provider")
        head = source._cell.head
        if (
            head.second is not None
            or head.first.shape != (1, 2)
            or head.first[0, 0] != 0
            or not 0 <= head.first[0, 1] <= 1
            or np.any(head.bias != 0)
        ):
            raise CellError("source is not the constrained scalar readout")
        target = self.model(alpha, artifact_id, cell_id=source._cell.cell_id)
        bundle = source.bundle.successor(
            artifact_id,
            target.bundle.components,
            dataset,
            update_rule,
            evaluation_profile,
        )
        validate_local_update("shared_semantic", source.bundle, bundle, "heads")
        return self.model(
            alpha, artifact_id, cell_id=source._cell.cell_id, bundle=bundle
        )
