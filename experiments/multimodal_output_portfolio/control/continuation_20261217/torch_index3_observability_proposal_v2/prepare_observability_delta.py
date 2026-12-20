"""Exact textual observability proposal; no AST/import/compile/science run."""
from pathlib import Path
import difflib
import hashlib
import json

OUT = Path(__file__).resolve().parent
ORIGINAL = OUT.parent/'promise_child_reset_recovery_v1/original_torch_payloads/validate_index3.py'
OLD = ORIGINAL.read_bytes()
assert len(OLD) == 48773
assert hashlib.sha256(OLD).hexdigest() == '1654ff5427623f34ba57c5ae7fb328db41e27d0fa93cc97ceb254da8fd66d7de'

HELPER = '''def trace_stage(label):
    global TRACE_SEQUENCE, TRACE_BYTES
    sequence = TRACE_SEQUENCE + 1
    record = {"schema": "hepta.two-stage-index3.observability.v2",
              "sequence": sequence, "stage": label,
              "whole_wall_seconds": elapsed(), "process_cpu_seconds": time.process_time(),
              "checks": COUNTERS["checks"],
              "policy_entered": COUNTERS["policy_entered"],
              "policy_returned": COUNTERS["policy_returned"]}
    raw = b"HEPTA_STAGE " + canonical(record)
    if sequence > 32 or len(raw) > 1024 or TRACE_BYTES + len(raw) > 16384:
        raise Limited("bounded_stage_stdout")
    if os.write(1, raw) != len(raw):
        raise OSError("short_bounded_stage_stdout_write")
    TRACE_SEQUENCE = sequence
    TRACE_BYTES += len(raw)


'''
EDITS = []


def edit(name, before, after):
    EDITS.append({'name': name, 'before': before, 'after': after})


edit('two-observability-counters', 'SPEC = None\n',
     'SPEC = None\nTRACE_SEQUENCE = 0\nTRACE_BYTES = 0\n')
anchor = 'def physical(path):\n'
edit('bounded-stdout-only-helper', anchor, HELPER+anchor)
anchor = '    signal.signal(signal.SIGALRM,alarm); signal.alarm(85)\n'
edit('source-entry-after-original-alarm', anchor, anchor+'    trace_stage("SOURCE_ENTERED")\n')
anchor = '    RUNTIME = admit_runtime(SPEC["runtime_profile"])\n'
edit('runtime-admitted', anchor, anchor+'    trace_stage("RUNTIME_ADMITTED")\n')
anchor = '    problems = admit_catalog(members)\n'
edit('catalog-admitted', anchor, anchor+'    trace_stage("INPUTS_AND_CATALOG_ADMITTED")\n')
anchor = '    path = physical(sys.argv[4]); need(not path.exists(), "fresh_output_directory")\n'
edit('before-mkdir-after-fresh-need-return', anchor, anchor+'    trace_stage("BEFORE_OUTPUT_MKDIR")\n')
anchor = '    path.mkdir(mode=0o700); OUT=path\n'
edit('after-mkdir-and-OUT-assignment', anchor, anchor+'    trace_stage("AFTER_OUTPUT_MKDIR")\n')
anchor = '    budget()\n    import torch\n'
edit('import-return-brackets-after-original-budget', anchor,
     '    budget()\n    trace_stage("BEFORE_TORCH_IMPORT")\n    import torch\n'
     '    trace_stage("AFTER_TORCH_IMPORT")\n')
anchor = '    torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)\n'
edit('configured-runtime-before-fixed-modules', anchor,
     anchor+'    trace_stage("TORCH_CONFIGURED_BEFORE_FIXED_MODULES")\n')
anchor = '    A = load_module("adjoint",bodies["adjoint"],SPEC["inputs"]["adjoint"]["path"])\n'
edit('fixed-modules-loaded-before-runtime-snapshot', anchor,
     anchor+'    trace_stage("FIXED_MODULES_LOADED")\n')
anchor = '    model = M.from_checkpoint(checkpoint,parse(members["checkpoint.layout.json"]))\n'
edit('layout-parse-and-checkpoint-factory-brackets', anchor,
     '    trace_stage("BEFORE_CHECKPOINT_BUILD")\n'+anchor+'    trace_stage("AFTER_CHECKPOINT_BUILD")\n')
anchor = '    baseline_parameters = full_parameter_check(model,M,checkpoint,members["policy_original.f32le"])\n'
edit('checkpoint-verified-before-admission-save', anchor,
     anchor+'    trace_stage("CHECKPOINT_VERIFIED_BEFORE_ADMISSION_SAVE")\n')
anchor = '         "fine64_denominator":str(FINE_DENOMINATOR)})\n'
edit('admission-published', anchor, anchor+'    trace_stage("ADMISSION_SAVED")\n')
anchor = '    baseline = query_law(model,M,T,torch,problems,LABELS[0],reference=baseline_ref)\n'
edit('baseline-72-policy-query-brackets', anchor,
     '    trace_stage("BEFORE_BASELINE_POLICY_QUERIES")\n'+anchor+'    trace_stage("AFTER_BASELINE_POLICY_QUERIES")\n')
