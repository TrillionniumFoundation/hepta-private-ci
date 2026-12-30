"""Freeze source/test identities; no HIA compile, native call or model execution."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
spec = importlib.util.spec_from_file_location("price_qualification_plan",ROOT/"qualify.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
names = ["price_group_quality.hepta","generate_source.py","qualify.py","cases.py",
         "extract_known_fixture.py","KNOWN_PRICE_FIXTURE.json","PROTOCOL_ZH.md"]
compiler = Path("/workspace/scratch/131612d1dcfb/language")
compiler_pins = {
    "hepta/hia_agent_assembly.py":"2c7c2a62ec3a118f7118bc586adc6dd53ce38c9a51f7997548a0f887c9b6f2a7",
    "hepta/hia_program_native.py":"6af8724c9127b1357ec1d3906f5d5e0a732736fb8f5361b0237c82612dfc592c",
}
for name,expected in compiler_pins.items():
    if sha(compiler/name)!=expected:
        raise RuntimeError("existing compiler module differs")
linker = Path("/usr/bin/x86_64-linux-gnu-ld.bfd")
linker_sha = "d2766988b6a1b1d1518cdc09242e726d1f24e151e16410ada3092b11ffd9081b"
if sha(linker)!=linker_sha:
    raise RuntimeError("existing linker differs")
protocol = {
    "schema":"hepta.price-group-quality.frozen-protocol.v1",
    "status":"FROZEN_BEFORE_FIRST_HIA_COMPILE_AND_EXECUTION",
    "source_files_sha256":{name:sha(ROOT/name) for name in names},
    "freezer_sha256":sha(Path(__file__)),
    "case_commitments":module.case_commitments(),
    "compiler_root":str(compiler),
    "compiler_module_sha256":compiler_pins,
    "backend_implementation_sha256":"b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98",
    "linker_path":str(linker),"linker_sha256":linker_sha,
    "public_abi":module.ARITY,
    "row_tag_hex":"5257000000000000","row_payload_mask_hex":"00003fffffffffff",
    "group_tag_hex":"4752000000000000","group_payload_mask_hex":"0000000003ffffff",
    "invalid_state_hex":"ffffffffffffffff",
    "decision_status_mask":255,"accept_if_status_equals":1,"invalid_decision_word":2,
    "rows":[1,64],"contiguous_valid_classes":[2,16],"sparse_mask_supported":False,
    "limits":{"cpu_soft_seconds":60,"cpu_hard_seconds":70,"address_space_per_process_bytes":512<<20,
              "file_size_bytes":16<<20,"wall_alarm_seconds":180,"link_timeout_seconds":30,
              "CPU_affinity_count":1,"nice_increment":10,"native_ABI_call_ceiling":25000},
    "independent_machine_refinement_requested":False,
    "new_model_calls":0,"new_fitting_steps":0,"new_observations":0,
    "known_result_replay_not_blind_scientific_evaluation":True,
    "trusted_execution_receipt_and_model_binding":False,
    "MCP_integration_or_automatic_restore":False,
    "runtime_CI_commit_not_modified":"0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3",
    "native_qualification_attempts_before_this_freeze":0,
}
with (ROOT/"PROTOCOL.json").open("x") as stream:
    json.dump(protocol,stream,indent=2,sort_keys=True);stream.write("\n")
print(json.dumps({"protocol_sha256":sha(ROOT/"PROTOCOL.json"),
                  "source_sha256":protocol["source_files_sha256"]["price_group_quality.hepta"],
                  "driver_sha256":protocol["source_files_sha256"]["qualify.py"],
                  "fixture_sha256":protocol["source_files_sha256"]["KNOWN_PRICE_FIXTURE.json"],
                  "case_commitments":protocol["case_commitments"]},indent=2))
