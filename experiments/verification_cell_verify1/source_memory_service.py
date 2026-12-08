"""Cold-restored ordinary memory policies with complete research artifacts.

The original count learner and calibration remain frozen. Every forecast runs
the restored memory. Public requests never contain hidden tests or outcomes.
Domain diagnostics do not confer native qualification or effect permission.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time

from .model_protocol import canonical, digest, file_sha


SCHEMA = "hepta.source-memory-policy-response.recovery-v2"


def _write(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(canonical(value) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    return file_sha(path)


class _RecordedMemory:
    def __init__(self, service, mode, directory):
        self.service, self.memory, self.directory = service, service.memories[mode], directory
        self.mode, self.counts = mode, self.memory.counts

    def forecast(self, public):
        service = self.service
        serial = service.attempted + 1
        prefix = self.directory / f"EVAL-{serial:04d}"
        context = dict(mode=self.mode, public_sha256=digest(public), ordinal=serial,
                       policy_artifact_sha256=service.artifact_shas[self.mode],
                       domain_sidecar_sha256=service.domain_shas[self.mode])
        _write(str(prefix) + "-ATTEMPT.json", context)
        service.attempted += 1
        began, cpu = time.perf_counter_ns(), time.process_time_ns()
        record = dict(context, status="FAILED")
        try:
            result = self.memory.forecast(public)
            service.returned += 1
            record.update(status="RETURNED", forecast=result)
            return result
        except BaseException as error:
            record["error"] = dict(type=type(error).__name__, message=str(error))
            raise
        finally:
            record.update(wall_ns=time.perf_counter_ns()-began, cpu_ns=time.process_time_ns()-cpu)
            service.evaluations.append(record)
            _write(str(prefix) + "-RESULT.json", record)


class SourceMemoryPolicyService:
    def __init__(self, checkpoint, checkpoint_sha, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=False)
        self.artifact_shas, self.domain_shas, self.seen = {}, {}, set()
        self.attempted = self.returned = 0
        self.evaluations = []
        began, cpu = time.perf_counter_ns(), time.process_time_ns()
        self.phase = "restore_intent"
        _write(self.directory/"RESTORE_ATTEMPT.json", dict(
            checkpoint_sha256=checkpoint_sha, pid=os.getpid(), started_unix_ns=time.time_ns()))
        try:
            self._restore(checkpoint, checkpoint_sha, began, cpu)
        except BaseException as error:
            failure = dict(schema=SCHEMA, status="RESTORE_FAILED", phase=self.phase,
                error=dict(type=type(error).__name__, message=str(error)),
                partial_artifact_sha256=self.artifact_shas, partial_domain_sha256=self.domain_shas,
                wall_ns=time.perf_counter_ns()-began, cpu_ns=time.process_time_ns()-cpu,
                actual_model_forwards=0, actual_program_executions=0, actual_new_training=0,
                native_qualification=False, effect_authority=False, adoption_status="NO_ADOPTION")
            try:
                _write(self.directory/"RESTORE_FAILED.json", failure)
            except BaseException as terminal_error:
                error.add_note("Terminal restore receipt failed; host must retain original process "
                               f"failure and attempt: {type(terminal_error).__name__}")
            raise

    def _restore(self, checkpoint, checkpoint_sha, began, cpu):
        self.phase = "runtime_and_source"
        from . import source_memory_service_artifact as artifacts
        from .source_memory_cold import load_checkpoint
        from .source_key_memory import REPRESENTATIONS
        self.helpers, self.modes = artifacts, REPRESENTATIONS
        self.runtime = artifacts.runtime_identity()
        self.sources = artifacts.source_manifest()
        self.source_sha, self.runtime_sha = digest(self.sources), digest(self.runtime)
        self.phase = "complete_checkpoint_restore"
        self.saved, self.memories = load_checkpoint(checkpoint, checkpoint_sha)
        self.calibration_sha = digest(self.saved["calibration"])
        self.state_shas = {mode: digest(self.memories[mode].snapshot()) for mode in self.modes}
        self.descriptions = {}
        self.phase = "complete_policy_artifacts"
        for mode in self.modes:
            snapshot = self.memories[mode].snapshot()
            description = artifacts.describe_estimator(mode=mode, checkpoint_sha256=checkpoint_sha,
                saved=self.saved, memory_snapshot=snapshot, sources=self.sources, runtime=self.runtime)
            self.descriptions[mode] = description
            self.domain_shas[mode] = _write(self.directory/f"DOMAIN-{mode}.json", description)
            artifact = dict(schema="hepta.source-memory-policy-artifact.recovery-v2",
                kind="Policy", learning_provenance="DatasetDerived", representation=mode,
                backend="ordinary_public_source_count_memory", complete_checkpoint_sha256=checkpoint_sha,
                memory=snapshot, calibration=self.saved["calibration"],
                train_dataset_sha256=self.saved["original_training_sha256"],
                calibration_dataset_sha256=self.saved["calibration"]["data_sha256"],
                parent_checkpoint_sha256=self.saved["parent_checkpoint_sha256"],
                parent_protocol_sha256=self.saved["parent_protocol_sha256"],
                source_sha256=self.sources, runtime=self.runtime,
                risk_estimator_sha256=description["descriptor_sha256"],
                domain_sidecar_sha256=self.domain_shas[mode],
                domain_assessment=description["assessment"],
                retained_original_training_programs=len(self.memories[mode].records),
                neural_encoder_identity=None, native_qualification=False,
                qualified_risk=None, effect_authority=False, adoption_status="NO_ADOPTION")
            self.artifact_shas[mode] = _write(self.directory/f"POLICY-{mode}.json", artifact)
        (self.directory/"requests").mkdir()
        self.phase = "plan"
        self.plan = dict(schema="hepta.source-memory-service-plan.recovery-v2",
            pid=os.getpid(), checkpoint_sha256=checkpoint_sha, source_sha256=self.sources,
            runtime=self.runtime, artifact_sha256=self.artifact_shas,
            domain_sidecar_sha256=self.domain_shas, parameter_state_sha256=self.state_shas,
            mode_order=list(self.modes), maximum_requests=64,
            restore_cost=dict(wall_ns=time.perf_counter_ns()-began,
                              cpu_ns=time.process_time_ns()-cpu,
                              timing_boundary="before_PLAN_serialization_and_write"),
            actual_model_forwards=0, actual_program_executions=0, actual_new_training=0,
            score_semantics="old development calibration diagnostic; original input domains unbound",
            native_qualification=False, effect_authority=False, adoption_status="NO_ADOPTION")
        self.plan_sha = _write(self.directory/"PLAN.json", self.plan)
        self.phase = "restored"

    def _check_frozen(self):
        if (self.helpers.source_manifest() != self.sources
                or self.helpers.runtime_identity() != self.runtime
                or digest(self.saved["calibration"]) != self.calibration_sha
                or any(digest(self.memories[m].snapshot()) != self.state_shas[m] for m in self.modes)):
            raise ValueError("frozen source, runtime, calibration or restored memory changed")

    def predict(self, request):
        from .software_memory_policy import select
        from .software_service import validate_request
        request = validate_request(request)
        identity = request["request_id"]
        if identity in self.seen or len(self.seen) >= 64:
            raise ValueError("request already attempted or service request limit exhausted")
        self.seen.add(identity)
        folder = self.directory/"requests"/f"{len(self.seen):04d}"
        folder.mkdir()
        request_file_sha = _write(folder/"REQUEST.json", request)
        _write(folder/"ATTEMPT.json", dict(request_sha256=digest(request),
            request_file_sha256=request_file_sha, plan_sha256=self.plan_sha,
            domain_sidecar_sha256=self.domain_shas))
        began, cpu = time.perf_counter_ns(), time.process_time_ns()
        before_attempt, before_returned = self.attempted, self.returned
        partial, predictions, error = {}, {}, None
        pair = [dict(task_id=digest(item["view"]), public=item["view"]) for item in request["candidates"]]
        try:
            self._check_frozen()
            for mode in self.modes:
                chosen = select(_RecordedMemory(self, mode, folder), pair, self.saved["calibration"])
                index = (chosen["selected_index"] if chosen["decision"] == "propose_candidate"
                         else min(range(2), key=lambda i: pair[i]["task_id"]))
                predictions[mode] = dict(selection=chosen, qualified_risk=None,
                    domain_assessment=self.descriptions[mode]["assessment"],
                    actual_policy_selected_index=index)
                partial[mode] = dict(policy_id=f"ordinary-source-memory-{mode}",
                    source_sha256=self.source_sha, artifact_sha256=self.artifact_shas[mode],
                    public_request_sha256=digest(request),
                    candidate_ids=[item["candidate_id"] for item in request["candidates"]],
                    action_probabilities=[float(index == i) for i in range(2)])
            self._check_frozen()
        except BaseException as failure:
            error = dict(type=type(failure).__name__, message=str(failure))
        result = dict(schema=SCHEMA, status="FAILED" if error else "COMPLETED", error=error,
            request_id=identity, request_sha256=digest(request), plan_sha256=self.plan_sha,
            artifact_sha256=self.artifact_shas, domain_sidecar_sha256=self.domain_shas,
            runtime_sha256=self.runtime_sha, parameter_state_sha256=self.state_shas,
            predictions=predictions, partial_policies=partial if error else {},
            evaluation_policies={} if error else partial,
            evaluation_records=self.evaluations[before_attempt:],
            inference_cost=dict(count_memory_attempts=self.attempted-before_attempt,
                count_memory_returns=self.returned-before_returned,
                complete_policy_queries=None if error else self.returned-before_returned,
                actual_model_forwards=0, actual_program_executions=0, actual_new_training=0,
                wall_ns=time.perf_counter_ns()-began, cpu_ns=time.process_time_ns()-cpu,
                timing_boundary="before_terminal_serialization_and_write"),
            native_qualification=False, effect_authority=False, adoption_status="NO_ADOPTION")
        result["observation_sha256"] = digest(result)
        try:
            _write(folder/"OBSERVATION.json", result)
        except BaseException as failure:
            failure.add_note("Terminal write failed; host must retain ATTEMPT and all actual EVAL receipts.")
            raise
        return result


def main():
    parser = argparse.ArgumentParser()
    for field in ("checkpoint", "checkpoint-sha", "directory"):
        parser.add_argument("--"+field, required=True)
    args = parser.parse_args()
    service = SourceMemoryPolicyService(args.checkpoint, args.checkpoint_sha, args.directory)
    from .software_service import unique_object
    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        raise ValueError("bounded single public request required")
    request = json.loads(raw, object_pairs_hook=unique_object)
    print(canonical(service.predict(request)), flush=True)


if __name__ == "__main__":
    main()
