"""Independent read-only audit of retained stopping-head native records.

No candidate module, interpreter, native image or numerical reference is executed.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import traceback
import zipfile

ARCHIVE_SHA = "d25643a3bf874251e5ce197d131e4135a511e5dd163724fef1df156aadb86c1b"
ARCHIVE_BYTES = 1940938
IMAGE_SHA = "ecc8eca59575d0208d9c81347a4c24c545e74dc36b40c48f9e5806259da310c5"
HIA_SHA = "bf5a4ad67eb5a56b72231b2bfc006a99d4f6bdd7a5d203aedc1e4ab41b07bdb0"
RUNTIME = "b5063fbdb63d54992355ad471740f5c602315734d408726d57b2ce774c88869d"
SOURCE_ID = "0db0174601842e1a04ea59ec2e51b042c23ac060336231b3cedfd00a42321587"
NO_NEW = dict(native_calls=0, core_vm_calls=0, candidate_imports=0,
              reference_calls=0, scientific_samples=0, gpu_calls=0)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(data):
    return dict(bytes=len(data), sha256=sha(data))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def unique(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError("duplicate JSON field")
        out[key] = value
    return out


def parse(data):
    return json.loads(data, object_pairs_hook=unique)


def same(left, right, label):
    if canonical(left) != canonical(right):
        raise ValueError(label)


def require(value, label):
    if not value:
        raise ValueError(label)


def exact(value, expected, label):
    require(type(value) is int and value == expected, label)


def write(path, value):
    path = Path(path)
    with path.open("xb") as stream:
        stream.write(json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode()+b"\n")


class Audit:
    def __init__(self, archive, output):
        self.archive = Path(archive)
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=False)
        self.checks = []
        self.input = identity(self.archive.read_bytes())
        same(self.input, dict(bytes=ARCHIVE_BYTES, sha256=ARCHIVE_SHA), "original archive differs")
        self.source = identity(Path(__file__).read_bytes())
        self.protocol = dict(
            schema="hepta.lattice-stopping-retained-independent-review.v1",
            input_archive=self.input, reviewer=self.source, new_execution=NO_NEW,
            checks=["all manifest members and frozen dependencies", "all owned intents and completions",
                    "SQLite owner/lease/call lineage and stored artifact references",
                    "all original readonly and mutable bytes",
                    "normal rejection preserves the whole mutable buffer",
                    "native and non-native Core VM admission counted separately",
                    "same numerical runtime in separate successful main/cold processes"],
            scope="retained record consistency; no independent compiler refinement or external event authority")
        write(self.output/"PROTOCOL.json", self.protocol)
        (self.output/"review.py").write_bytes(Path(__file__).read_bytes())

    def run(self):
        with zipfile.ZipFile(self.archive) as z:
            self.z = z
            names = z.namelist()
            require(len(names) == len(set(names)), "duplicate archive member")
            require(all(not n.startswith("/") and ".." not in Path(n).parts for n in names), "unsafe member")
            manifest = self.obj("MANIFEST.json")
            exact(len(manifest), 653, "original manifested count")
            same(sorted(names), sorted([*manifest, "MANIFEST.json"]), "unmanifested member")
            for name, expected in manifest.items():
                same(identity(z.read(name)), expected, "member identity: "+name)
            self.checks.append(dict(check="complete original archive", manifested_files=len(manifest),
                                    archive_members=len(names), bytes=sum(v["bytes"] for v in manifest.values())))
            frozen = self.obj("frozen_v3/FROZEN.json")
            exact(len(frozen), 25, "frozen member count")
            for name, expected in frozen.items():
                same(identity(z.read("frozen_v3/"+name)), expected, "frozen identity: "+name)
            plans = self.obj("frozen_v3/CASES.json")
            exact(len(plans["main"]), 102, "main plan count")
            protocol = self.obj("frozen_v3/PROTOCOL.json")
            exact(protocol["planned_owned_calls"], 103, "owned budget")
            exact(protocol["planned_native_admission_calls"], 12, "native admission budget")
            exact(protocol["reference_preparation_calls"], 102, "original oracle preparation budget")
            require(protocol["source_id"] == SOURCE_ID, "frozen source identity")
            for version in ("frozen_v1", "frozen_v2"):
                for name in frozen:
                    if name == "CASES.json" or name.startswith("HEAD-"):
                        require(z.read(version+"/"+name) == z.read("frozen_v3/"+name),
                                "revised custody changed an input: "+version+"/"+name)
            heads = {}
            for name in frozen:
                if name.startswith("HEAD-"):
                    data = z.read("frozen_v3/"+name)
                    head = parse(data)
                    require(canonical(head) == data, "head bytes not canonical")
                    heads[sha(data)] = head
            exact(len(heads), 5, "full head count")
            self.checks.append(dict(check="frozen 25 members and unchanged five heads/cases",
                                    frozen_files=len(frozen), heads=sorted(heads),
                                    protocol=identity(z.read("frozen_v3/PROTOCOL.json"))))
            result = self.obj("executed/RESULT.json")
            require(result["status"] == "passed", "original aggregate status")
            exact(result["actual_owned_native_calls"], 103, "original owned total")
            exact(result["actual_native_admission_calls"], 12, "original build total")
            exact(result["actual_total_native_calls"], 115, "original native total")
            rows = []
            phases = {}
            for name, cases in (("main", plans["main"]), ("cold", [plans["cold"]])):
                phases[name], phase_rows = self.phase(name, cases, heads, protocol)
                rows.extend(phase_rows)
                same(self.obj("executed/"+name+"/RESULT.json"), result["phases"][name],
                     "aggregate phase differs")
            starts, ends = {}, {}
            for name in ("main", "cold"):
                start = self.obj("observed_process_records/"+name.upper()+"_START.json")
                end = self.obj("observed_process_records/"+name.upper()+"_STATUS.json")
                starts[name], ends[name] = start, end
                require(start["reused"] is False and start["job"]["launch_state"] == "launched",
                        "original phase was not independently launched")
                require(start["job"]["id"] == end["job_id"], "phase process identity")
                require(end["state"] == "succeeded" and end["output_complete"] is True
                        and end["output_durable"] is True
                        and end["terminal_publication_confirmed"] is True
                        and end["automatic_retry"] is False, "phase not durably complete")
                exact(end["exit_code"], 0, "phase process exit")
                exact(end["log_bytes"]["stderr"]["stored"], 0, "phase stderr")
            require(starts["main"]["job"]["id"] != starts["cold"]["job"]["id"], "not a new cold process")
            require(starts["cold"]["job"]["created_unix_ms"] > ends["main"]["at_unix_ms"],
                    "cold did not follow main termination")
            require(phases["main"]["service_image_id"] != phases["cold"]["service_image_id"],
                    "cold did not have a fresh service artifact")
            for p in phases.values():
                del p["service_image_id"]
            answer = dict(
                schema="hepta.lattice-stopping-retained-independent-result.v1", status="passed",
                original_archive=self.input, original_result=identity(z.read("executed/RESULT.json")),
                reviewer=self.source, protocol=identity((self.output/"PROTOCOL.json").read_bytes()),
                manifested_files=len(manifest), archive_members=len(names), frozen_files=len(frozen),
                complete_heads=5, phases=phases, actual_owned_native_calls=103,
                actual_build_native_calls=12, actual_total_native_calls=115,
                additional_retained_core_vm_executions=12,
                original_reference_preparation_calls=102,
                new_execution=NO_NEW, original_records_modified=False,
                all_actual_returned_buffer_references=206, readonly_buffers_unchanged=103,
                rejected_entire_mutable_buffers_unchanged=43,
                new_process_and_service_for_cold=True,
                cold_scope="one frozen stateless transition at the same model/runtime/image; no persisted belief frontier was restored",
                observations_are_fixed_qualification_inputs=True,
                no_independent_task_outcome_or_iid_quality_claim=True,
                limits=["retained trusted-service evidence is checked, not attested against a hostile host",
                        "same-compiler encoding checks are not independent machine refinement",
                        "the caller supplies state/event provenance; no durable Cell or device transaction",
                        "the 102 fixed preparation oracle calls predate execution; this review calls no oracle"])
            write(self.output/"CHECKS.json", dict(checks=self.checks, calls=rows))
            write(self.output/"RESULT.json", answer)
            print(json.dumps(answer, sort_keys=True), flush=True)
            return answer

    def obj(self, name):
        return parse(self.z.read(name))

    def phase(self, name, cases, heads, protocol):
        prefix = "executed/"+name
        native = prefix+"/native"
        receipt = self.obj(native+"/build_receipt.json")
        image = receipt["native_image"]
        source = receipt["source"]
        require(image["sha256"] == IMAGE_SHA and source["sha256"] == HIA_SHA, "actual numerical identity")
        same(identity(self.z.read(native+"/lattice_stopping_step.so")), image, "actual saved image")
        same(identity(self.z.read(native+"/lattice_stopping_step.hepta")), source, "actual HIA source")
        require(self.z.read(native+"/lattice_stopping_step.hepta") ==
                self.z.read("frozen_v3/source/tools/hcsn/lattice_stopping_native_20261231/lattice_stopping.hepta"),
                "source changed at build")
        runtime = self.obj(prefix+"/RUNTIME.json")
        require(runtime["id"] == RUNTIME and sha(canonical(runtime["manifest"])) == RUNTIME,
                "runtime manifest identity")
        m = runtime["manifest"]
        same(m["image"], image, "runtime image")
        same(m["installation"], receipt["installation"], "runtime installation")
        for file, digest in m["sources"].items():
            require(sha(self.z.read("frozen_v3/source/"+file)) == digest, "actual runtime dependency: "+file)
        require(sha(canonical(dict(schema=m["schema"], sources=m["sources"]))) == SOURCE_ID,
                "full source id")
        phase_intent = self.obj(prefix+"/PHASE_INTENT.json")
        same(phase_intent["protocol"], identity(self.z.read("frozen_v3/PROTOCOL.json")), "phase protocol")
        same(phase_intent["frozen_manifest"], identity(self.z.read("frozen_v3/FROZEN.json")), "phase freeze")
        require(phase_intent["phase"] == name and phase_intent["automatic_replay_permitted"] is False,
                "phase identity or replay contract")
        exact(phase_intent["max_attempts"], 1, "maximum attempts")
        environment = self.obj(prefix+"/ENVIRONMENT.json")
        require(environment["head"] == protocol["hepta_pin"] and
                environment["tree"] == protocol["hepta_tree"] and environment["tracked_status"] == "",
                "compiler pin/cleanliness")
        same(environment["installation"], m["installation"], "actual installation")
        same(environment["environment"], protocol["expected_platform"], "actual platform")

        database = self.z.read(native+"/state/state.sqlite3")
        dbpath = self.output/(name+".copy.sqlite3")
        dbpath.write_bytes(database)
        con = sqlite3.connect(dbpath.as_uri()+"?mode=ro&immutable=1", uri=True)
        con.row_factory = sqlite3.Row
        require(con.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "SQLite integrity")
        artifact_rows = [dict(r) for r in con.execute("SELECT * FROM artifacts")]
        artifacts = {r["id"]: r for r in artifact_rows}
        for r in artifact_rows:
            data = self.z.read(native+"/state/artifacts/"+r["sha256"])
            require(sha(data) == r["sha256"], "artifact data hash")
        def get(ref):
            row = artifacts[ref["id"]]
            same({k:row[k] for k in ("id","sha256","uri")}, ref, "full store reference")
            data = self.z.read(native+"/state/artifacts/"+row["sha256"])
            require(sha(data) == row["sha256"], "referenced store bytes")
            return data
        owners = [dict(r) for r in con.execute("SELECT * FROM hia_owned_lease_owners_v1")]
        leases = [dict(r) for r in con.execute("SELECT * FROM hia_owned_leases_v1")]
        exact(len(owners), 1, "single owner")
        exact(len(leases), 1, "single owned lease")
        owner, lease = owners[0], leases[0]
        require(owner["state"] == "closed" and lease["state"] == "released", "owner/lease final state")
        binding = parse(owner["binding"])
        same(binding["implementation"], receipt["installation"], "owner implementation")
        same(binding["session"]["source"], source, "owner source")
        require(binding["session"]["adoption"] == dict(generation="1", epoch="1"), "owner generation")
        acquired = parse(lease["lease"])
        require(lease["owner"] == owner["owner"] and lease["request_id"] == "kernel", "lease owner binding")
        require(acquired["id"] == lease["lease_id"] and acquired["generation"] == "1", "lease generation")
        require(acquired["artifact"]["sha256"] == IMAGE_SHA, "lease image")
        require(get(acquired["artifact"]) == self.z.read(native+"/lattice_stopping_step.so"),
                "leased image bytes")
        release = parse(lease["release_result"])
        require(release["released"] is True and release["artifact_retained"] is True
                and release["generation"] == "1", "release result")
        liveleases = [dict(r) for r in con.execute("SELECT * FROM leases")]
        exact(len(liveleases), 1, "single service lease")
        exact(liveleases[0]["active"], 0, "service lease remains active")
        require(liveleases[0]["id"] == lease["lease_id"], "service/owner lease differs")
        same(parse(liveleases[0]["artifact"]), acquired["artifact"], "service lease artifact differs")
        call_rows = {r["request_id"]: dict(r) for r in con.execute("SELECT * FROM hia_owned_lease_calls_v1")}
        exact(len(call_rows), len(cases), "service call count")
        closed = self.obj(native+"/closed.json")
        require(closed["closed"] is True and closed["state"] == "closed"
                and closed["active"] == [] and closed["blocked"] == [] and closed["released"] == ["kernel"]
                and closed["owner"] == owner["owner"], "closure receipt")
        phase_result = self.obj(prefix+"/RESULT.json")
        require(phase_result["status"] == "passed" and phase_result["runtime_id"] == RUNTIME, "phase result")
        same(phase_result["owned"], dict(complete=len(cases), intents=len(cases), invalid=[],
                                       unresolved=[], unexpected_intents=[]), "phase accounting")

        callnames = [n for n in self.z.namelist() if n.startswith(prefix+"/calls/")]
        expected_names = [prefix+"/calls/call-"+format(i,"04d")+suffix
                          for i in range(1,len(cases)+1) for suffix in (".intent.json",".complete.json")]
        same(sorted(callnames), sorted(expected_names), "extra or missing call/exception records")
        flattened = self.obj(prefix+"/CALLS.json")
        payload_set = self.obj(prefix+"/PAYLOADS.json")
        exact(len(flattened), len(cases), "flattened calls count")
        rows, statuses = [], Counter()
        last_completed = 0
        for ordinal, case in enumerate(cases, 1):
            callprefix = prefix+"/calls/call-"+format(ordinal,"04d")
            intent = self.obj(callprefix+".intent.json")
            item = self.obj(callprefix+".complete.json")
            require(intent["schema"] == "hepta.lattice-native-intent.v1"
                    and item["schema"] == "hepta.lattice-native-completion.v1"
                    and item["state"] == "returned-and-recorded", "record schema")
            same(item["intent"], intent, "exact embedded intent")
            same(intent["case"], case, "frozen case binding")
            same(intent["image"], image, "intent image")
            same(intent["source"], source, "intent source")
            require(intent["runtime_id"] == RUNTIME and intent["phase"] == name
                    and intent["automatic_replay_permitted"] is False, "intent runtime/phase")
            exact(intent["ordinal"], ordinal, "intent ordinal")
            key = "lattice-stopping/qualification01/"+name+"/"+str(ordinal)
            require(intent["request_key"] == key, "request key")
            raw = item["raw_call"]
            same(raw, flattened[ordinal-1], "flattened actual call")
            code = item["code"]
            exact(code, case["expected_status"], "returned status")
            exact(raw["status"], code, "raw returned status")
            require(raw["request_key"] == key and raw["runtime_id"] == RUNTIME, "raw identity")
            before = bytes.fromhex(case["before_hex"])
            readonly = bytes.fromhex(case["input_hex"])
            after = bytes.fromhex(item["after_hex"])
            require(after == bytes.fromhex(case["expected_after_hex"]), "frozen complete numerical result")
            if code:
                require(after == before, "rejected whole output changed")
            for label, data in (("input",readonly),("before",before),("after",after)):
                same(raw[label], identity(data), "raw buffer identity")
            observed = raw["native_receipt"]
            require(observed["status"] == "returned" and observed["termination_confirmed"] is True,
                    "native call termination")
            same(observed["values"], [code], "actual return scalar")
            same(observed["artifact"], acquired["artifact"], "exact image reference")
            require(observed["generation"] == acquired["generation"], "actual lease generation")
            buffers = observed["buffers"]
            exact(len(buffers), 2, "buffer inventory")
            same([[b["argument"],b["kind"]] for b in buffers], [[0,"readbuf"],[1,"mutbuf"]],
                 "exact ordered ABI buffers")
            for buffer, expected in zip(buffers, (readonly,after)):
                data = get(buffer["artifact"])
                require(data == expected, "actual retained buffer content")
                exact(buffer["byte_length"], len(data), "returned extent")
                require(buffer["sha256"] == sha(data), "buffer hash")
                require(bytes.fromhex(item["payloads"][sha(data)]) == data
                        and bytes.fromhex(payload_set[sha(data)]) == data, "captured payload bytes")
            same(sorted(item["payloads"]), sorted({sha(readonly),sha(after)}), "extraneous payload")
            row = call_rows[key]
            request = parse(row["request"])
            require(row["state"] == "complete" and row["owner"] == owner["owner"]
                    and row["acquire_request_id"] == "kernel", "owned journal binding/state")
            same(parse(row["result"]), observed, "owned journal receipt")
            same(request["lease"], acquired, "owned journal lease")
            require(request["function"] == "lattice_stopping_step"
                    and request["acquire_request_id"] == "kernel", "owned function binding")
            same(request["arguments"], [dict(bytes_hex=readonly.hex()),dict(bytes_hex=before.hex())],
                 "owned original arguments")
            started, completed = int(row["started_ns"]), int(row["completed_ns"])
            require(int(lease["acquired_ns"]) <= started <= completed <= int(lease["released_ns"])
                    and started >= last_completed, "owned event ordering")
            last_completed = completed
            if code == 0:
                fields = struct.unpack("<4s5IQQ14I", after)
                old, new, operation = fields[2:5]
                input_state, input_operation = struct.unpack_from("<II", readonly, 20)
                require(old == input_state and operation == input_operation, "event/result binding")
                require(new == (old if operation==0 else old-1 if operation==1 else old+1),
                        "stateless index transition")
                require(fields[0] == b"LSR1" and fields[1] == 1 and fields[16] == 1
                        and all(x == 0 for x in fields[17:]), "complete committed result")
                require(case["head_identity"] in heads, "complete frozen head identity")
                # Field-to-stored-row checks; does not call a model or the preparation oracle.
                row_offset = 48+64*new
                require(fields[5] == struct.unpack_from("<I", readonly, row_offset+8)[0],
                        "returned action differs from stored target row")
                require(fields[6] == struct.unpack_from("<Q", readonly, row_offset+40)[0]
                        and fields[7] == struct.unpack_from("<Q", readonly, 32)[0],
                        "returned value differs from stored target row")
                if name == "cold":
                    typed = item["typed_result"]
                    require(typed["head_identity"] == case["head_identity"]
                            and typed["runtime_id"] == RUNTIME and typed["input_sha256"] == sha(readonly),
                            "typed cold contract")
                    same(typed["native_receipt"], observed, "typed actual receipt")
                    require(typed["result"]["state_before"] == old and
                            typed["result"]["state_after"] == new and
                            typed["result"]["operation"] == operation, "typed cold transition")
                else:
                    require(item["typed_result"] is None, "unexpected typed main path")
            statuses[str(code)] += 1
            rows.append(dict(phase=name,ordinal=ordinal,status=code,
                             intent=identity(self.z.read(callprefix+".intent.json")),
                             completion=identity(self.z.read(callprefix+".complete.json")),
                             input=identity(readonly),before=identity(before),after=identity(after),
                             exact_service_arguments_and_receipt=True,full_store_references=True))
        observed_statuses = {str(k):statuses[str(k)] for k in (0,10,11,12,13)}
        same(observed_statuses, phase_result["status_counts"], "actual status histogram")
        if name == "main":
            same(observed_statuses, protocol["expected_main_status_counts"], "frozen status histogram")

        measurement_bytes = self.z.read(native+"/measurements.json")
        require(measurement_bytes == get(receipt["evaluation"]["measurements"]), "stored measurements reference")
        measurements = parse(measurement_bytes)
        native_total, vm_total = 0, 0
        admission = []
        for role in ("baseline","candidate"):
            nr = measurements["native_runs"][role]["normal"]
            vr = measurements["reference_runs"][role]
            for run in (nr,vr):
                require(run["started"] is True and run["termination_confirmed"] is True, "build run complete")
                exact(run["returncode"], 0, "build run exit")
                report = run["report"]
                require(report["complete"] is True, "build report complete")
                for key in ("completed_cases","planned_cases"):
                    exact(report[key], 3, "build "+key)
                exact(report["repetitions"], 1, "build repetitions")
                exact(report["warmup"], 0, "build warmup")
                exact(len(report["observations"]), 3, "build observations")
                same([x["values"] for x in report["observations"]], [[0],[10],[13]],
                     "actual admission values")
            nreport, vreport = nr["report"], vr["report"]
            exact(nreport["measured_calls"], 3, "native build call count")
            require(nreport["artifact_sha256"] == IMAGE_SHA and
                    all(x["mismatch"] is False for x in nreport["observations"]), "build native image/outcome")
            require(vreport["native_code_executed"] is False, "Core VM scope")
            native_total += nreport["measured_calls"]
            vm_total += vreport["completed_cases"]
            admission.append(dict(role=role,native_calls=3,core_vm_calls=3,
                                  native_image=IMAGE_SHA,core_vm_native_code_executed=False))
        for filename, field in (("evaluation_receipt.json","evaluation_receipt"),
                                ("full_cost_ledger.json","full_cost_ledger")):
            require(self.z.read(native+"/"+filename) == get(receipt["evaluation"][field]),
                    "actual evaluation artifact: "+filename)
        # Only inspect service bookkeeping; no service is opened or instantiated.
        requests = [dict(r) for r in con.execute("SELECT * FROM requests")]
        require(all(r["state"] == "completed" for r in requests), "pending service request")
        require(sum(r["tool"] == "hia_evaluate" for r in requests) == 1, "unexpected second evaluation")
        require(sum(r["tool"] == "hia_adopt" for r in requests) == 1, "unexpected second adoption")
        require(all(parse(r["response"])["status"] == "completed" for r in requests), "failed service response")
        con.close()
        same(identity(dbpath.read_bytes()), identity(database), "read-only SQLite copy changed")
        self.checks.append(dict(check="phase service and exact retained calls",phase=name,
                               artifact_rows=len(artifacts),owned_calls=len(cases),returned_buffer_refs=2*len(cases),
                               runtime_sources=len(m["sources"]),native_admission=native_total,
                               core_vm_admission=vm_total,admission=admission,
                               measurement=identity(measurement_bytes),
                               sqlite_integrity="ok",sqlite_copy_unchanged=True))
        return dict(owned_calls=len(cases),status_counts=observed_statuses,
                    artifact_rows=len(artifacts),native_build_calls=native_total,core_vm_calls=vm_total,
                    runtime_id=RUNTIME,image_sha256=IMAGE_SHA,source_sha256=HIA_SHA,
                    service_image_id=acquired["artifact"]["id"],owner_closed=True), rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    audit = Audit(args.archive,args.output.resolve())
    try:
        audit.run()
    except BaseException as error:
        write(audit.output/"FAILURE.json",dict(type=type(error).__name__,error=str(error),
              traceback=traceback.format_exc(),new_execution=NO_NEW,reviewer=audit.source,
              checks_completed=audit.checks,original_archive=audit.input))
        raise


if __name__ == "__main__":
    main()
