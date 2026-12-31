"""Prepare supervisor source by exact edits to the qualified V1 supervisor."""
import ast,difflib,hashlib
from pathlib import Path
P=Path("/tmp/a053-markov-box-qualification-v1")
V=Path("/workspace/scratch/a05362eb1284/markov_interval_review_v1/run_qualification_supervised_v1.py")
old=V.read_text()
assert hashlib.sha256(old.encode()).hexdigest()=="61b6af62df234fb6e595a1f2fdd2f195da2ccc6dab1edf79a4c389b3a92558f2"
new=old
replacements={
'run_qualification_supervised_v1.py':'run_box_qualification_supervised_v1.py',
'qualify_markov_interval_v1.py':'qualify_markov_box_v1.py',
'a053.markov-interval.':'a053.markov-box.',
'/tmp/a053-markov-interval-first-v1':'/tmp/a053-markov-box-first-v1',
'a053_markov_owned_v1':'a053_markov_box_owned_v1',
'WIDTH_BOUND_TABLE.json':'INITIAL_STATES.original.json'}
for a,b in replacements.items():
 assert a in new
 new=new.replace(a,b)
old_rows='''                need(len(lines) == 22062, "exact original row count")
                for line in lines:
                    row = json.loads(line)
                    need(type(row) is list and len(row) == 15, "row shape")
                    need(all(type(v) is int for v in row[:13]) and type(row[13]) is str
                         and type(row[14]) is int, "exact row types")
                    need(len(row[13]) == 48 and row[14] in (0, 1), "codec/bound shape")
'''
new_rows='''                need(len(lines) == plan["expected_counts"]["transitions"], "exact original row count")
                need(len(data) <= limits["transition_output_bytes"], "transition aggregate cap")
                truth_rows = 0
                expanded = read_bound(root / "EXPANDED_BOX_INPUTS_V1.jsonl",
                                      plan["inputs"]["EXPANDED_BOX_INPUTS_V1.jsonl"]["bytes"]).splitlines()
                need(len(expanded) == len(lines), "sealed expanded row count")
                for line, frozen_line in zip(lines, expanded):
                    need(len(line) + 1 <= 65536, "individual serialized row cap")
                    row, frozen = json.loads(line), json.loads(frozen_line)
                    need(type(row) is dict and set(row) == {
                        "track", "step", "cursor", "observation", "box", "bounds", "decision",
                        "choices", "codec_hex", "interval_reference", "truths",
                        "retained_MIQ1_projection_hex"}, "row shape")
                    need({k: row[k] for k in ("track", "step", "cursor", "observation", "box")}
                         == frozen, "row matches sealed input")
                    need(all(type(row[k]) is int for k in ("step", "cursor", "observation", "decision"))
                         and type(row["track"]) is str, "row scalar types")
                    need(type(row["box"]) is list and len(row["box"]) == 4
                         and all(type(v) is int for v in row["box"]), "box type")
                    need(type(row["bounds"]) is list and len(row["bounds"]) == 2
                         and all(type(v) is int for v in row["bounds"]), "endpoint type")
                    need(type(row["choices"]) is list and len(row["choices"]) == 2
                         and all(type(v) is int and v in (-1, 1) for v in row["choices"]), "choice type")
                    need(type(row["codec_hex"]) is str and len(row["codec_hex"]) == 64
                         and len(bytes.fromhex(row["codec_hex"])) == 32, "MIB1 raw shape")
                    need(type(row["truths"]) is list and 1 <= len(row["truths"]) <= 3,
                         "bounded true model record count")
                    truth_rows += len(row["truths"])
                need(truth_rows == plan["expected_counts"]["truth_posterior_checks"], "true model row count")
'''
assert new.count(old_rows)==1;new=new.replace(old_rows,new_rows)
old_counts='''        need(child_result["counts"]["transitions"] == 22062
             and child_result["counts"]["grid_transitions"] == 21420
             and child_result["counts"]["diagnostic_transitions"] == 642
             and child_result["counts"]["ratio_boundaries"] == 12
             and child_result["counts"]["expected_rejections"] == plan["expected_rejections"],
             "actual fixed counts")
'''
new_counts='''        need(child_result["counts"] == plan["expected_counts"], "actual fixed counts")
        need(child_result["V1_algorithm_calls"] == 0
             and child_result["parameter_coverage_calibrated"] is False
             and child_result["metrics"]["reference_max_integer_bits"] <= limits["reference_integer_bits"],
             "finite declared scope")
'''
assert new.count(old_counts)==1;new=new.replace(old_counts,new_counts)
old_hash='''             and child_result["controls_pin"] == original_outputs["child/CONTROLS.original.json"],
             "full original output hashes")
'''
new_hash='''             and child_result["controls_pin"] == original_outputs["child/CONTROLS.original.json"]
             and child_result["initial_states_pin"] == original_outputs["child/INITIAL_STATES.original.json"],
             "full original output hashes")
'''
assert new.count(old_hash)==1;new=new.replace(old_hash,new_hash)
ast.parse(new)
with (P/"run_box_qualification_supervised_v1.py").open("x")as f:f.write(new)
with (P/"SUPERVISOR_FROM_QUALIFIED_V1.diff").open("x")as f:f.write("".join(difflib.unified_diff(old.splitlines(keepends=True),new.splitlines(keepends=True),fromfile="qualified-V1-supervisor",tofile="box-V1-supervisor")))
print(len(new.encode()),hashlib.sha256(new.encode()).hexdigest())

