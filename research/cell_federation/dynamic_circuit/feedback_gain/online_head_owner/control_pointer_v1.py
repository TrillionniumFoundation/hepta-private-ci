"""Narrow failure-handler unit control; no native initialization is simulated."""
from dataclasses import dataclass
from threading import Lock

from research.cell_federation.memory_router_adapter.records import digest, require
from .owner_v1 import EditableFeedbackOwner
from .records_v1 import Live, Q, Snapshot


@dataclass(frozen=True)
class Marker:
    name: str

    @property
    def identity(self):
        return digest(("narrow-pointer-control:"+self.name).encode())


def run_pointer_control():
    owner = EditableFeedbackOwner.__new__(EditableFeedbackOwner)
    owner._lock, owner._label = Lock(), "pointer-unit"
    owner._sealed, owner._journal_failed = False, True
    owner._attempts, owner._events, owner._publications = ["already-attempted"], [], []
    owner._origins = {"consumed-origin":Marker("origin")}
    owner._gains = {"issued-gain":Marker("gain")}
    owner._models = {"old-source":Marker("old-model"), "new-source":Marker("new-model")}
    owner._last_failure = None
    old_snapshot = Snapshot("pointer-unit", 4, digest(b"context"), 1,
        Marker("old-active"), Marker("old-pending"), 0, (Q//2,)*8,
        Marker("anchor"), False, b"{}")
    new_snapshot = Snapshot("pointer-unit", 5, old_snapshot.context_identity, 2,
        Marker("new-active"), Marker("new-pending"), 36864, (Q//2+1,)*8,
        old_snapshot.anchor, False, b"{}")
    old = Live(old_snapshot, ((1, old_snapshot.state),), (Marker("old-map"),),
               (Marker("old-latest"),)*4, ("old-source",))
    new = Live(new_snapshot, ((1, old_snapshot.state), (2, new_snapshot.state)),
        (Marker("old-map"), Marker("new-map-prefix-36864")),
        (Marker("new-latest-real-map-marker"),)*4, ("old-source", "new-source"))
    owner._live = new
    with owner._lock:
        owner._failed(old, b"{}", RuntimeError("injected_after_Live_before_flag"),
                      False, operation="pointer_window_unit")
    actual = owner._live
    require(actual.snapshot.poisoned and actual.snapshot.revision == 6
            and actual.snapshot.transition == 2 and actual.snapshot.prefix == 36864
            and actual.snapshot.state == new_snapshot.state
            and actual.snapshot.active is new_snapshot.active
            and actual.snapshot.pending is new_snapshot.pending
            and actual.snapshot.anchor is new_snapshot.anchor
            and actual.states is new.states and actual.maps is new.maps
            and actual.latest is new.latest and actual.state_models is new.state_models,
            "pointer_window_preserves_all_actual_new_live_fields")
    failure = owner._last_failure
    require(failure["already_published"] is True
            and failure["local_publication_flag"] is False
            and failure["publication_flag_disagrees"] is True,
            "pointer_window_actual_vs_local_flag")
    expected = owner.snapshot()
    operations = (
        ("enter", lambda:owner.enter(None, expected=expected)),
        ("stage", lambda:owner.stage(None, expected=expected)),
        ("advance", lambda:owner.advance(value_ages=(0,)*8, feature_ages=(0,)*8,
            memory_ages=(0,)*8, parameter_age=0, expected=expected)),
        ("diagnose", lambda:owner.diagnose(expected=expected)),
        ("seal", lambda:owner.seal(expected=expected)),
    )
    refusals = []
    for name, call in operations:
        try:
            call()
        except ValueError as exc:
            require("poisoned_or_exhausted" in str(exc) or "seal_current_usable" in str(exc),
                    "pointer_unit_expected_poison_refusal")
            refusals.append(dict(operation=name, error=str(exc)))
        else:
            raise ValueError("poisoned_execution_entry_accepted:"+name)
        require(owner._live is actual, "poison_refusal_did_not_change_live")
    history = owner.histories()
    require(history["states"] is new.states and history["maps"] is new.maps
            and history["state_models"] == ("old-source", "new-source")
            and owner.events() == (), "poisoned_read_only_audit_access")
    return dict(status="passed", scope="direct failure handler with opaque immutable markers",
        real_native_lease_executed=False, model_calls=0, host_pairs=0,
        target_state=new_snapshot.state, target_transition=2, target_prefix=36864,
        target_active=new_snapshot.active.identity, target_pending=new_snapshot.pending.identity,
        target_lineage=actual.state_models, poisoned=True, failure=failure,
        refused_public_operations=refusals, read_only_audit_available=True)
