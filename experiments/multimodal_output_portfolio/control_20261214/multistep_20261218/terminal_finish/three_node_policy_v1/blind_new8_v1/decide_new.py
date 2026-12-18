"""Phase A: seal all 144 label-blind policy decisions before any new-content scoring."""
import argparse
import json
import os
from pathlib import Path
import signal
import sys
import traceback

from io_bound import checked, inputs, protocol, sha, source_guard, stamp, write
from observations import Observations


def execute(args):
    output = args.output.resolve()
    initial_binding = json.loads(checked(args.binding,args.binding_sha256).read_text())
    protected = [Path(initial_binding[name]).resolve() for name in
                 ("encoder_root","generation_root","evaluation_encoder_root","evaluation_generation_root")]
    protected.append(Path(initial_binding["policy_path"]).resolve().parent)
    if any(output.is_relative_to(root) for root in protected):
        raise ValueError("A new output namespace outside all collected inputs is required")
    output.mkdir(parents=True, exist_ok=False)
    result = {"schema": "hepta.new8-policy-decision-phase.v1", "complete": False,
              "started_utc": stamp(), "fatal": None, "decisions": 0,
              "evaluation_files_opened": False, "quality_computed": False,
              "model_calls": 0, "fit_calls": 0, "online_owner_executed": False}
    write(output / "ATTEMPT.json", result)
    log, rows, encoder, generation = None, [], None, None
    def alarm(signum, frame):
        raise TimeoutError("Frozen decision-phase wall budget exceeded")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(30)
    try:
        config = protocol(args.protocol, args.protocol_sha256)
        binding, policy, head0, head1, encoder, generation = inputs(
            args.binding, args.binding_sha256, config)
        if any(output.is_relative_to(root) for root in
               (encoder.root, generation.root, Path(binding["policy_path"]).resolve().parent)):
            raise ValueError("Output may not modify collected inputs or the frozen policy")
        core = Path(config["dependencies"]["policy"]["path"]).parent
        replay_root = Path(config["dependencies"]["replay"]["path"]).parent
        sys.path.insert(0, str(core))
        sys.path.insert(0, str(replay_root))
        import replay
        for name in ("policy", "policy_math", "observables", "replay"):
            if Path(sys.modules[name].__file__).resolve() != Path(config["dependencies"][name]["path"]).resolve():
                raise ValueError("A policy dependency has an unexpected origin")
        if "torch" in sys.modules:
            raise ValueError("The replay may not load a neural framework")
        observations = Observations(encoder, generation, config)
        log = (output / "DECISIONS.jsonl").open("x")
        for entry in observations.index:
            identity = entry["path_id"]
            context, noise, _ = observations.cohort(identity)
            for budget in (2, 4, 16):
                for eta in (0.0, 0.125, 1.0, 2.0):
                    observed = []
                    def current(node):
                        observed.append(node)
                        return observations.state(identity, node)
                    record = replay.rollout(current, context, noise, budget, eta, head0, head1)
                    if observed != [r["node"] for r in record["decisions"]]:
                        raise AssertionError("Only actual visited nodes may enter policy evaluation")
                    row = {"path_id": identity, **record, "observation_nodes_read": observed}
                    rows.append(row)
                    log.write(json.dumps(row, allow_nan=False)+"\n")
                    log.flush()
                    os.fsync(log.fileno())
        if len(rows) != 144:
            raise AssertionError("All predeclared decisions are required")
        log.close()
        log = None
        write(output / "DECISIONS.json", rows)
        reads = encoder.reads + generation.reads
        if any("EVALUATION_" in row["path"] or "AUDIT_TRAJECTORIES" in row["path"] for row in reads):
            raise AssertionError("A forbidden pre-seal file was opened")
        write(output / "INPUT_READS.json", reads)
        for bundle in (encoder,generation):
            for item in bundle.reads:
                checked(bundle.root/item["path"],item["sha256"])
        checked(binding["policy_path"],config["policy_sha256"])
        source_guard(args.protocol.resolve().parent, config)
        result.update(complete=True, decisions=144, policy_sha256=config["policy_sha256"],
                      coefficient_sha256=config["coefficient_sha256"],
                      core_source_commit=config["core_source_commit"],
                      input_binding_sha256=args.binding_sha256, protocol_sha256=args.protocol_sha256,
                      encoder_manifest_sha256=encoder.manifest_sha256,
                      generation_manifest_sha256=generation.manifest_sha256,
                      decisions_sha256=sha(output/"DECISIONS.json"),
                      decisions_jsonl_sha256=sha(output/"DECISIONS.jsonl"),
                      input_reads_sha256=sha(output/"INPUT_READS.json"),
                      stop_counts={str(k):sum(r["stop_node"]==k for r in rows) for k in (0,1,7)},
                      next_step="Root publishes this complete decision artifact before authorizing scoring.")
    except BaseException:
        result["fatal"] = traceback.format_exc()
    finally:
        signal.alarm(0)
        if log is not None:
            log.close()
        result["completed_utc"] = stamp()
        result["partial_decisions"] = len(rows)
        if encoder is not None and generation is not None:
            result["actual_file_reads"] = encoder.reads + generation.reads
        write(output / "DECISION_RESULT.json", result)
    print(json.dumps({"complete":result["complete"],"decisions":len(rows),
                      "fatal":result["fatal"]}),flush=True)
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("protocol", "binding", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    for name in ("protocol-sha256", "binding-sha256"):
        parser.add_argument("--"+name, required=True)
    raise SystemExit(execute(parser.parse_args()))
