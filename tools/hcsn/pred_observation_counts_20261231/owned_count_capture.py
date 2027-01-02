"""Frozen 24-case capture through the installed original HIA code owner.

This module does not create a service, rewrite a journal, or infer a business
owner. Its only execution entry is run(), after the original admission and
fresh adoption. A failed/unknown call fences this instance permanently.
"""
from pathlib import Path
import hashlib
import json
import struct
import time


PROFILE = "hepta.pred-count.owned-full-frame.v1"
FUNCTION = "pred_count_step_v1"
CASE_COUNT = 24
FRAME_BYTES = 66688
WORDS = 8320
SLOT = "pred-count-v9/isolated-frame-r0"
OWNER = SLOT + "-owner"
ACQUISITION = "count-kernel"
REQUEST_PREFIX = "pred-count-v9-frame-r0/owned"
NATIVE_CALL_MS = 5000


def decode_positive_frame(raw, expected_t):
    """Decode original captured bytes; large integer summaries remain strings."""
    if type(raw) is not bytes or len(raw) != FRAME_BYTES:
        raise RuntimeError("actual complete positive frame required")
    header = struct.unpack_from("<8I", raw)
    if (raw[:4] != b"PCT1" or header[1:] !=
            (1, 1, expected_t, 66560, 64, 2, 64)
            or not 1 <= expected_t <= 64 or any(raw[32:64])
            or any(x not in (0, 1) for x in raw[64:64 + expected_t])
            or any(raw[64 + expected_t:128])):
        raise RuntimeError("actual positive frame header or history differs")
    sums = [0, 0]
    maximum = nonzero = count = 0
    expected_plane = 1 << (expected_t - 1)
    for index, (value,) in enumerate(struct.iter_unpack("<Q", raw[128:])):
        sign, local = divmod(index, 64 * 65)
        flips, correct = divmod(local, 65)
        if (value > expected_plane
                or ((flips >= expected_t or correct > expected_t) and value != 0)):
            raise RuntimeError("actual count slot lies outside the declared integer domain")
        sums[sign] += value
        maximum = max(maximum, value)
        nonzero += value != 0
        count += 1
    if count != WORDS or sums != [expected_plane, expected_plane]:
        raise RuntimeError("actual decoded count mass differs")
    return dict(t=expected_t, u64_words_decoded=count, u64_words_compared_to_oracle=count,
        plane_mass_decimal=[str(x) for x in sums], total_mass_decimal=str(sum(sums)),
        maximum_count_decimal=str(maximum), nonzero_slots=nonzero,
        contains_integer_above_2_power_53=maximum > (1 << 53),
        observed_prefix_hex=raw[64:64 + expected_t].hex(),
        joint_history_authenticated=False, Beta_or_posterior_decoded=False)


