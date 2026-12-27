"""Build a separate T supervisor from the retained qualified supervisor text."""
from pathlib import Path
import difflib
ROOT=Path('/workspace/scratch/29c21622cfa1/ndu_text_block_owner_v2_runner')
PRIOR=Path('/workspace/scratch/29c21622cfa1/ndu_missing_text_hard_head_profile_v2/execution')
old=(PRIOR/'execute_missing_text.py').read_text()
new=old.replace('from mth_success import validate','from tb2_success import validate')
start=new.index('def publication(');stop=new.index('\n\ndef main():',start)
new=new[:start]+'''def publication(raw,args,protocol):
    p=json.loads(raw)
    required=("source_full_readback_passed","original_owner_success_verified",
        "original_encoder_success_verified","cohort_exposure_and_exclusion_verified",
        "all_public_input_words_staged_verified","target_preparation_io_disclosed",
        "environment_discovery_verified","native_binary_previous_success_verified",
        "strict_actual_hard_acceptance_independent")
    keys={"schema","commit","tree","source_manifest_sha256","executor_manifest_sha256",
        "authorize_once","cohort_binding_sha256","environment_discovery_sha256",
        "new_compile_runs","automatic_retry","automatic_adoption",*required}
    if type(p) is not dict or set(p)!=keys:raise ValueError("Exact new scientific publication schema")
    _hex(p["tree"],40)
    if (p["schema"]!="ndu.text-block.publication.v2" or p["commit"]!=args.published_commit
        or p["source_manifest_sha256"]!=args.source_manifest or p["executor_manifest_sha256"]!=args.executor_manifest
        or p["authorize_once"]!="first_t_block_q1" or p["cohort_binding_sha256"]!=args.cohort_binding_sha256
        or p["environment_discovery_sha256"]!=protocol["environment_discovery_sha256"]
        or any(p[n] is not True for n in required) or p["new_compile_runs"]!=0
        or p["automatic_retry"] is not False or p["automatic_adoption"] is not False):
        raise ValueError("Root-reviewed once-only T source, cohort and scientific authority")
    return p
'''+new[stop:]
replacements={
'("source","executor","output","publication")':'("source","executor","output","publication","cohort-binding")',
'"published-commit","publication-sha256"':'"published-commit","publication-sha256","cohort-binding-sha256"',
'(source,executor,out,args.publication)':'(source,executor,out,args.publication,args.cohort_binding)',
'root/"first_hard_text_q1"':'root/"first_t_block_q1"',
'or args.publication!=root/"ROOT_ACTUAL_PUBLICATION.json"':'or args.publication!=root/"ROOT_ACTUAL_PUBLICATION.json"\n                or args.cohort_binding!=root/"ROOT_COHORT_INPUT_BINDING.json"',
'(args.executor_manifest,64),(args.publication_sha256,64)':'(args.executor_manifest,64),(args.publication_sha256,64),(args.cohort_binding_sha256,64)',
'"ndu.missing-text.protocol.v1"':'"ndu.text-block.protocol.v2"',
'"ndu.missing-text.execution.v1"':'"ndu.text-block.execution.v2"',
'"runner/run_missing_text.py"':'"runner/run_text_block.py"',
'''hard=read(source/"bindings/HARD_REFERENCE_BINDING.json",65536)
        if identity(hard)["sha256"]!=protocol["hard_reference_binding_sha256"]:
            raise ValueError("Complete fixed original hard-generation/audit input")''':'''cohort=read(args.cohort_binding,65536)
        if identity(cohort)["sha256"]!=args.cohort_binding_sha256:
            raise ValueError("Complete root-staged input and private-target commitment binding")
        write(out/"COHORT_BINDING.original.json",cohort)
        cohort_value=json.loads(cohort)
        if cohort_value.get("source_manifest_sha256")!=args.source_manifest:
            raise ValueError("Actual cohort binding belongs to this complete new source")
        prep=cohort_value["operator_preparation"]; prep_pin=prep["record"]
        prep_raw=read(Path(prep_pin["path"]),2<<20,{k:prep_pin[k] for k in ("bytes","sha256")})
        write(out/"OPERATOR_PREPARATION.original.json",prep_raw)
        # Cross-host copying reads targets outside this experiment's scientific
        # gate. The actual operator ledger is retained, never labelled zero.
        if (prep["scope"]!="outside_scientific_target_gate" or prep["target_values_used_for_selection"] is not False
            or type(prep["target_payload_reads"]) is not int or prep["target_payload_reads"]<8
            or type(prep["target_descriptor_reads"]) is not int or prep["target_descriptor_reads"]<2):
            raise ValueError("Explicit and separate original-target staging I/O")''',
'"Fixed3GiB reserve; no automatic retry"':'"Fixed4GiB reserve; no automatic retry"',
'''"--native-binding",str(out/"NATIVE_BINDING.json"),"--native-binding-sha256",native_pin["sha256"]]''':'''"--native-binding",str(out/"NATIVE_BINDING.json"),"--native-binding-sha256",native_pin["sha256"],
            "--cohort-binding",str(out/"COHORT_BINDING.original.json"),"--cohort-binding-sha256",args.cohort_binding_sha256]''',
'''validate(out/"science",sf,args.source_manifest,args.executor_manifest,args.published_commit,protocol)''':'''validate(out/"science",sf,args.source_manifest,args.executor_manifest,args.published_commit,protocol,args.cohort_binding_sha256)''',
'preserve(out,out.with_name(out.name+".original.zip"),1536<<20)':'preserve(out,out.with_name(out.name+".original.zip"),2048<<20)',
}
for a,b in replacements.items():
    if a not in new:raise ValueError('Expected original fragment absent: '+a)
    new=new.replace(a,b)
for dest,text in ((ROOT/'execution/execute_text_block.py',new),
    (ROOT/'INHERITED_OUTER.patch',''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
      fromfile='qualified_missing_text_v2/execute_missing_text.py',tofile='T_v2/execute_text_block.py')))):
    with dest.open('x',encoding='utf-8') as f:f.write(text)
raw=(ROOT/'source/vendor/actor72_io.py').read_bytes()
with (ROOT/'execution/actor72_io.py').open('xb') as f:f.write(raw)
print('Wrote independent supervisor source and exact delta; no imports/science')
