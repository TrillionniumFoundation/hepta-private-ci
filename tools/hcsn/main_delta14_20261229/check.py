"""Verify public CI receipts, arrays and long-lag probes without executing any archive content."""
from pathlib import Path
import hashlib,json,sys,zipfile
from ..main_delta11_20261229.check import check,blob
from ..main_delta13_20261229.check import read,identity,HEAD as BASE,reconcile

HERE=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta14_20261229"
PRE=HERE.with_name("hcsn_main_delta13_20261229")
HEAD="c2ac0ba882a14cf3fff6d838cba6daa81ebee54b"


def run(tree):
    q=read(HERE/"SOURCES.json")
    check(q["commit"]==HEAD and q["base"]==BASE and len(set(q["commits"]))==8 and q["commits"][-1]==HEAD,"revision")
    check(len(q["changes"])==len({v["filename"] for v in q["changes"]})==32,"inventory")
    n=sum(len(blob(tree,t["filename"],t["sha"])) for t in q["changes"])
    folder=tree/"research/hcsn_rollover_theta_20261229/ci_qualification"
    rec=read(folder/"SUCCESS_CI_20261229.json")
    jobs={v["run_id"]:v for v in read(HERE/"ACTIONS.json")["jobs"]}
    check(len(jobs)==len(rec["runs"])==3,"jobs")
    for v in rec["runs"]:
        r=v["run"]
        j=jobs[r["id"]]
        check(j["status"]=="completed" and j["name"]=="cpu" and j["conclusion"]==r["conclusion"]=="success","CI")
    meta=rec["downloaded_artifact"]
    archive=folder/"success_run_52483398639.zip"
    check(meta["run_id"]==52483398639 and meta["bytes"]==archive.stat().st_size and identity(archive)==meta["sha256"],"archive")
    with zipfile.ZipFile(archive) as z:
        check(len(z.namelist())==len(set(z.namelist()))==17 and z.testzip() is None,"entries")
        summary=json.loads(z.read("SUMMARY.json"))
        check(summary["github_sha"]=="707912548aa705b49e1f7451bd194346991e4b6e" and summary["all_sections_passed"],"source")
        check(summary["source_sha256"]==read(PRE/"CPU_a.json")["manifest"],"18 shared source hashes")
        x=json.loads(z.read("analytic_target.json"))
        check(summary["sections"]["analytic_target"]["result"]==x,"nested verification")
        final=reconcile([x],["GitHub Actions CPU"])["runs"][0]
        check(final["f64"]==read(PRE/"VERIFIED.json")["compared"]["runs"][0]["f64"],"saved positive row F64")
        check(final["q42_equal_to_lock"],"integer edit")
    base=tree/"research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/results"
    memory=read(base/"MEMORY_AGGREGATE.json")
    check(memory["execution_passed"] and memory["same_seed_window_stream_across_profiles"],"memory")
    result=[]
    for row in memory["runs"]:
        name=row["profile"]+"_mean_2931"
        config=base/(name+"_config.json")
        probe=read(base/(name+"_probe")/"MEMORY_PROBE.json")
        t=row["training"]
        check(row["execution_passed"] and row["seed"]==2931 and row["independent_probe_exit_code"]==0,"arm")
        check(probe==row["probe"] and probe["config_file_sha256"]==identity(config)==row["config_file_sha256"],"config")
        check(probe["checkpoint_sha256"]==t["checkpoint_sha256"] and probe["configuration_bound_reload"],"weight identity reference")
        check(t["test"]["target_bytes"]==23638 and t["test"]["state_reset"]=="each nonoverlapping chunk","protocol")
        tail,=[v for v in probe["lags"] if v["lag_tokens"]==256]
        result.append(dict(profile=row["profile"],parameters=t["parameters"],selected_step=t["selected_step"],
                           nll=t["test"]["nll_nats_per_byte"],gradient_l2_squared=tail["prefix_embedding_gradient_squared_l2"],
                           logit_linf=tail["logit_difference_linf"],state_linf=tail["state_difference_linf_by_layer"]))
    check(len(result)==3,"coverage")
    return dict(head=HEAD,delta_bytes=n,verified_paths=32,successful_jobs=sorted(jobs),bytes_verified=meta["bytes"],
                arrays=final,matching_sources=18,upstream_memory=result,training_repeated=False,private_weights_accessed=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2))
