"""Load the root-bound byte chain without manufacturing execution authority."""
from pathlib import Path
from common import contract, load_plan, pin, read_json, require, verify_source
from materialize import H_request, validate_review

def load_bound(path, sha256):
    c = contract()
    root = Path(c["task_root"])
    expected = root/"execution_v1"/"EXECUTION_BINDING.json"
    require(Path(path) == expected and pin(expected)["sha256"] == sha256,
            "fixed execution binding")
    b = read_json(expected)
    seal = verify_source()
    require(b["schema"] == "hepta.r21.final64.finalwords_execution_binding.v2" and
            b["source_seal"] == seal and b["limits"] == c["limits"] and
            b["new_key"] == c["new_key"] and b["single_F_reader_upper_bound"] == 1 and
            b["automatic_retry"] is False, "binding source, budget or cardinality")
    require(pin(b["plan_path"],1<<20) == b["plan"], "bound plan bytes")
    p = load_plan(b["plan_path"])
    require(Path(p["python_entry"]).resolve() == Path(__import__("sys").executable).resolve(),
            "bound interpreter entry")
    require(pin(b["admission_path"]) == b["admission"] and
            pin(b["root_review_path"],1<<20) == b["root_review"], "root-reviewed bytes")
    ad = read_json(b["admission_path"])
    rv = read_json(b["root_review_path"],1<<20)
    validate_review(rv,ad,b["admission"],b["plan"],p,seal)
    require(b["old_gate_state"] == ad["old_gate_state"] and
            b["numeric_profile"] == ad["numeric_profile"] and
            b["upstream"] == ad["upstream"] and b["input_files"] == ad["input_files"] and
            b["selected_cpu_ids"] == p["selected_cpu_ids"], "admission fields")
    hpath = root/"execution_v1"/"H_REQUEST.json"
    request = H_request(p,"run_owner.py",["--binding",str(expected),"--binding-sha256",sha256])
    require(read_json(hpath) == request, "mechanical H request")
    go = read_json(root/"execution_v1"/"ROOT_GO_BINDING.json")
    require(go["status"] == "ROOT_REVIEW_BOUND_REQUEST_NOT_DISPATCHED_BY_MATERIALIZER" and
            go["binding"] == pin(expected) and go["request"] == pin(hpath) and
            go["source_seal"] == seal and go["root_review"] == b["root_review"],
            "mechanical request/root-review chain")
    return p,b,seal
