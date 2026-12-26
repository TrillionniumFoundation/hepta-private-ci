"""Verify the publication and scope of the 23rd main update without importing peer code."""
import ast
import json
from pathlib import Path
import subprocess
import sys

from .milestone22 import HEAD as PREV,ROOT,pin,need

HEAD = "36b599a28267b8eb28e9e2cd496474c9be3b307f"
NAME = "MILESTONE_23_PUBLICATION.json"
WIRE = "e6_selected_actor_distribution/"
ACTOR = "e6_full_actor_bias_equivalence_v1/"
OWNED = "native_bias3_owned_roundtrip/"


def material(root):
    def git(*args):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(root),*args])
    need(git("cat-file","commit",HEAD).splitlines()[1]==b"parent "+PREV.encode())
    rows = git("diff-tree","-r","--no-renames",PREV,HEAD).decode().splitlines()
    files = {}
    for row in rows:
        _,_,_,oid,mode,path = row.split()
        need(mode in ("A","M") and path.startswith(ROOT))
        files[path[len(ROOT):]] = oid
    manifest = json.loads(git("cat-file","blob",files.pop(NAME)))
    need(len(files)==len(manifest["files"])==66)
    need(set(files)=={r["path"] for r in manifest["files"]})
    need(not manifest["checkpoint_or_individual_TRAIN_inputs_included"])
    need(not manifest["new_scientific_execution_during_publication"])
    content = {}
    source = 0
    for row in manifest["files"]:
        k = row["path"]
        need(files[k]==row["git_blob"])
        raw = git("cat-file","blob",files[k])
        need(pin(raw)==dict(bytes=row["bytes"],sha256=row["sha256"]))
        content[k] = raw
        if k.endswith(".py"):
            need(pin(raw)==row["original"])
            ast.parse(raw.decode("utf8"),filename=k)
            source += 1
    need(source==manifest["python_AST_files"])
    return content


def review(files):
    def load(k):
        return json.loads(files[k])
    actor = load(ACTOR+"PUBLIC_RESULT.json")
    fixture = actor["tiny"]
    expectation = load(ACTOR+"TINY_EXPECTED.json")
    computed = dict(fixture["counts"],**fixture["reference_counts"],methods=fixture["methods"],
                    full_Actor_calls=fixture["actual_Actor_calls"],NumPy_imports=fixture["NumPy_imports"],
                    TRAIN_or_TEST_payload_reads=fixture["actual_TRAIN_or_TEST_payload_reads"])
    need(computed==expectation and not fixture["errors"] and not fixture["failures"])
    need(fixture["source_after_equal"] and fixture["source_after_count"]==fixture["source_before_count"])
    need(computed["returns"]+computed["expected_refusals"]==computed["top_level_attempts"])
    need(not any(fixture[k] for k in ("actual_Actor_calls","actual_TRAIN_or_TEST_payload_reads",
                                      "HIA_native_calls","Core_calls","NumPy_imports")))
    need(not actor["checkpoint_writes"] and not actor["model_adoption_authorized"])
    request = load(WIRE+"TINY_REQUEST.json")
    for p,record in dict(request["sources"],**{"QUALIFY_WIRE.py":request["entry"]}).items():
        need(pin(files[WIRE+p])==record)
    w = load(WIRE+"PUBLIC_RESULT.json")
    need(w["returns"]+w["expected_refusals"]==w["top_level_calls"])
    need(w["labels_are_not_sampled_worlds"] and w["passed_fixed_hand_suite"] and w["source_after_equal"])
    need(not any(w[x] for x in ("actual_Actor_calls","actual_root_forward_calls","new_TEST_queries",
                                 "actual_worlds_read","actual_distribution_executed","fresh_quality_evaluated")))
    o = load(OWNED+"PUBLIC_RESULT.json")
    need(not any(o[x] for x in ("actual_candidate_inputs_bound","actual_owned_invocations",
                                 "new_model_calls","checkpoint_writes","adoption_authorized")))
    return dict(head=HEAD,previous=PREV,entries=len(files),bytes=sum(map(len,files.values())),
                python=sum(x.endswith(".py") for x in files),actor=computed,
                event_inputs={k:w[k] for k in ("top_level_calls","returns","expected_refusals",
                              "synthetic_world_labels_per_return","actual_root_forward_calls")},
                owned=o["actual_owned_invocations"],recomputed_quality=False,
                parser_sources=request["sources"])


if __name__=="__main__":
    print(json.dumps(review(material(Path(sys.argv[1]))),indent=2,sort_keys=True))
