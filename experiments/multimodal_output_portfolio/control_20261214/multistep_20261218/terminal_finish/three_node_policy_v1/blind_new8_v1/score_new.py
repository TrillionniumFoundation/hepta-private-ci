"""Phase B: score all fixed endpoints only after a separate root-published decision seal."""
import argparse
from decimal import Decimal, localcontext
import json
from pathlib import Path
import signal
import sys
import traceback

import numpy as np
import decision_audit
import decision_seal
import evaluate_new
from io_bound import Bundle, Checks, checked, inputs, module, protocol, sha, source_guard, stamp, write
import metric_audit
from observations import Observations


def execute(args):
    config = protocol(args.protocol,args.protocol_sha256)
    seal, sealed_result, records = decision_seal.open_seal(
        args.seal,args.seal_sha256,config,args.protocol_sha256,args.binding_sha256)
    binding, policy, head0, head1, encoder, generation = inputs(args.binding,args.binding_sha256,config)
    full_encoder = Bundle(binding["evaluation_encoder_root"],encoder.manifest_sha256,"encoder_evaluation")
    full_generation = Bundle(binding["evaluation_generation_root"],generation.manifest_sha256,"generation_evaluation")
    if (sealed_result["encoder_manifest_sha256"]!=encoder.manifest_sha256
            or sealed_result["generation_manifest_sha256"]!=generation.manifest_sha256):
        raise ValueError("Scoring collections differ from the sealed decision inputs")
    output = args.output.resolve()
    forbidden = (encoder.root,generation.root,full_encoder.root,full_generation.root,
                 Path(seal["decision_directory"]).resolve(),Path(binding["policy_path"]).resolve().parent)
    if any(output.is_relative_to(root) for root in forbidden):
        raise ValueError("Scoring must not alter any input, frozen policy or sealed decision")
    output.mkdir(parents=True,exist_ok=False)
    result = {"schema":"hepta.new8-policy-independent-score.v1","complete":False,"fatal":None,
              "started_utc":stamp(),"model_calls":0,"fit_calls":0,"online_owner_executed":False,
              "decision_artifact_commit":seal["decision_artifact_commit"],
              "decision_seal_sha256":args.seal_sha256,"policy_sha256":config["policy_sha256"],
              "coefficient_sha256":config["coefficient_sha256"],"quality_opened":False}
    write(output/"ATTEMPT.json",result)
    checks = Checks(output/"AUDIT_CASES.jsonl")
    def alarm(signum,frame):
        raise TimeoutError("Frozen scoring-phase wall budget exceeded")
    signal.signal(signal.SIGALRM,alarm)
    signal.alarm(60)
    try:
        observations = Observations(encoder,generation,config)
        oracle, metric, clock = (module(config,name) for name in ("direct_oracle","audit_metrics","policy_math"))
        if "torch" in sys.modules or "fit_heads" in sys.modules:
            raise ValueError("No model or fitting module belongs in the scorer")
        with localcontext() as context:
            context.prec = 70
            tolerance = Decimal(str(config["scalar_tolerance"]))
            audited = decision_audit.inspect(records,observations,policy,oracle,tolerance)
            write(output/"QUALITY_OPEN_EVENT.json",{"utc":stamp(),"decision_seal_sha256":args.seal_sha256,
                  "decision_artifact_commit":seal["decision_artifact_commit"],"all_decisions_already_sealed":144})
            result["quality_opened"] = True
            labels = full_encoder.json("EVALUATION_ONLY_COHORTS.json")
            if [{key:r[key] for key in observations.index[0]} for r in labels] != observations.index:
                raise ValueError("Evaluation labels must map the exact sealed opaque input identities")
            encoding = full_encoder.json("RESULT.json")
            produced = full_generation.json("RESULT.json")
            ledger = full_generation.json("EXECUTED_LEDGER.json")
            if (not encoding["complete"] or encoding["quality_computed"]
                    or encoding["entered_batches"]!={"clip":1,"encoder":1}
                    or encoding["completed_batches"]!=encoding["entered_batches"]):
                raise ValueError("Actual one-batch unscored encoder provenance is required")
            expected_work = {"entered_batch_nfe":624,"completed_batch_nfe":624,
                             "sample_nfe":4992,"decoder_linear_mac":342532030464}
            if (not produced["complete"] or produced["failures"] or produced["quality_computed"]
                    or produced["policy_fitted"] or produced["policy_executed"]
                    or produced["shared_owner_begin_commit_executed"]
                    or produced["counterfactual_unselected_work_refunded"]
                    or produced["actual_generation_work"]!=expected_work
                    or produced["policy_freeze_sha256"]!=config["policy_sha256"]
                    or ledger["completed_calls"]!=624 or len(ledger["image_flow"]["trace"])!=624):
                raise ValueError("All actual collection costs and unscored provenance must remain")
            quality,exact_quality,arrays,summaries = metric_audit.inspect(
                full_encoder,full_generation,[r["path_id"] for r in observations.index],metric,checks,tolerance)
            with (output/"METRICS.npz").open("xb") as stream:
                np.savez_compressed(stream,**arrays)
            write(output/"BATCH_METRICS.json",summaries)
            evaluation = evaluate_new.evaluate(records,labels,quality,exact_quality,audited,
                                               clock,oracle,checks,tolerance)
            write(output/"POLICY_EVALUATION.json",evaluation)
        decision_seal.unchanged(seal)
        checked(args.seal,args.seal_sha256)
        checked(args.binding,args.binding_sha256)
        checked(binding["policy_path"],config["policy_sha256"])
        source_guard(args.protocol.resolve().parent,config)
        reads = []
        for bundle in (encoder,generation,full_encoder,full_generation):
            for row in bundle.reads:
                checked(bundle.root/row["path"],row["sha256"])
            reads.extend(bundle.reads)
        write(output/"INPUT_READS.json",reads)
        checks.add("source_binding",True,source_unchanged=True,inputs_unchanged=True,
                   sealed_decisions_unchanged=True,policy_unchanged=True)
        if checks.counts != config["expected_audit_counts"]:
            raise AssertionError("The predeclared independent score counts differ")
        result.update(complete=not checks.failures,cohorts=12,endpoints=60,image_metric_pairs=480,
                      policy_cases=144,empirical_ce_cells=48,
                      actual_decoder_acquisition_batch_nfe=624,actual_decoder_acquisition_sample_nfe=4992,
                      selected_path_cost_is_counterfactual=True,acquisition_refund=False,
                      protocol_sha256=args.protocol_sha256,input_binding_sha256=args.binding_sha256,
                      stop_counts={str(k):sum(r["stop_node"]==k for r in records) for k in (0,1,7)},
                      near_ties=sum(row["near_ties"] for row in audited.values()),
                      scope="Fixed new-eight held-out stress group; no iid or adaptive online execution claim.")
    except BaseException:
        result["fatal"] = traceback.format_exc()
    finally:
        signal.alarm(0)
        checks.close()
        result.update(checks=checks.total,counts=checks.counts,failures=checks.failures,
                      completed_utc=stamp(),cases_sha256=sha(output/"AUDIT_CASES.jsonl"),
                      actual_file_reads=encoder.reads+generation.reads+full_encoder.reads+full_generation.reads)
        write(output/"SCORE_RESULT.json",result)
        files = {p.name:{"bytes":p.stat().st_size,"sha256":sha(p)}
                 for p in sorted(output.iterdir()) if p.is_file()}
        write(output/"artifact-manifest.json",files)
    print(json.dumps({"complete":result["complete"],"checks":checks.total,
                      "failures":len(checks.failures),"fatal":result["fatal"]}),flush=True)
    return 0 if result["complete"] else 4


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    for name in ("protocol","binding","seal","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    for name in ("protocol-sha256","binding-sha256","seal-sha256"):
        parser.add_argument("--"+name,required=True)
    raise SystemExit(execute(parser.parse_args()))
