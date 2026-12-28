"""Source-bound, one-step posthoc diagnostic for the exposed iid_45 failure."""
import argparse
import json
from pathlib import Path
import resource
import sys
import time
import traceback
from fractions import Fraction as F
from fit53_saved_importer import Reader, LAWS, import_law, decode_values, validate_forward, need, sha
from saved_policy_defect_decomposition import validate_graph, validate_saved, encoded
from one_step_attribution import decompose


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True)
    ap.add_argument("--protocol-sha256", required=True)
    args = ap.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(sha(raw) == args.protocol_sha256, "fixed one-step protocol")
    p = json.loads(raw)
    need(p["schema"] == "hepta.iid45.saved-one-step.v1", "protocol schema")
    for name, pin in p["source_pins"].items():
        raw = (Path(__file__).resolve().parent/name).read_bytes()
        need((len(raw), sha(raw)) == (pin["bytes"], pin["sha256"]), "source pin")
    out = Path(p["output_root"])
    out.mkdir(parents=True, exist_ok=False)
    start, cpu = time.perf_counter(), time.process_time()
    reader = None
    counts = dict(new_Actor=0, new_head_forward=0, new_policy_value_DP=0, new_optimizer=0,
                  new_solver=0, new_world_sampling=0, saved_argmax_checks=0,
                  saved_bellman_substitutions=0, new_one_step_action_backups=0, entropy=0)
    try:
        prior_raw = Path(p["prior_result"]).read_bytes()
        need(sha(prior_raw) == p["prior_result_sha256"], "completed first-divergence identity")
        prior = json.loads(prior_raw)["iid45"]
        need(prior["world"] == "iid_45" and prior["states"] == 206, "fixed diagnostic case")
        reader = Reader(p["input_root"], p["input_manifest"], p["input_manifest_sha256"])
        world = reader.obj("inputs/worlds/iid_45/WORLD.private.json.gz")
        n = len(world["states"])
        need(n == 206 and world["states"][23]["tick"] == 3, "fixed graph/state")
        values, policies = {}, {}
        for label, prefix in (("A3", "output/same_platform_directA3/replay/"),
                              ("BP4", "output/candidate_04/replay/")):
            policies[label] = validate_forward(world, reader.arrays(prefix+"iid_45.npz"))
            values[label] = decode_values(reader.obj(prefix+"iid_45.values.private.json.gz"), n)
            counts["saved_argmax_checks"] += n
        need(policies["A3"][23] == 1 and policies["BP4"][23] == 2, "fixed action difference")
        laws = {}
        for law in LAWS:
            previous = prior["laws"][law]
            frontier = previous["frontier"]
            need(len(frontier) == 1 and frontier[0]["state"] == 23
                 and frontier[0]["first_hit_mass"] == {"numerator": "1", "denominator": "1"},
                 "unit first-hit mass at the sole divergence frontier")
            graph, _ = import_law(world, law)
            validate_graph(graph)
            for label in ("A3", "BP4"):
                counts["saved_bellman_substitutions"] += validate_saved(graph, policies[label], values[label][law])
            row = decompose(graph, values["A3"][law], values["BP4"][law], 23, 1, 2)
            old_delta = F(int(previous["root_delta"]["numerator"]), int(previous["root_delta"]["denominator"]))
            need(row["continuation_value_delta"] == old_delta, "same observed root delta")
            row["original_BP4_root"] = values["BP4"][law][world["root"]]
            row["original_A3_root"] = values["A3"][law][world["root"]]
            row["BP4_root_if_only_state23_changes_to_WAIT"] = (row["original_BP4_root"]
                + row["right_policy_single_state_override_value_gain"])
            row["root_counterfactual_justification"] = "Finite DAG, one changed state, certified unit pre-intervention first-hit mass"
            laws[law] = row
            counts["new_one_step_action_backups"] += row["new_one_step_action_backups"]
        result = dict(status="COMPLETE_SAVED_ONE_STEP_COUNTERFACTUAL", world="iid_45", state=23,
                      tick=3, left_action=1, right_action=2, laws=laws,
                      scope="Exposed fixed-policy diagnostic; no model edit, selection or generalization test")
        code = 0
    except BaseException as exc:
        result = dict(status="FAILED_PRESERVED", error=repr(exc), traceback=traceback.format_exc())
        code = 1
    result.update(counts=counts, protocol_sha256=args.protocol_sha256,
                  wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu,
                  maxrss_linux_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    for name, data in (("RESULT.json", result), ("READ_LEDGER.json", {"files": [] if reader is None else reader.ledger})):
        raw = (json.dumps(encoded(data), sort_keys=True, indent=2)+"\n").encode()
        with (out/name).open("xb") as handle:
            handle.write(raw)
    print(json.dumps(dict(status=result["status"], counts=counts,
                         result_sha256=sha((out/"RESULT.json").read_bytes())), sort_keys=True), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
