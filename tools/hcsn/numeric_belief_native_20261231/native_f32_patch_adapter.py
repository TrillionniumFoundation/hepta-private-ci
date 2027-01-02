"""Recovered owned-native transport. Independent recovery qualification required."""
import hashlib
import json
from pathlib import Path
import struct

if __package__:
    from .hia_loader import load_hia
else:
    from hia_loader import load_hia


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def pack_patch(word_count, records):
    return b"P321"+struct.pack("<II", len(records), word_count)+b"".join(
        struct.pack("<III", *record) for record in records)


class NativeProgram:
    def __init__(self, hepta_root, workdir, function, source, cases, max_buffer_bytes):
        self.root = Path(hepta_root).resolve(strict=True)
        self.workdir = Path(workdir).resolve()
        self.workdir.mkdir(parents=True, exist_ok=False)
        self.service = self.owner = self.journal = None
        self.sequence = 0
        self.function = function
        HIAAgentService, Session, ToolClient = load_hia(self.root)
        try:
            self.service = HIAAgentService(self.workdir/"state", artifact_roots=(str(self.workdir),))
            self.journal = (self.workdir/"tool_calls.jsonl").open("w", encoding="utf-8")
            def record(value):
                self.journal.write(json.dumps(value, sort_keys=True)+"\n")
                self.journal.flush()
            client = ToolClient(self.service.call, validate=True, journal=record)
            session = Session(client, prefix="hcsn-recovery-v2-"+function)
            workload = {"schema": "hepta.hia.agent.workload.v2",
                "foreign_buffer_exports": [{"function": function, "max_buffer_bytes": max_buffer_bytes}],
                "cases": cases, "warmup_iterations": 0, "repetitions": 1}
            session.freeze(workload, budget={"max_candidates": 3,
                "max_total_wall_ms": 60000, "max_native_wall_ms": 5000})
            candidate = session.import_program(source.decode(), format="hia-asm.v1")
            checked = session.verify(candidate)
            build = session.emit(candidate, receipts=[checked["verification_receipt"]])
            encoding = session.encoding(candidate, build)
            if not all(c["status"] == "proved" for c in encoding["checks"]):
                raise RuntimeError("native encoding check did not complete")
            receipts = [checked["verification_receipt"], encoding["verification_receipt"]]
            evaluation = session.evaluate(build, build, receipts=receipts)
            if not (evaluation["outcome"] == "unchanged" and evaluation["termination_confirmed"]
                    and evaluation["planned_workload_complete"]):
                raise RuntimeError("frozen native workload did not complete")
            slot = "hcsn-recovery-v2/"+function
            adoption = client.result("hia_adopt", session.arguments(target_slot=slot,
                expected_current={"generation": "0", "epoch": "0"}, candidate_artifact=build["native_artifact"],
                evaluation_receipt=evaluation["evaluation_receipt"], verification_receipts=receipts))
            self.owner = self.service.owned_slot_leases(slot+"-owner", {
                "source": identity(source), "adoption": adoption["current"]})
            self.owner.acquire("kernel", slot, expected_generation=adoption["current"]["generation"],
                               expected_artifact=adoption["active_artifact"])
            image = session.read(build["native_artifact"])
            stem = "bayes_q30" if function == "bayes_q30_step" else function
            (self.workdir/(stem+".so")).write_bytes(image)
            (self.workdir/(stem+".hepta")).write_bytes(source)
            self.receipt = {"schema": "hepta.hcsn.native-recovery-build.v2",
                "source": identity(source), "native_image": identity(image),
                "evaluation": evaluation, "encoding": encoding, "build": build,
                "installation": self.service.identities, "frozen_admission_cases": len(cases),
                "compiler_route": "Python-hosted direct encoder; actual native numerical execution",
                "recovery": "reconstructed wrapper; no inherited qualification",
                "training_calls": 0, "production_model_adopted": False}
            for name in ("evaluation_receipt", "measurements", "full_cost_ledger"):
                (self.workdir/(name+".json")).write_bytes(session.read(evaluation[name]))
            (self.workdir/"build_receipt.json").write_text(json.dumps(self.receipt, indent=2, sort_keys=True)+"\n")
        except BaseException:
            self.close()
            raise

    def run(self, readonly, mutable, scalars=(), request_key=None):
        self.sequence += 1
        key = request_key if request_key is not None else self.function+"/"+str(self.sequence)
        result = self.owner.invoke("kernel", key, self.function, [
            {"bytes_hex": readonly.hex()}, {"bytes_hex": mutable.hex()}, *scalars])
        if result["status"] != "returned" or not result["termination_confirmed"]:
            raise RuntimeError("owned native call did not return normally")
        buffers = result["buffers"]
        if [(b["argument"], b["kind"]) for b in buffers] != [(0, "readbuf"), (1, "mutbuf")]:
            raise RuntimeError("native buffer mapping changed")
        seen, output = [self.service.store.get(b["artifact"])[0] for b in buffers]
        if seen != readonly or len(output) != len(mutable):
            raise RuntimeError("readonly bytes or mutable extent changed")
        code = result["values"][0]
        if code and output != mutable:
            raise RuntimeError("rejected kernel call changed mutable payload")
        return code, output, result

    def close(self):
        if self.owner is not None:
            closed = self.owner.close()
            self.owner = None
            (self.workdir/"closed.json").write_text(json.dumps(closed, sort_keys=True, indent=2)+"\n")
        if self.service is not None:
            self.service.close()
            self.service = None
        if self.journal is not None:
            self.journal.close()
            self.journal = None

    def __enter__(self): return self
    def __exit__(self, *exc): self.close()


class NativeF32Patch(NativeProgram):
    def __init__(self, hepta_root, workdir):
        example = Path(hepta_root)/"examples/hia_f32_patch"
        source = (example/"patch_f32.hepta").read_bytes()
        if source != Path(__file__).with_name("patch_f32.hepta").read_bytes():
            raise ValueError("selected Hepta P321 differs from bundled source")
        if identity(source)["sha256"] != "71b61f0b1e3b99183e7543f688ea76056ef1d58e0ffff5fc01cbb32b8bf61e7d":
            raise ValueError("P321 historical source identity mismatch")
        fixtures = json.loads((example/"SYNTHETIC_FIXTURE.json").read_text())["cases"]
        selected = [next(c for c in fixtures if c["label"] == label) for label in
                    ("first_and_last", "late_preimage_mismatch", "late_new_quiet_nan")]
        cases = [{"function": "patch_f32", "arguments": [
            {"bytes_hex": c["patch_hex"]}, {"bytes_hex": c["payload_hex"]}],
            "expected": {"status": "returned", "values": [c["status"]]}} for c in selected]
        super().__init__(hepta_root, workdir, "patch_f32", source, cases, 131072)

    def invoke(self, patch, payload):
        return self.run(patch, payload)
