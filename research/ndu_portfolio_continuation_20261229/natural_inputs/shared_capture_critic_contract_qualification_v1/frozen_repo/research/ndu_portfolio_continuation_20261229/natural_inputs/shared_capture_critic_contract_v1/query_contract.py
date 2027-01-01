"""Metadata queries and responses; no owner capability or ticket is constructed."""
from dataclasses import asdict, dataclass

from shared_capture_conditional_selector_v1.portfolio_catalog import PaidQuery, catalog

from ._wire import AUTHORITY, canonical, digest, exact, f64, identity, integer, name, object_identity, strict_json
from .artifact_contract import VersionBundle
from .task_contract import FEATURE_DIGEST

MEMBERS = ("controller", "decision", "image", "video")


@dataclass(frozen=True)
class OwnerVersion:
    run_id: str
    process_id: str
    epoch: int
    revision: int
    state_digest: str

    def __post_init__(self):
        name(self.run_id, "run id")
        if type(self.process_id) is not str or self.process_id not in MEMBERS:
            raise ValueError("four explicit owner members")
        integer(self.epoch, "epoch")
        integer(self.revision, "revision")
        digest(self.state_digest, "committed payload digest")

    @classmethod
    def from_mapping(cls, row):
        if type(row) is not dict or set(row) != {
                "run_id", "process_id", "epoch", "revision", "state_digest"}:
            raise ValueError("exact original Frontier serialized fields")
        return cls(**row)


def owner_digest(versions):
    if (type(versions) is not tuple or len(versions) != 4
            or any(type(v) is not OwnerVersion for v in versions)
            or tuple(v.process_id for v in versions) != MEMBERS
            or len({v.run_id for v in versions}) != 1):
        raise ValueError("ordered immutable four-member owner snapshot")
    return identity({v.process_id: asdict(v) for v in versions})


def paid_snapshot(query):
    if type(query) is not PaidQuery:
        raise ValueError("original nominal PaidQuery")
    # Reconstruct through the exact original constructor to recheck its mutable features.
    row = asdict(query)
    row["remaining"] = tuple(row["remaining"])
    checked = PaidQuery(**row)
    raw = canonical(asdict(checked))
    if len(raw) > 8192 or canonical(asdict(query)) != raw:
        raise ValueError("stable bounded paid query snapshot")
    return raw.decode("ascii")


def unpack_paid(text):
    if type(text) is not str:
        raise ValueError("canonical paid query JSON string")
    raw = text.encode("ascii")
    row = strict_json(raw, 8192)
    if type(row) is not dict or "remaining" not in row:
        raise ValueError("paid query object")
    if type(row["remaining"]) is not list:
        raise ValueError("canonical four-axis JSON list")
    row["remaining"] = tuple(row["remaining"])
    query = PaidQuery(**row)
    if canonical(asdict(query)) != raw:
        raise ValueError("canonical paid query bytes")
    return query


def request_context_digest(paid_query):
    query = unpack_paid(paid_snapshot(paid_query))
    return identity(dict(schema="hepta.critic-past-request-context.v1",
        capture_id=query.capture_id, past_rgb_sha256=query.past_rgb_sha256,
        feature_schema_digest=FEATURE_DIGEST, features=query.features))


@dataclass(frozen=True)
class CriticQuery:
    bundle_digest: str
    paid_query_json: str
    owner_versions: tuple[OwnerVersion, ...]
    plan_keys: tuple[str, ...]

    def __post_init__(self):
        digest(self.bundle_digest, "exact task/model/bank/critic bundle")
        anchor = owner_digest(self.owner_versions)
        query = unpack_paid(self.paid_query_json)
        if (query.owner_anchor_digest != anchor
                or self.owner_versions[0].run_id != query.run_id):
            raise ValueError("paid query differs from complete owner anchor")
        if (type(self.plan_keys) is not tuple
                or self.plan_keys != tuple(plan["key"] for plan in catalog(query))):
            raise ValueError("every feasible frozen-prefix plan in canonical order")

    def identity(self):
        return object_identity(self)


def make_query(bundle, paid_query, owner_versions):
    """Call only after the original adapter's real pending/ticket checks.

    This function does not establish that those checks happened. Its result is
    metadata only and must never substitute for JointOwner or JointForward.
    """
    if type(bundle) is not VersionBundle:
        raise ValueError("nominal immutable version bundle")
    frozen = paid_snapshot(paid_query)
    query = unpack_paid(frozen)
    bindings = bundle.scientific_bindings
    expected_context = request_context_digest(query)
    if (query.objective_digest != bindings.objective_digest
            or query.model_family_generation != bindings.model_generation
            or query.binding_set_digest != bundle.owner_binding_set_digest
            or bindings.context_digest != expected_context):
        raise ValueError("actual paid query uses a different objective/model")
    result = CriticQuery(bundle.identity(), frozen, owner_versions,
                         tuple(plan["key"] for plan in catalog(query)))
    if paid_snapshot(paid_query) != frozen:
        raise ValueError("paid query changed while copying")
    return result


@dataclass(frozen=True)
class PlanPrediction:
    plan_key: str
    generation_value_bits: str

    def __post_init__(self):
        name(self.plan_key, "plan key")
        f64(self.generation_value_bits, "finite F64 predicted generation value")


@dataclass(frozen=True)
class CriticResponse:
    query_digest: str
    critic_generation: str
    target_digest: str
    predictions: tuple[PlanPrediction, ...]
    authority: str = AUTHORITY
    uniform_error_bound: None = None

    def __post_init__(self):
        for key in ("query_digest", "critic_generation", "target_digest"):
            digest(getattr(self, key), key)
        if (type(self.predictions) is not tuple or not 1 <= len(self.predictions) <= 10
                or any(type(x) is not PlanPrediction for x in self.predictions)
                or len({x.plan_key for x in self.predictions}) != len(self.predictions)):
            raise ValueError("one immutable prediction per explicit plan")
        if type(self.authority) is not str or self.authority != AUTHORITY or self.uniform_error_bound is not None:
            raise ValueError("no execution authority or unproved error bound")

    def identity(self):
        return object_identity(self)


def validate_response(bundle, query, response, live_paid_query, live_owner_versions):
    """Re-read actual live state externally; this returns no selectable action."""
    if type(query) is not CriticQuery or type(response) is not CriticResponse:
        raise ValueError("nominal query and response")
    live = make_query(bundle, live_paid_query, live_owner_versions)
    if query != live:
        raise ValueError("stale query, including epoch even when revision is unchanged")
    if (response.query_digest != query.identity()
            or response.critic_generation != bundle.critic.generation()
            or response.target_digest != bundle.critic.target.identity()
            or tuple(x.plan_key for x in response.predictions) != query.plan_keys):
        raise ValueError("response belongs to different query/critic/target/catalog")
    bound = exact(bundle.task.profile_words[4], "support bound")
    if any(not -bound <= exact(x.generation_value_bits, "predicted value") <= 0
           for x in response.predictions):
        raise ValueError("predicted value outside the fixed invariant box")
    return dict(schema="hepta.critic-response-metadata-check.v1", authority=AUTHORITY,
        query_digest=query.identity(), response_digest=response.identity(),
        task_preference_digest=bundle.task.identity(), predictions=len(response.predictions),
        uniform_error_bound=None, actual_owner_admission_verified_by_this_module=False,
        selected_action=None, model_execution_performed=False,
        full_setup_value=None, scope="identity, freshness and value domain only")
