"""Check focused nextest names and the exact one-failure control against a full Agentd pass."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

START = {
    "canonical_provider_without_runner_rejects_without_calling_provider",
    "canonical_runner_without_provider_rejects_before_runtime_owners",
    "complete_canonical_pair_reaches_the_next_existing_configuration_gate",
    "daemon_without_canonical_components_reaches_the_existing_configuration_gate",
    "independently_configured_policy_host_does_not_require_canonical_components",
}
MISSING = "committed_host_requires_selected_evaluator_despite_prebuilt_material"
ALTERNATE = "committed_host_uses_actual_alternate_despite_prebuilt_original"
HOST = {
    MISSING,ALTERNATE,
    "foreign_cell_cannot_prepare_a_local_run",
    "missing_owner_does_not_use_supplied_scores",
    "missing_selected_evaluator_does_not_use_a_prebuilt_evaluation",
    "supplied_policy_stays_on_the_original_run_start_path",
}
DURABLE = "canonical_runner_uses_the_durable_running_generation_and_fence"
FILES = ("config.rs","runtime.rs","intelligence_ingress.rs","intelligence_host_path_tests.rs",
         "intelligence_selected_evaluation_tests.rs","intelligence_startup_tests.rs")
SUITE = "codex-hepta-agentd"


def require(ok):
    if not ok:
        raise ValueError("inconsistent run record")


def extract(path,passed,failed,skipped):
    lines = path.read_text(encoding="utf-8").splitlines()
    summaries = [s.strip() for s in lines if s.strip().startswith("Summary [")]
    require(len(summaries)==1)
    report = f"{passed+failed} tests run: {passed} passed, "
    if failed:
        report += f"{failed} failed, "
    require(summaries[0].endswith(report+f"{skipped} skipped"))
    states = {}
    for row in lines:
        m = re.match(r"^\s*(PASS|FAIL)\s+\[.*?\]\s+\(\s*\d+/\d+\)\s+(\S+)\s+(\S+)\s*$",row)
        if not m:
            continue
        flag,suite,name = m.groups()
        require(suite==SUITE or suite.startswith(SUITE+"::"))
        case = suite+" "+name
        if case in states:
            require(flag=="FAIL"==states[case])
        states[case] = flag
    require(list(states.values()).count("PASS")==passed and list(states.values()).count("FAIL")==failed)
    return states


def run(src,control,focused,full):
    before = extract(control,6,1,406)
    after = extract(focused,41,0,372)
    all_cases = extract(full,401,0,12)
    starts = {SUITE+" config::intelligence_startup_tests::"+s for s in START}
    host = {SUITE+" intelligence_product::tests::host_path::"+s for s in HOST}
    host.add(SUITE+" intelligence_product::tests::"+DURABLE)
    require(set(before)==host and [k.rsplit("::",1)[1] for k,v in before.items() if v=="FAIL"]==[MISSING])
    require("unexpected Ready for AbsentEvaluation after 1 Cell commits" in control.read_text())
    require(starts|host<=set(after)<=set(all_cases))
    def identity(m):
        return sha256(("\n".join(sorted(m))+"\n").encode()).hexdigest()
    return dict(files={f:sha256((src/f).read_bytes()).hexdigest() for f in FILES},
                changed_from_ready_to_rejection=MISSING,alternate_binding=ALTERNATE,
                previous_commit_count=1,matched=sorted(starts|host),
                tests=[dict(total=len(m),passed=list(m.values()).count("PASS"),skipped=s,names=identity(m))
                       for m,s in zip([before,after,all_cases],[406,372,12],strict=True)])


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
