"""Independent fifteen-route catalog; no model, owner mutation or inverse solve."""
from copy import deepcopy
from dataclasses import asdict, dataclass
from struct import pack
from shared_capture_conditional_selector_v1.portfolio_catalog import (
    AXES, HORIZON, PROFILE, PRICE_SPEC, COSTS, PaidQuery)
from shared_capture_conditional_selector_v1.return_contract import (
    canonical, digest, sha, SCORE_SPEC)

MODEL_MEMBERS = ("image", "image_copy", "video")
ALL_MEMBERS = (*MODEL_MEMBERS, "decision")
IMAGE_MODES = ("omit", "neural", "known_copy")
COPY_QUOTE = (0, 0, 0, 3136)
BASE_CATALOG_SHA = "a943a34a6451c0b7bdc53d6fd80fdbe24c358759c90c5f2805716da9f99b4d66"
COPY_ADAPTER_SHA = "e2a97a92bfa553173d7d2de96d3139f3160ac0ad484b536b1d302c48eafd60bb"
WORK = dict(catalog_attempts=0, plan_attempts=0, plan_completions=0,
            choice_encodes=0, choice_validations=0, step_validations=0)


def integer(value, maximum, label):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(label)
    return value


@dataclass(frozen=True)
class CopyTask:
    source_generation: str
    model_family_generation: str
    legacy_resource_digest: str
    train_bank_raw_sha256: str

    def __post_init__(self):
        for key, value in asdict(self).items():
            sha(value, key)

    def resources(self):
        return dict(schema="hepta.copy-catalog-resources.v1",
            legacy_resource_digest=self.legacy_resource_digest,
            source_generation=self.source_generation,
            model_members=list(MODEL_MEMBERS), members=list(ALL_MEMBERS),
            physical_axes=list(AXES), copy_initialize=list(COPY_QUOTE),
            copy_adapter_sha256=COPY_ADAPTER_SHA, maximum_operations=32,
            unused_image_member_requires_stop=True,
            retained_storage_additional_to_four_axes=True,
            host_time_measured_separately=True)

    def resource_digest(self):
        return digest(self.resources())

    def descriptor(self):
        return dict(schema="hepta.known-image-copy-task15.v1",
            **asdict(self), resource_profile=self.resources(),
            base_catalog_sha256=BASE_CATALOG_SHA,
            profile_words=[pack(">d", x).hex() for x in PROFILE],
            prices=deepcopy(PRICE_SPEC), terminal_score=deepcopy(SCORE_SPEC),
            image_modes=list(IMAGE_MODES), video_prefixes=list(range(5)),
            legal_members=list(ALL_MEMBERS), generation_slots=HORIZON,
            cleanup="stop every unfinished model member and decision, then close",
            information="past frames0..3; terminal future revelation only",
            scope="known-frame3 reconstruction and original future video",
            semantic_generation_claim=False)

    def identity(self):
        return digest(self.descriptor())


def validate_query(task, query):
    if type(task) is not CopyTask or type(query) is not PaidQuery:
        raise ValueError("new task and original strict paid-query wire type")
    task.__post_init__()
    query.__post_init__()
    if (query.objective_digest != task.identity()
            or query.model_family_generation != task.model_family_generation):
        raise ValueError("fifteen-route task/model binding differs")


def quote(member, action):
    if member not in MODEL_MEMBERS:
        raise ValueError("three generation member keys")
    if action == "stop":
        return (0, 0, 0, 0)
    if member == "image_copy" and action == "initialize":
        return COPY_QUOTE
    key = (member, action)
    if key not in COSTS:
        raise ValueError("unsupported actual member action")
    return COSTS[key]


def physical(actions):
    actions = tuple(actions)
    members = [member for member, _ in actions]
    if (len(members) != len(set(members))
            or {"image", "image_copy"}.issubset(members)):
        raise ValueError("unique members and at most one image route")
    costs = [quote(member, action) for member, action in actions]
    return tuple(sum(cost[j] for cost in costs) for j in range(4))


def stage_fee(actions):
    return (sum(a*b for a, b in zip(physical(actions),
                PRICE_SPEC["resource_ticks_per_unit"]))
            + (1+len(actions))*PRICE_SPEC["owner_operation_ticks"])


def image_member(mode):
    if mode not in IMAGE_MODES:
        raise ValueError("frozen image route")
    return {"omit": None, "neural": "image", "known_copy": "image_copy"}[mode]


def route_key(mode, video):
    image_member(mode)
    integer(video, 4, "video prefix")
    return ({"omit": "image0", "neural": "image1",
             "known_copy": "imagecopy"}[mode] + "_video" + str(video))


