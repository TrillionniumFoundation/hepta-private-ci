"""Build a bounded source index for the recorded 3ffe tree. No host or model use."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

BASE = '3ffe1e370c2759322f6598b1221e11e7521f4c8e'
FILES = {
    'hepta-infer-worker-host/src/native_turn_capture.rs': [[1,88],[175,279]],
    'hepta-infer-worker-host/src/native_app_server.rs': [[204,245],[590,697],[1072,1108]],
    'hepta-infer-worker-host/src/native_run_control.rs': [[159,187]],
    'hepta-infer-worker-host/src/native_app_server_tests.rs': [[532,616]],
    'hepta-agentd/src/native_terminal_capture_protocol.rs': [[42,79],[121,157]],
    'hepta-infer-core/src/native_capture_journal.rs': [[27,69]],
    'core/src/session/turn.rs': [[1679,1684],[2925,2955]],
    'core/src/tools/router.rs': [[41,71],[103,115],[149,200]],
    'core/src/tools/parallel.rs': [[119,192]],
    'core/src/tools/lifecycle.rs': [[414,451],[484,521]],
    'core/src/model_provider_policy/binding.rs': [[40,115],[228,258]],
    'core/src/model_provider_policy/response_terminal.rs': [[24,57],[80,94]],
    'core/src/client.rs': [[1585,1600],[2116,2126],[2746,2751],[2940,2950],[3161,3210]],
    'core/src/stream_events_utils.rs': [[289,327]],
    'codex-api/src/encoded_body_observer.rs': [[1,26]],
    'codex-api/src/endpoint/responses.rs': [[111,148]],
    'ext/extension-api/src/contributors/model_provider_policy.rs': [[84,133]],
    'ext/extension-api/src/contributors/tool_policy.rs': [[47,86]],
    'ext/hepta-governance/src/admission.rs': [[14,72]],
    'ext/hepta-governance/src/authorization.rs': [[14,84]],
    'ext/hepta-governance/src/binding.rs': [[29,90]],
    'ext/hepta-governance/src/install.rs': [[155,198]],
    'ext/hepta-governance/src/terminal_observation.rs': [[1,108],[114,223]],
    'hepta-contracts/src/receipt.rs': [[49,73],[116,178]],
    'hepta-agentd/src/intuition_policy.rs': [[686,768]],
    'hepta-agentd/src/intelligence_evaluation.rs': [[23,55],[95,145]],
    'hepta-learning-ledger/src/production.rs': [[74,93]],
    'hepta-learning-ledger/src/ledger.rs': [[369,384],[468,482]],
    'hepta-control-plane/src/planner.rs': [[920,933]],
    'hepta-memory/src/memory_admission.rs': [[26,52]],
}
SEARCH = ['with_observation_owner(', 'install_with_terminal_observations_v1',
          'set_encoded_request_body_observer(', 'EncodedRequestBodyObserver',
          'ToolDispatchAttemptId::new()', 'model_visible_specs()']


def git(*args):
    return subprocess.check_output(['git', *args])


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    rows = []
    for short, spans in FILES.items():
        path = 'codex-rs/' + short
        raw = git('show', BASE + ':' + path)
        lines = raw.splitlines(keepends=True)
        checked=[]
        for first,last in spans:
            assert 1 <= first <= last <= len(lines), (short,first,last,len(lines))
            checked.append({'first':first,'last':last,'sha256':sha(b''.join(lines[first-1:last]))})
        rows.append({'path':path,'bytes':len(raw),'lines':len(lines),'sha256':sha(raw),'spans':checked})
    search=[]
    for pattern in SEARCH:
        hits = git('grep', '-n','-F','-e',pattern,BASE,'--','codex-rs/**/*.rs').decode().splitlines()
        search.append({'pattern':pattern,'occurrences':len(hits),
                       'locations':[hit.removeprefix(BASE+':').split(':',2)[:2] for hit in hits]})
    return {'schema':'hepta.proposal-source-audit.v1','base':BASE,
            'tree':git('rev-parse',BASE+'^{tree}').decode().strip(),'files':rows,
            'search':'git grep -n -F -e PATTERN BASE -- codex-rs/**/*.rs',
            'search_results':search,'model_calls':0,'tool_effects_replayed':0,'captured_user_records':0}


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Assertions must be enabled')
    print(json.dumps(build(),indent=2,ensure_ascii=False))