anchor = '    raw = candidate["raw"]\n    with torch.no_grad():\n'
edit('before-original-115-word-install', anchor,
     '    raw = candidate["raw"]\n    trace_stage("BEFORE_CANDIDATE_WORD_INSTALL")\n'
     '    with torch.no_grad():\n')
anchor = '    actual_candidate = query_law(model,M,T,torch,problems,LABELS[1],target=candidate)\n'
edit('candidate-72-policy-query-brackets-after-word-check', anchor,
     '    trace_stage("BEFORE_CANDIDATE_POLICY_QUERIES")\n'+anchor+'    trace_stage("AFTER_CANDIDATE_POLICY_QUERIES")\n')
anchor = '    assessments = []\n'
edit('before-original-six-law-assessments', anchor,
     '    trace_stage("BEFORE_QUALITY_NDU_ASSESSMENT")\n'+anchor)
anchor = '    baseline_assessments = {a["law_kind"]:a for a in assessments if a["label"] == LABELS[0]}\n'
edit('after-original-six-law-assessments', anchor,
     '    trace_stage("AFTER_QUALITY_NDU_ASSESSMENT")\n'+anchor)
anchor = '    input_after=reread_inputs()\n'
edit('before-final-original-reread-publication', anchor,
     '    trace_stage("BEFORE_FINAL_INPUT_REREAD_AND_PUBLICATION")\n'+anchor)
anchor = '    budget(publication=True); signal.alarm(0)\n'
edit('all-output-namespace-verified-before-original-final-budget', anchor,
     '    trace_stage("SEVEN_OUTPUTS_VERIFIED_BEFORE_FINAL_BUDGET")\n'+anchor)

text = OLD.decode('utf-8')
for row in EDITS:
    assert text.count(row['before']) == 1, row['name']
    after_lines = iter(row['after'].splitlines(keepends=True))
    assert all(any(candidate == line for candidate in after_lines)
               for line in row['before'].splitlines(keepends=True)), row['name']
    text = text.replace(row['before'], row['after'], 1)
new = text.encode('utf-8')
restored = text
for row in reversed(EDITS):
    assert restored.count(row['after']) == 1, row['name']
    restored = restored.replace(row['after'], row['before'], 1)
assert restored.encode('utf-8') == OLD
assert len(new) < 65536
labels = [line.split('trace_stage("',1)[1].split('"',1)[0]
          for line in text.splitlines() if line.startswith('    trace_stage("')]
assert len(labels) == len(set(labels)) and len(labels) <= 32


def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
            'git_blob':hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest()}


def save_json(name, value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


(OUT/'validate_index3.observability_v2.py').write_bytes(new)
diff = ''.join(difflib.unified_diff(OLD.decode().splitlines(keepends=True),
            text.splitlines(keepends=True), fromfile='original/validate_index3.py',
            tofile='proposal-v2/validate_index3.py'))
(OUT/'SOURCE.diff').write_text(diff)
save_json('EXACT_DELTA.json',{
    'schema':'hepta.index3-observability.exact-textual-proposal.v2',
    'original':identity(OLD),'proposed':identity(new),'patch':identity(diff.encode()),
    'edits':EDITS,'all_before_occurrences_exactly_one':True,
    'inverse_replacement_recovered_original_whole_bytes':True,
    'only_insertions_no_original_statement_removed_or_reordered':True,
    'scientific_need_counter_increments_added':0,'new_model_calls':0,
    'new_source_AST_compile_import_or_execution':False,
    'metadata_text_transform_only':True,'H_calls':0,'Git_ref_calls':0,
    'stage_labels_in_success_order':labels,
    'maximum_stage_calls_on_success':len(labels),
    'stage_records_bytes_cap':16384,'single_record_bytes_cap':1024,
    'original_scientific_and_carrier_output_caps_unchanged':True,
    'existing_source_64KiB_cap_respected':True,
    'logging_cost_counts_against_all_original_cpu_wall_limits':True})
save_json('VERSION_SCOPE.json',{
    'schema':'hepta.index3-observability.version-proposal.v2',
    'state':'SOURCE_DIFFERENCE_PROPOSED_NOT_DISPATCHABLE',
    'original_failure_preserved':True,'original_source':identity(OLD),
    'proposed_source':identity(new),'scientific_schema_and_artifact_formats_retained':True,
    'observability_schema':'hepta.two-stage-index3.observability.v2',
    'proposed_task_root':'/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v2',
    'proposed_unit':'hepta-two-stage-index3-torch-observable-v2.service',
    'proposed_science_key':'ndu-two-stage-index3-torch-observable-science-v2',
    'proposed_stage_key':'ndu-two-stage-index3-torch-observable-stage-v2',
    'source_only_proposal_no_H_request_prepared_or_issued':True,
    'future_run_requires_complete_frozen_new_stage_input_run_launcher_request_pins':True,
    'future_run_not_parallel_with_actual_T':True,
    'old_task_and_run_01_never_reused':True,
    'selected_index':3,'candidate_count':1,'policy_calls':144,
    'all_original_thresholds_resource_limits_menus_preserved':True})
print(json.dumps({'metadata_only':True,'original':identity(OLD),'proposed':identity(new),
    'diff':identity(diff.encode()),'insertion_groups':len(EDITS),'stage_count':len(labels)},sort_keys=True))
