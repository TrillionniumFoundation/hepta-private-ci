import hashlib,json,subprocess
from pathlib import Path
from scripts.hepta_ci_scope import select
from scripts.hepta_ci_dependencies import module_source_inputs
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
base='33136ec68171a7a074135ac307884652deda8ee6'
paths=subprocess.check_output(['git','diff','--name-only',base,head,'--','codex-rs/hepta-infer-core','codex-rs/hepta-infer-worker-host'],text=True).splitlines()
tracked=set(subprocess.check_output(['git','ls-files','-z'],text=True).split('\0'))
pairs=[('codex-rs/hepta-infer-core/src/durable_control.rs','codex-rs/hepta-infer-core/src/native_candidate_completion.rs'),('codex-rs/hepta-infer-core/src/native_candidate_completion.rs','codex-rs/hepta-infer-core/src/native_candidate_completion_tests.rs'),('codex-rs/hepta-infer-worker-host/src/native_app_server.rs','codex-rs/hepta-infer-worker-host/src/native_generation.rs'),('codex-rs/hepta-infer-worker-host/src/native_generation.rs','codex-rs/hepta-infer-worker-host/src/native_generation_exact_candidate.rs'),('codex-rs/hepta-infer-worker-host/src/native_generation.rs','codex-rs/hepta-infer-worker-host/src/native_generation_profile.rs')]
rows=[]
for source,target in pairs:
    targets,opaque=module_source_inputs(source,Path(source).read_text(),tracked)
    assert target in targets,(source,target)
    rows.append({'source':source,'resolved_target':target,'conservative_opaque_flag':opaque})
identities={}
for path in ['AGENTS.md','.github/workflows/blocking-ci.yml','.github/workflows/hepta-architecture-convergence.yml','.github/workflows/hepta-contract-gate.yml','scripts/hepta_ci_scope.py','scripts/hepta_ci_dependencies.py','.github/scripts/verify_cargo_workspace_manifests.py','scripts/verify_hepta_callers.py','scripts/hepta-module-docs.py','scripts/hepta-docs.py','.github/scripts/test_hepta_blocking_ci_fanin.py','.github/scripts/hepta_blocking_ci_fanin.py']:
    payload=Path(path).read_bytes(); identities[path]={'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}
print(json.dumps({'source_sha':head,'scope_diff_base':base,'scope_limited_to_two_native_packages':True,'changed_paths_count':len(paths),'scope':select(paths),'module_source_edges':rows,'source_identities':identities},ensure_ascii=False,indent=2))