class FrozenCountCapture:
    """One fresh process instance, one original lease, exactly the fixed panel.

    Construction of this Python wrapper is pure. start() adopts an already
    validated original evaluation. No code owner is constructed a second time.
    """
    def __init__(self, *, service, session, capture, manifest_sha256, source,
                 image, panel_identity, workload_identity, workload, panel,
                 expected_frames, context_deadline, native_call_ms,
                 save, write_bytes, identity, require, monitor, durable_event):
        self.service, self.session = service, session
        self.capture = Path(capture)
        self.manifest_sha256 = manifest_sha256
        self.source, self.image = source, image
        self.panel_identity, self.workload_identity = panel_identity, workload_identity
        self.panel = json.loads(json.dumps(panel, allow_nan=False))
        self.workload = json.loads(json.dumps(workload, allow_nan=False))
        self.expected_frames = bytes(expected_frames)
        self.deadline = context_deadline
        self.save, self.write_bytes, self.identity = save, write_bytes, identity
        self.require, self.monitor, self.event = require, monitor, durable_event
        self.require(native_call_ms == NATIVE_CALL_MS, "owned native cap differs")
        self.require(len(self.workload["cases"]) == len(self.panel["cases"]) == CASE_COUNT,
                     "owned frozen case count differs")
        self.owner = self.acquired = self.binding = self.close_plan = None
        self.adoption = self.summary = self.closed = None
        self.start_attempted = self.owner_attempted = self.owner_returned = self.acquire_attempted = False
        self.close_attempted = self.fenced = False
        self.attempted = []
        self.returned = []
        self.cases = []
        self.readbacks = []

    def _remaining(self, *, before_native=False):
        self.monitor()
        required = NATIVE_CALL_MS / 1000 if before_native else 0
        if time.monotonic() + required >= self.deadline:
            raise RuntimeError("conservative original-context capture deadline reached")

    def start(self, *, candidate, build, evaluation, receipts):
        if self.start_attempted or self.fenced or self.close_attempted:
            raise RuntimeError("owner start cannot be replayed")
        self.start_attempted = True
        try:
            self._remaining()
            self.require(build["native_artifact"]["sha256"] == self.image["sha256"],
                         "adoption image differs")
            arguments = self.session.arguments(target_slot=SLOT,
                expected_current=dict(generation="0", epoch="0"),
                candidate_artifact=build["native_artifact"],
                evaluation_receipt=evaluation["evaluation_receipt"],
                verification_receipts=receipts)
            self.event("adoption_intent", dict(arguments=arguments))
            adoption = self.session.client.result("hia_adopt", arguments)
            self.adoption = adoption
            self.save(self.capture / "KERNEL_ADOPTION.private.json", adoption)
            self.event("adoption_returned", adoption)
            self.require(adoption.get("target_slot") == SLOT
                and adoption.get("previous") == dict(generation="0", epoch="0")
                and adoption.get("current") == dict(generation="1", epoch="1")
                and adoption.get("active_artifact") == build["native_artifact"]
                and adoption.get("future_calls_only") is True,
                "original fresh adoption result differs")
            raw = self.session.read(adoption["adoption_receipt"])
            self.write_bytes(self.capture / "ADOPTION_RECEIPT.private.json", raw)
            receipt = json.loads(raw)
            self.require(receipt.get("schema") == "hepta.hia.agent.adoption.v1"
                and receipt.get("context") == self.session.context
                and receipt.get("target_slot") == SLOT
                and receipt.get("previous") == adoption["previous"]
                and receipt.get("current") == adoption["current"]
                and receipt.get("active_artifact") == build["native_artifact"]
                and receipt.get("retained_baseline") == build["native_artifact"]
                and receipt.get("evaluation_receipt") == evaluation["evaluation_receipt"]
                and receipt.get("verification_receipts") == receipts
                and receipt.get("future_calls_only") is True
                and receipt.get("in_flight_versions_retained") is True,
                "original adoption receipt binding differs")
            self.binding = dict(schema=PROFILE, protocol_sha256=self.manifest_sha256,
                source=self.source, image=self.image, installation=self.service.identities,
                context=self.session.context, candidate=candidate, build_receipt=build["build_receipt"],
                evaluation_receipt=evaluation["evaluation_receipt"], verification_receipts=receipts,
                adoption_receipt=adoption["adoption_receipt"], generation=adoption["current"],
                workload=self.workload_identity, panel=self.panel_identity,
                case_ids=[row["id"] for row in self.panel["cases"]], maximum_owned_calls=CASE_COUNT)
            self.close_plan = {ACQUISITION: dict(target_slot=SLOT,
                expected_generation=adoption["current"]["generation"],
                expected_artifact=build["native_artifact"])}
            owner_intent = dict(owner=OWNER, binding=self.binding, close_plan=self.close_plan)
            self.save(self.capture / "OWNER_BINDING.private.json", owner_intent)
            self.event("owner_construct_intent", owner_intent)
            self.owner_attempted = True
            self.owner = self.service.owned_slot_leases(OWNER, self.binding)
            self.owner_returned = True
            self.event("owner_construct_returned", dict(owner=OWNER))
            self._remaining()
            self.event("acquire_intent", dict(request_key=ACQUISITION,
                                               request=self.close_plan[ACQUISITION]))
            self.acquire_attempted = True
            self.acquired = self.owner.acquire(ACQUISITION, SLOT,
                expected_generation=adoption["current"]["generation"],
                expected_artifact=build["native_artifact"])
            self.save(self.capture / "ACQUIRED.private.json", self.acquired)
            self.event("acquire_returned", self.acquired)
            self.require(self.acquired.get("slot") == SLOT
                and self.acquired.get("generation") == "1"
                and self.acquired.get("artifact") == build["native_artifact"]
                and type(self.acquired.get("id")) is str, "original acquired generation differs")
            self._remaining()
        except BaseException:
            self.fenced = True
            raise

    def run(self):
        if self.fenced or self.close_attempted or self.owner is None or self.acquired is None or self.attempted:
            raise RuntimeError("fresh original acquired owner required; no replay")
        started = time.monotonic()
        try:
            for index, (case, row) in enumerate(zip(self.workload["cases"], self.panel["cases"])):
                self._remaining(before_native=True)
                self.require(index == row["index"] and case["function"] == FUNCTION,
                             "owned case order or function differs")
                key = REQUEST_PREFIX + "/" + str(index + 1)
                directory = self.capture / "owned_calls" / format(index + 1, "04d")
                directory.mkdir(parents=True, exist_ok=False)
                initial = tuple(bytes.fromhex(arg["bytes_hex"]) for arg in case["arguments"])
                self.require(len(initial) == 3 and [self.identity(x) for x in initial] == row["initial_arguments"],
                             "owned actual input bytes differ")
                start = row["expected_output_offset"]
                expected = self.expected_frames[start:start + row["expected_output"]["bytes"]]
                self.require(self.identity(expected) == row["expected_output"], "owned expected output differs")
                intent = dict(index=index, case_id=row["id"], request_key=key,
                    acquisition_request=ACQUISITION, lease=self.acquired, function=FUNCTION,
                    arguments=case["arguments"], expected_return_code=row["return_code"],
                    expected_buffers=row["expected_buffers"], protocol_sha256=self.manifest_sha256)
                self.save(directory / "INTENT.private.json", intent)
                self.event("invoke_intent", intent)
                self._remaining(before_native=True)
                self.attempted.append(key)
                call_started = time.monotonic()
                response = self.owner.invoke(ACQUISITION, key, FUNCTION, case["arguments"])
                call_elapsed = time.monotonic() - call_started
                self.returned.append(key)
                self.save(directory / "RECEIPT.private.json", response)
                self.event("invoke_returned", dict(index=index, request_key=key,
                    response=response, wrapper_call_elapsed_seconds=call_elapsed))
                self._remaining()
                self.require(response.get("status") == "returned"
                    and response.get("termination_confirmed") is True
                    and response.get("values") == [row["return_code"]]
                    and type(response["values"][0]) is int
                    and response.get("generation") == self.acquired["generation"]
                    and response.get("artifact") == self.acquired["artifact"],
                    "owned return receipt differs from the original generation or frozen status")
                buffers = response.get("buffers")
                self.require(type(buffers) is list and len(buffers) == 3,
                             "three original returned buffer references required")
                payloads = []
                for argument, item in enumerate(buffers):
                    kind = ("readbuf", "readbuf", "mutbuf")[argument]
                    self.require(type(item.get("argument")) is int and item["argument"] == argument
                        and item.get("kind") == kind and type(item.get("byte_length")) is int
                        and item["byte_length"] == len(initial[argument]),
                        "original returned buffer role or extent differs")
                    data, metadata = self.service.store.get(item["artifact"], kind="invocation-buffer")
                    wanted = dict(lease=self.acquired["id"], generation=self.acquired["generation"],
                        artifact=self.acquired["artifact"], function=FUNCTION,
                        argument=argument, termination_confirmed=True)
                    self.require(type(metadata) is dict and metadata == wanted,
                                 "original full buffer metadata binding differs")
                    self.require(type(data) is bytes and len(data) == len(initial[argument])
                        and self.identity(data)["sha256"] == item.get("sha256")
                        and item["artifact"]["sha256"] == self.identity(data)["sha256"],
                        "original retained buffer bytes differ from their issued reference")
                    expected_bytes = initial[argument] if argument < 2 else expected
                    self.require(data == expected_bytes, "actual complete returned buffer differs from frozen bytes")
                    self.require({k: item[k] for k in ("argument", "kind", "byte_length", "sha256")}
                        == row["expected_buffers"][argument], "returned buffer digest row differs")
                    self.save(directory / ("returned_" + str(argument) + "_METADATA.private.json"), metadata)
                    path = directory / ("returned_" + str(argument) + ".bin")
                    self.write_bytes(path, data)
                    self.require(path.read_bytes() == data, "private actual buffer publication differs")
                    self.readbacks.append((item["artifact"], wanted, path, self.identity(data)))
                    payloads.append(data)
                if index < 8:
                    next_t = struct.unpack_from("<I", initial[1], 16)[0]
                    decoded = decode_positive_frame(payloads[2], next_t)
                else:
                    self.require(tuple(payloads) == initial
                        and struct.unpack_from("<I", payloads[2], 8)[0] == 1,
                        "rejection changed original bytes or old marker one")
                    decoded = dict(rejected_all_three_buffers_unchanged=True,
                        original_output_commit_marker=1, marker_is_not_acceptance=True)
                checks = dict(index=index, case_id=row["id"], request_key=key,
                    original_receipt=self.identity(directory / "RECEIPT.private.json"),
                    actual_buffers=[self.identity(x) for x in payloads],
                    full_byte_comparison=True, return_code=row["return_code"], decoded=decoded,
                    wrapper_call_elapsed_seconds=call_elapsed)
                self.save(directory / "FULL_FRAME_CHECKS.json", checks)
                self.cases.append(checks)
            self._remaining()
            self.require(len(self.attempted) == len(self.returned) == len(self.cases) == CASE_COUNT
                and len(set(self.attempted)) == CASE_COUNT and len(self.readbacks) == 3 * CASE_COUNT,
                "owned full-frame panel incomplete")
            self.summary = dict(schema=PROFILE, profile_complete=True, acquired_generations=1,
                owned_calls_with_confirmed_return=CASE_COUNT, actual_full_buffer_files=len(self.readbacks),
                native_calls_per_confirmed_invoke=1, total_owned_native_calls=CASE_COUNT,
                capture_processes=CASE_COUNT, cases=self.cases,
                positive_full_frames=8, negative_full_buffer_preservation_cases=16,
                positive_count_slots_compared=8 * WORDS, total_returned_buffer_bytes=sum(x[3]["bytes"] for x in self.readbacks),
                elapsed_owned_section_seconds=time.monotonic() - started,
                native_wall_cap_per_owned_call_ms=NATIVE_CALL_MS,
                wrapper_timing_is_not_raw_native_runner_timing=True,
                PRED_or_Agentd_business_owner=False, observation_history_authenticated=False,
                Beta_integration=False, full_domain_or_alias_qualification=False,
                all_captured_values_are_actual_original_store_bytes=True)
            self.save(self.capture / "FULL_FRAME_READBACK.private.json", self.summary)
            return self.summary
        except BaseException:
            self.fenced = True
            raise

    def close(self):
        if self.close_attempted:
            if self.closed is None:
                raise RuntimeError("previous original owner cleanup is unresolved")
            return self.closed
        self.close_attempted = True
        self.fenced = True
        if self.owner is None:
            if self.owner_attempted:
                raise RuntimeError("owner constructor return unobserved; reconcile original journal")
            self.closed = dict(owner_constructed=False, owner_close_required=False,
                               attempted_invocations=list(self.attempted), returned_invocations=list(self.returned))
            return self.closed
        owner, self.owner = self.owner, None
        self.event("owner_close_intent", dict(owner=OWNER, close_plan=self.close_plan))
        result = owner.close(expected_acquisitions=self.close_plan)
        self.save(self.capture / "OWNER_CLOSED.private.json", result)
        self.event("owner_close_returned", result)
        observation = type(owner).observe(self.service, OWNER, self.binding)
        self.save(self.capture / "OWNER_CLOSED_OBSERVATION.private.json", observation)
        self.require(result.get("owner") == OWNER and result.get("closed") is True
            and result.get("state") == "closed" and result.get("active") == [] and result.get("blocked") == [],
            "original owner did not close; pending work must remain fenced")
        self.require(observation.get("owner") == OWNER and observation.get("exists") is True
            and observation.get("closed") is True and observation.get("state") == "closed"
            and observation.get("pending_invocations") == [] and observation.get("read_only") is True
            and observation.get("native_execution_performed") is False,
            "original read-only owner observation did not confirm closure")
        if self.acquired is not None:
            self.require(result.get("released") == [ACQUISITION]
                and len(observation["leases"]) == 1, "original owner release count differs")
            row = observation["leases"][0]
            self.require(row["request_id"] == ACQUISITION and row["request"] == self.close_plan[ACQUISITION]
                and row["lease"] == self.acquired and row["state"] == "released"
                and row["release_result"].get("released") is True
                and row["release_result"].get("generation") == self.acquired["generation"],
                "original released acquisition differs")
        self.require(type(observation.get("completed_invocations")) is int
            and observation["completed_invocations"] == len(self.returned),
            "retained original complete-call count differs; reconcile unknown call")
        for ref, wanted, path, expected in self.readbacks:
            data, metadata = self.service.store.get(ref, kind="invocation-buffer")
            self.require(metadata == wanted and self.identity(data) == expected and data == path.read_bytes(),
                         "original captured bytes changed after original owner closure")
        self.closed = dict(owner_constructed=True, original_close=result,
            read_only_observation=observation, retained_buffers_reread_after_close=len(self.readbacks),
            attempted_invocations=list(self.attempted), returned_invocations=list(self.returned),
            restart_or_resume_qualified=False)
        self.save(self.capture / "OWNER_CUSTODY.private.json", self.closed)
        return self.closed

    def observed_counts(self):
        return dict(owner_construction_attempted=self.owner_attempted,
            owner_construction_returned=self.owner_returned,
            acquire_attempted=self.acquire_attempted, attempted_keys=list(self.attempted),
            returned_keys=list(self.returned), checked_cases=len(self.cases),
            uncertain_attempted_keys=[key for key in self.attempted if key not in self.returned],
            native_calls_for_unreturned_keys="unknown, not zero; inspect original pending row",
            closed=self.closed is not None, automatic_retry=False)
