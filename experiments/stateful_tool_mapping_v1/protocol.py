"""Fixed public identification controller; no owner, tool, clock or native authority.

PRETEST. Host must pin the full actual current Artifact and preserve every input
before calling this data-only code. No returned dictionary is a use capability.
"""
from . import _epoch
from experiments.stateful_tool_loop_v2.common import TOOL_PROFILE, name, nonce, sha
from experiments.stateful_tool_loop_v2.exposure import parse
from experiments.stateful_tool_loop_v2.stage_belief import restore

OLD_PINS = (
    "c0ff1662ffa082547fd9f6cdbdb01b4f191695067622a3d40074bc0e81f4438a",
    "07b10e1c4c8018f3030083449c80a32d159bd00c97c1d420a47bcd718c947eb7",
    "d45c7dfa15bfaaf1678c662d33165d749c48b7c4410bec6ca9c038dc7f258827",
    "2eea2090dc1080e1a4553cd36a4424e6756433a2f71abc4a94f73d1ce88973e5",
    "7880df5c0832883004712e05b3eef6b2cc5c37d94555dcc53ed38f3c0edaf87f",
    "15a4487e7eec7e388b45201b0f3dfc4447c704c8047e7b79114130e4c1d77d3a",
    "d35aadaaab37b0d78b1e178ff8d15564a8b36a32027d0bb859d08191c4973e1a",
    "d06c69f073c5731ca0d0177fca7a5e14a673f731b53d68cbfa897d49d014e527",
    "4306ed62a04f68ccf3116685ef1592947e0fd6e014c5e5d5ba0d1e05947712e1",
    "9cf95ae68a78320ecd6fdb788c9bec11e197415c23b47ed20eddf96b52d63565",
    "363dd54d29b9ea6750b7843be3a003a0f595b58e3cdfa76ce3853c3644dbff7c",
    "93ddb6f4976b2031f6db45bdb3ab846788dfc424e4123c3c573324ec76662646",
    "0a8078ed50fec890077ad73000990104cf2656892580582b416070b7f37c0405",
    "63349862e561a14e2c45d39510e4c358b2244ed2b847461f2efefcb23ad524a0",
)
OLD_WINDOWS = {tuple(OLD_PINS[i] for i in indices) for indices in ((4, 5, 6), (9, 10, 11))}
CONTEXT = "ed71723ecd3cc610a744e329346f17b30f0c4fd2c8dc03fd3d7e0b6cbe1f15ef"
REMAINING = {"square", "floor_half", "mod_five", "add_seven"}
PROBE_VALUES = {121: "square", 5: "floor_half", 1: "mod_five", 18: "add_seven"}
FIXED = dict(k0="increment", k1="decrement", k2="double", k3="negate")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def initial_view(checkpoint):
    sources, windows = restore(checkpoint)
    _require({sha(raw) for raw in sources} == set(OLD_PINS), "exact original fourteen-body prior required")
    _require({tuple(w["public_body_sha256"]) for w in windows} == OLD_WINDOWS, "complete original two windows required")
    contexts = checkpoint["derived"]["contexts"]
    _require(len(contexts) == 1, "one original conditional context required")
    belief, context = contexts[0], contexts[0]["context"]
    _require(context["context_id"] == CONTEXT and context["tokens"] == [f"k{i}" for i in range(8)], "original ordered context required")
    expected = {token: [function] for token, function in FIXED.items()}
    expected.update({f"k{i}": sorted(REMAINING) for i in range(4, 8)})
    _require(belief["compatible_bijections"] == 24 and belief["possibilities"] == expected, "original twenty-four hypotheses required")
    return sources, windows, context


def probe_request(index, run_id, context):
    _require(type(index) is int and 0 <= index < 3, "exact fixed probe index required")
    name(run_id)
    request_id = f"{run_id}_probe_{index+1}"
    name(request_id)
    return dict(profile=TOOL_PROFILE, deployment_id=context["deployment_id"], revision=context["revision"],
                request_id=request_id, operation="probe", arguments=dict(token=f"k{index+4}", input=11))


def _observations(raw_probes, run_id, context, world_id, episode_id, old_sources):
    _require(type(raw_probes) is list and len(raw_probes) <= 3, "bounded ordered complete probe originals required")
    nonce(world_id)
    nonce(episode_id)
    _require(world_id != "15553b5251f6e35cc4f1365c8293a281565f783d2b9f58dcc2acbf7719b85d67",
             "old world is not this new task")
    old_identities = {parse(raw)["source_id"] for raw in old_sources}
    seen_sources, seen_functions, facts = set(), set(), []
    for index, raw in enumerate(raw_probes):
        value = parse(raw)
        _require(value["context"] == context and value["world_id"] == world_id and value["episode_id"] == episode_id,
                 "probe must use the fixed task context, new world and episode")
        _require(value["request"] == probe_request(index, run_id, context), "fixed probe request or order changed")
        _require(value["source_id"] not in seen_sources | old_identities,
                 "old or repeated source identity cannot become a new probe")
        _require(sha(raw) not in OLD_PINS, "historical body is not a fresh probe")
        seen_sources.add(value["source_id"])
        observed = value["observation"]
        _require(observed["resolution"] == "new", "unknown, replay or rejected exposure cannot identify a function")
        outcome = observed["outcome"]
        y = outcome.get("staged_value")
        _require(type(y) is int and y in PROBE_VALUES
                 and outcome == dict(status="OBSERVED", input=11, staged_value=y), "complete admissible actual probe value required")
        function = PROBE_VALUES[y]
        _require(function not in seen_functions, "observations contradict the fixed bijection")
        seen_functions.add(function)
        facts.append(dict(token=f"k{index+4}", function=function, body_sha256=sha(raw)))
    return facts


def next_fixed_probe(checkpoint, raw_probes, run_id, world_id, episode_id):
    sources, _, context = initial_view(checkpoint)
    facts = _observations(raw_probes, run_id, context, world_id, episode_id, sources)
    _require(len(facts) < 3, "all fixed probes returned; native Continue/cold restore must precede action planning")
    return probe_request(len(facts), run_id, context)


def continued_readiness(prior, raw_probes, updated, run_id, world_id, episode_id):
    sources, windows, context = initial_view(prior)
    facts = _observations(raw_probes, run_id, context, world_id, episode_id, sources)
    _require(len(facts) == 3, "all three original probes required")
    new_sources, new_windows = restore(updated)
    _require(set(new_sources) == set(sources+raw_probes) and new_windows == windows,
             "complete continued state must retain all old sources and windows plus exactly three new probes")
    expected = dict(FIXED)
    expected.update({fact["token"]: fact["function"] for fact in facts})
    left = REMAINING-set(expected.values())
    _require(len(left) == 1, "unique unqueried function required")
    expected["k7"] = next(iter(left))
    beliefs = updated["derived"]["contexts"]
    _require(len(beliefs) == 1 and beliefs[0]["context"] == context
             and beliefs[0]["compatible_bijections"] == 1
             and beliefs[0]["possibilities"] == {token: [function] for token, function in expected.items()},
             "actual restored complete state does not contain the uniquely identified mapping")
    return dict(schema=_epoch, square_token=next(t for t, f in expected.items() if f == "square"),
                actual_probe_body_sha256=[fact["body_sha256"] for fact in facts],
                complete_mapping=expected, initial_value=17, goal_value=289,
                next_required_operation="actual_fresh_read", mapping_hypotheses=1, actual_probe_count=3,
                native_authority=False, historical_execution_custody=False, independent_science_n=0,
                adoption="NO_ADOPTION", meaning="conditional public data; current native use and world state require external owners")