def make_plan(task, mode, video):
    WORK["plan_attempts"] += 1
    selected_image = image_member(mode)
    integer(video, 4, "video prefix")
    progress, used, operations, steps = [0, 0, 0], [0]*4, 0, []
    for slot in range(HORIZON):
        actions = []
        if mode == "neural" and slot < 2:
            actions.append(("image", "initialize" if slot == 0 else "readout"))
        elif mode == "known_copy" and slot == 1:
            actions.append(("image_copy", "initialize"))
        if slot < 2*video:
            action = "initialize" if slot == 0 else ("readout" if slot % 2 else "advance")
            actions.append(("video", action))
        cost = physical(actions)
        for member, _ in actions:
            progress[MODEL_MEMBERS.index(member)] += 1
        used = [a+b for a, b in zip(used, cost)]
        operations += 1+len(actions)
        steps.append(dict(slot=slot, actions=[list(a) for a in actions],
            progress_after=list(progress), physical_cost=list(cost),
            cumulative_physical=list(used),
            cumulative_owner_operations=operations, fee_rate_ticks=stage_fee(actions)))
    cleanup = [(member, "stop") for member in ("image", "image_copy")
               if member != selected_image]
    if video < 4:
        cleanup.append(("video", "stop"))
    cleanup.append(("decision", "stop"))
    cleanup_operations = 1+len(cleanup)
    steps[-1]["fee_rate_ticks"] += (cleanup_operations+1)*PRICE_SPEC["owner_operation_ticks"]
    WORK["plan_completions"] += 1
    return dict(schema="hepta.copy-catalog-plan.v1", task_digest=task.identity(),
        key=route_key(mode, video), image_mode=mode, video=video,
        model_members=list(MODEL_MEMBERS), steps=steps, physical_cost=used,
        generation_owner_operations=operations, cleanup_actions=[list(a) for a in cleanup],
        cleanup_owner_operations=cleanup_operations, close_owner_operations=1)


def catalog(task, query):
    WORK["catalog_attempts"] += 1
    validate_query(task, query)
    plans = []
    for mode in IMAGE_MODES:
        for video in range(5):
            p = make_plan(task, mode, video)
            final_ops = (query.used_operations_post_admit + p["generation_owner_operations"]
                         + p["cleanup_owner_operations"] + p["close_owner_operations"])
            if (any(cost > left for cost, left in zip(p["physical_cost"], query.remaining))
                    or final_ops > query.maximum_operations):
                continue
            plans.append(p)
    if not plans:
        raise ValueError("no feasible plan including no-output")
    return plans


def choose_wire(task, query, key):
    """A value-free plan reference. This object has no execution authority."""
    WORK["choice_encodes"] += 1
    plans = catalog(task, query)
    plan = next((p for p in plans if p["key"] == key), None)
    if plan is None:
        raise ValueError("selected key is outside the feasible new catalog")
    return dict(schema="hepta.copy-catalog-choice.v1", authority="DENY_ALL",
        task_digest=task.identity(), query=asdict(query),
        plan_key=key, plan_digest=digest(plan))


def unpack_choice(task, choice):
    WORK["choice_validations"] += 1
    keys = {"schema", "authority", "task_digest", "query", "plan_key", "plan_digest"}
    if (type(choice) is not dict or set(choice) != keys
            or choice["schema"] != "hepta.copy-catalog-choice.v1"
            or choice["authority"] != "DENY_ALL" or choice["task_digest"] != task.identity()):
        raise ValueError("new non-authorizing catalog-choice schema")
    if type(choice["query"]) is not dict:
        raise ValueError("exact paid-query fields")
    row = deepcopy(choice["query"])
    if type(row.get("remaining")) not in (tuple, list):
        raise ValueError("four remaining axes")
    row["remaining"] = tuple(row["remaining"])
    query = PaidQuery(**row)
    expected = choose_wire(task, query, choice["plan_key"])
    if canonical(expected) != canonical(choice):
        raise ValueError("choice/query/plan identity mismatch")
    plan = next(p for p in catalog(task, query) if p["key"] == choice["plan_key"])
    return query, plan


def next_step(task, choice, slot, progress, remaining, used_operations):
    WORK["step_validations"] += 1
    query, plan = unpack_choice(task, choice)
    integer(slot, HORIZON-1, "generation slot")
    if (type(progress) is not tuple or len(progress) != 3
            or type(remaining) is not tuple or len(remaining) != 4):
        raise ValueError("three real member indices and four actual remaining axes")
    for n in progress:
        integer(n, 8, "member action index")
    for n in remaining:
        integer(n, (1 << 63)-1, "remaining resource")
    integer(used_operations, query.maximum_operations, "actual owner operations")
    before = None if slot == 0 else plan["steps"][slot-1]
    expected_progress = (0, 0, 0) if before is None else tuple(before["progress_after"])
    costs = (0, 0, 0, 0) if before is None else tuple(before["cumulative_physical"])
    operations = 0 if before is None else before["cumulative_owner_operations"]
    if (progress != expected_progress
            or remaining != tuple(a-b for a, b in zip(query.remaining, costs))
            or used_operations != query.used_operations_post_admit+operations):
        raise ValueError("actual post-restore progress/budget/owner clock differs")
    return deepcopy(plan["steps"][slot])


def validate_output_counts(plan, counts):
    if type(counts) is not dict or set(counts) != set(MODEL_MEMBERS):
        raise ValueError("three output histories under real member keys")
    for value in counts.values():
        integer(value, 4, "output history length")
    expected = dict(image=int(plan["image_mode"] == "neural"),
        image_copy=int(plan["image_mode"] == "known_copy"), video=plan["video"])
    if counts != expected or counts["image"]+counts["image_copy"] > 1:
        raise ValueError("missing, duplicate or wrong-route image/video output")
    return {"image": image_member(plan["image_mode"]), "video": "video"}
