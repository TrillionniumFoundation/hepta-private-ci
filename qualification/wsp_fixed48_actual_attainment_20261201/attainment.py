"""One fixed saved Q147 clone: original shape readouts and exact old-DAG attainment."""
from fractions import Fraction
import io
import json
import os
import numpy as np
import data_contract as dc
import value_graph as vg
import exact_dag_certificate as exact
import policy_cell
from attainment_io import digest, encoded, gunzip_json, original_world_arrays, pin, put, save_arrays, save_json


def words(value, dtype="<f8"):
    return np.ascontiguousarray(value, dtype=dtype).tobytes()


def rational_pair(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def advance(work, name, amount=1):
    work[name] = work.get(name, 0) + amount


def prepare_worlds(original, original_raw, legacy, system, parent, hidden_raw,
                   directory, work, budget, stage):
    spec = original["fits"]["53"]
    with np.load(io.BytesIO(hidden_raw), allow_pickle=False) as archive:
        if archive.files != ["H"]:
            raise ValueError("one original H array")
        hidden = archive["H"]
    advance(work, "original_hidden_arrays_decoded")
    if (hidden.dtype != np.dtype("<f8") or hidden.shape != (29215, 49)
            or not np.isfinite(hidden).all() or np.any(np.abs(hidden) > 1)
            or not np.all(hidden[:, 48] == 1)):
        raise ValueError("complete original cached tanh48/bias1 array")
    old = legacy["result"]
    if (old["status"] != "COMPLETE" or not old["all_original_numerical_word_identities_match"]
            or not old["all_original_input_files_unchanged"]):
        raise ValueError("completed original target reconstruction required")
    if old["reconstructed_word_pins"] != legacy["expected_word_pins"]:
        raise ValueError("same original system word identity")
    expected_worlds = {x["world_index"]: x for x in old["worlds"]}
    systems = {x["world_index"]: x for x in system["worlds"]}
    if (len(spec["graphs"]) != 32 or len(expected_worlds) != 32 or len(systems) != 32
            or set(expected_worlds) != set(systems)):
        raise ValueError("all32 original world identities")
    prepared = []
    for item in spec["graphs"]:
        budget()
        index = item["world_index"]
        graph = gunzip_json(original_raw[item["graph"]["path"]])
        h = hidden[item["row_start"]:item["row_end"]]
        n = len(graph["states"])
        if (h.shape != (n, 49) or n > 1000
                or dc.digest(dc.canonical(graph["keys"]).encode()) != item["state_order_sha256"]
                or graph["state_order_sha256"] != item["state_order_sha256"]):
            raise ValueError("original state order and H row slice")
        record = legacy["records"][index]
        raw_arrays = legacy["arrays"][index]
        if ({k: record[k] for k in expected_worlds[index]} != expected_worlds[index]
                or pin(raw_arrays) != record["arrays"]
                or record["graph_pin"] != {k: item["graph"][k] for k in ("bytes", "sha256")}
                or record["state_order_sha256"] != item["state_order_sha256"]):
            raise ValueError("complete original world snapshot binding")
        cached = original_world_arrays(raw_arrays, n)
        advance(work, "old_world_array_members_decoded", 3)
        if digest(words(cached["scores"])) != record["scores_word_sha256"]:
            raise ValueError("saved original full six-score words")
        desired = cached["actions"].tolist()
        advance(work, "support_graph_validations_attempted")
        checked = exact.validate(graph, desired, desired)
        advance(work, "support_graph_validations_completed")
        support = policy_cell.positive_support(checked, desired, work, budget)
        if (len(support) != record["support_nodes"]
                or len(support) != systems[index]["support_nodes"]
                or record["support_unique"] is not True
                or systems[index]["support_unique"] is not True):
            raise ValueError("original selected positive-support census")
        expected_id = [x for x in system["identities"] if x["world_index"] == index]
        if [dict(world_index=index, **x) for x in record["constraint_identities"]] != expected_id:
            raise ValueError("same original selected-cell row identities")
        for row in expected_id:
            if row["node"] not in support or desired[row["node"]] != row["winner"]:
                raise ValueError("target action does not define original cell")
        mutable = {row["node"] for row in expected_id}
        advance(work, "selected_mutable_support_nodes", len(mutable))
        advance(work, "selected_fixed_only_support_nodes", len(support) - len(mutable))
        advance(work, "KEEP_score_calls_attempted")
        scores, belief, logits = vg.strict_scores(parent, h)
        advance(work, "KEEP_score_calls_completed")
        advance(work, "KEEP_score_rows_completed", n)
        raw_pin = save_arrays(directory, "KEEP_" + str(index) + ".npz",
                              scores=scores, belief=belief, logits=logits)
        advance(work, "KEEP_raw_snapshots_saved")
        if words(scores) != words(cached["scores"]):
            raise ValueError("complete original KEEP six-score parity rejected")
        winners = [max((a for a in exact.TERMINAL if mask[a]),
                       key=lambda a: (float(scores[node, a]), -a))
                   for node, mask in enumerate(graph["masks"])]
        if winners != cached["terminal_winners"].tolist():
            raise ValueError("original fixed-B terminal winner mismatch")
        advance(work, "KEEP_six_score_parity_passes")
        save_json(directory, "PREFLIGHT_" + str(index) + ".json", dict(
            world_index=index, graph_pin=record["graph_pin"], arrays_pin=record["arrays"],
            full_six_score_words_equal=True, fixed_terminal_winners_equal=True,
            target_action_sha256=digest(words(cached["actions"], "i1")),
            positive_support=support, support_nodes=len(support),
            mutable_support_nodes=len(mutable), fixed_only_support_nodes=len(support) - len(mutable),
            raw_forward=raw_pin,
            old_exact_target_not_reoptimized=True))
        prepared.append(dict(index=index, graph=graph, H=h, scores=cached["scores"],
                             desired=desired, support=support, source_record=record))
        stage("KEEP_WORLD_PARITY_COMPLETE")
    if (sum(len(x["support"]) for x in prepared) != 251
            or work.get("selected_mutable_support_nodes") != 200
            or work.get("selected_fixed_only_support_nodes") != 51):
        raise ValueError("all251/200/51 original positive-support census")
    return prepared


def write_clone(base, q_raw, projection_result, directory, work, budget):
    """A distinct B0 research family. The original R0 builder is never modified."""
    parent = dc.head(base)
    if parent.shape != (4, 49) or not np.isfinite(parent).all():
        raise ValueError("complete finite original head")
    if digest(words(parent[:3])) != "2388d8ebe9f44da07f7896efb7ba7bb75b8cfcf72222f2b0e856c02ff55ace5b":
        raise ValueError("same original Q147 anchor")
    if (len(q_raw) != 1176 or digest(q_raw) !=
            "f1150eae665868a885cd262678d5aebb98b27da4f92537ad4e512c41376572bc"):
        raise ValueError("one predeclared complete Q147 file")
    q = np.frombuffer(q_raw, dtype="<f8").reshape(3, 49)
    if not np.isfinite(q).all():
        raise ValueError("finite fixed represented Q")
    candidate = parent.copy()
    candidate[:3] = q
    advance(work, "preexisting_Q_words_copied", 147)
    anchor = [Fraction.from_float(float(x)) for x in parent[:3].flat]
    delta = [Fraction.from_float(float(x)) - a for x, a in zip(q.flat, anchor)]
    advance(work, "exact_saved_Q_difference_words", 147)
    b0 = sum(map(abs, anchor), Fraction(0)) / 2
    norm2 = sum((d * d for d in delta), Fraction(0))
    r0sq = sum((x * x for x in anchor), Fraction(0)) / 4
    if max(map(abs, delta)) > b0:
        raise ValueError("new research clone outside admitted B0 coordinate domain")
    if (projection_result["status"] != "COMPLETE"
            or not projection_result["component"]["accepted"]
            or projection_result["component"]["represented_Q_sha256"] != digest(q_raw)
            or projection_result["artifacts"]["REPRESENTED_Q.f64"] != pin(q_raw)):
        raise ValueError("complete original represented inner witness required")
    # Domain checks here bind actual copied Q. Saved-slack mathematics is not rerun.
    clone = json.loads(dc.canonical(base))
    clone["network"]["w2"] = candidate[:, :48].tolist()
    clone["network"]["b2"] = candidate[:, 48].tolist()
    advance(work, "full_research_checkpoint_writes_attempted")
    path = directory / "RESEARCH_B0_CANDIDATE.model.json.gz"
    model_pin = dc.save(path, clone)
    with path.open("rb") as stream:
        os.fsync(stream.fileno())
    restored = dc.read(path)
    actual = dc.head(restored)
    advance(work, "full_research_checkpoint_writes_completed")
    if (words(actual) != words(candidate) or words(actual[:3]) != q_raw
            or words(actual[3]) != words(parent[3])):
        raise ArithmeticError("whole saved head, Q147 or protected B49 words changed")
    protected = json.loads(dc.canonical(restored))
    protected["network"]["w2"] = base["network"]["w2"]
    protected["network"]["b2"] = base["network"]["b2"]
    if dc.canonical(protected) != dc.canonical(base):
        raise ArithmeticError("saved nonhead model fields changed")
    advance(work, "original_exact_R0_checks_attempted")
    original_gate = dc.exact_radius(parent, actual)
    advance(work, "original_exact_R0_checks_completed")
    if original_gate["within_shared_ball"] or norm2 <= r0sq:
        raise ArithmeticError("fixed witness original R0 failure identity changed")
    raw_pin = put(directory, "RESEARCH_B0_HEAD.f64", words(actual))
    seal = dict(schema="hepta-fixed48-B0-research-clone-v1",
        model={k: model_pin[k] for k in ("bytes", "sha256")}, head=raw_pin,
        Q147=pin(q_raw), B49_sha256=digest(words(parent[3])), protected_nonhead_equal=True,
        exact_delta_squared=exact.pair(norm2), B0=exact.pair(b0),
        maximum_exact_coordinate=exact.pair(max(map(abs, delta))),
        within_B0_coordinate=True, within_B0_L2=norm2 <= b0*b0,
        original_R0=original_gate, original_R0_builder_called=False,
        original_R0_gate_changed=False, production_adoption=False,
        actual_score_evaluation_started=False)
    save_json(directory, "CANDIDATE_SEAL.json", seal)
    budget()
    return actual, seal


def evaluate_worlds(candidate, worlds, directory, work, budget, stage):
    reports = []
    for world in worlds:
        budget()
        index, graph = world["index"], world["graph"]
        advance(work, "candidate_score_calls_attempted")
        scores, belief, logits = vg.strict_scores(candidate, world["H"])
        advance(work, "candidate_score_calls_completed")
        advance(work, "candidate_score_rows_completed", len(scores))
        actions = np.where(np.asarray(graph["masks"], dtype=bool), scores, -np.inf).argmax(1)
        advance(work, "candidate_argmax_arrays_derived")
        array_pin = save_arrays(directory, "CANDIDATE_" + str(index) + ".npz",
                                scores=scores, belief=belief, logits=logits,
                                actions=np.asarray(actions, dtype="i1"),
                                selected_target=np.asarray(world["desired"], dtype="i1"))
        advance(work, "candidate_raw_snapshots_saved")
        if words(scores[:, [0, 4, 5]]) != words(world["scores"][:, [0, 4, 5]]):
            raise ArithmeticError("fixed B actual terminal score words changed")
        matches = [int(actions[node]) == world["desired"][node] for node in world["support"]]
        advance(work, "selected_support_action_checks", len(matches))
        advance(work, "exact_policy_certificates_attempted")
        certificate = exact.certify(graph, world["desired"], actions.tolist())
        advance(work, "exact_policy_certificates_completed")
        advance(work, "independent_exact_policy_DPs_completed", 2)
        advance(work, "independent_exact_candidate_occupancy_completed")
        value_equal = rational_pair(certificate["old_initial_value"]) == rational_pair(certificate["new_initial_value"])
        report = dict(world_index=index, graph_pin=world["source_record"]["graph_pin"],
            raw_arrays=array_pin, selected_support_nodes=len(matches),
            selected_support_matches=all(matches),
            support_mismatch_nodes=[node for node, same in zip(world["support"], matches) if not same],
            fixed_terminal_words_equal=True, exact_initial_value_equals_selected_target=value_equal,
            selected_target_provenance="Authenticated original exact fixed-B reconstruction; not reoptimized here.",
            exact=certificate)
        save_json(directory, "ATTAINMENT_" + str(index) + ".json", report)
        reports.append(report)
        stage("CANDIDATE_WORLD_COMPLETE")
    if len(reports) != 32 or work.get("selected_support_action_checks") != 251:
        raise ValueError("complete32/251 candidate coverage")
    return dict(worlds=reports, all_selected_support_actions_realized=all(x["selected_support_matches"] for x in reports),
                all_exact_initial_values_equal_selected_target=all(x["exact_initial_value_equals_selected_target"] for x in reports))
