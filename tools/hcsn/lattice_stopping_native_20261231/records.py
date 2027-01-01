"""Durable qualification records; no arithmetic or execution fallback."""
import hashlib
import json
import os
from pathlib import Path
import tempfile


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def identity(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def sync_directory(path):
    descriptor = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def save(path, value):
    """Publish complete bytes atomically without overwriting an earlier record."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode()+b"\n"
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", prefix="."+path.name+".",
                                         suffix=".pending", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        temporary.unlink()
        temporary = None
        sync_directory(path.parent)
    finally:
        if temporary is not None:
            try:
                temporary.unlink()
            except OSError:
                pass


def inspect_completion(intent, item, *, case, image, source, runtime_id):
    if (type(intent) is not dict or type(item) is not dict
            or intent.get("schema") != "hepta.lattice-native-intent.v1"
            or item.get("schema") != "hepta.lattice-native-completion.v1"
            or item.get("state") != "returned-and-recorded"
            or canonical(item.get("intent")) != canonical(intent)
            or canonical(intent.get("case")) != canonical(case)
            or canonical(intent.get("image")) != canonical(image)
            or canonical(intent.get("source")) != canonical(source)
            or intent.get("runtime_id") != runtime_id):
        raise ValueError("complete frozen intent/result binding required")
    if type(intent.get("ordinal")) is not int or intent["ordinal"] < 1:
        raise ValueError("exact positive ordinal required")
    if intent.get("phase") not in ("main", "cold"):
        raise ValueError("declared phase required")
    expected_key = "lattice-stopping/qualification01/"+intent["phase"]+"/"+str(intent["ordinal"])
    if intent.get("request_key") != expected_key:
        raise ValueError("owned request identity differs")
    code, call = item.get("code"), item.get("raw_call")
    if type(code) is not int or type(call) is not dict or type(call.get("status")) is not int:
        raise ValueError("exact returned status required")
    if (code != call["status"] or code != case["expected_status"]
            or call.get("request_key") != expected_key or call.get("runtime_id") != runtime_id):
        raise ValueError("returned code or runtime/request identity differs")
    before = bytes.fromhex(case["before_hex"])
    readonly = bytes.fromhex(case["input_hex"])
    after = bytes.fromhex(item["after_hex"])
    if after != bytes.fromhex(case["expected_after_hex"]) or code and after != before:
        raise ValueError("frozen exact result differs or rejected call wrote output")
    for name, data in (("input", readonly), ("before", before), ("after", after)):
        if canonical(call.get(name)) != canonical(identity(data)):
            raise ValueError("full native input/output identity differs")
    receipt = call.get("native_receipt")
    if (type(receipt) is not dict or receipt.get("status") != "returned"
            or receipt.get("termination_confirmed") is not True
            or canonical(receipt.get("values")) != canonical([code])
            or receipt.get("artifact", {}).get("sha256") != image["sha256"]):
        raise ValueError("confirmed actual image receipt required")
    buffers = receipt.get("buffers")
    if (type(buffers) is not list or len(buffers) != 2
            or any(type(buffer) is not dict for buffer in buffers)
            or canonical([[x.get("argument"), x.get("kind")] for x in buffers])
               != canonical([[0, "readbuf"], [1, "mutbuf"]])):
        raise ValueError("complete ordered native buffer mapping required")
    for buffer, expected in zip(buffers, (readonly, after)):
        data = bytes.fromhex(item["payloads"][buffer["sha256"]])
        if (type(buffer.get("byte_length")) is not int or buffer["byte_length"] != len(data)
                or buffer["sha256"] != hashlib.sha256(data).hexdigest()
                or buffer.get("artifact", {}).get("sha256") != buffer["sha256"]
                or data != expected):
            raise ValueError("actual retained buffer bytes differ")
    return code


class Recorder:
    def __init__(self, actor, directory, phase, cases):
        self.actor, self.directory, self.phase = actor, Path(directory), phase
        self.cases, self.completed, self.failed = cases, 0, False
        self.directory.mkdir(parents=True, exist_ok=False)

    def invoke(self, case, *, typed_head=None):
        if self.failed or self.completed >= len(self.cases):
            raise RuntimeError("failed or exhausted phase cannot execute")
        if canonical(case) != canonical(self.cases[self.completed]):
            raise ValueError("case differs from the next frozen request")
        ordinal = self.completed+1
        key = "lattice-stopping/qualification01/"+self.phase+"/"+str(ordinal)
        prefix = self.directory/("call-"+format(ordinal, "04d"))
        intent = dict(schema="hepta.lattice-native-intent.v1", phase=self.phase, ordinal=ordinal,
            request_key=key, case=case, source=self.actor.receipt["source"],
            image=self.actor.receipt["native_image"], runtime_id=self.actor.runtime_id,
            automatic_replay_permitted=False, state="pending")
        self.failed = True
        save(Path(str(prefix)+".intent.json"), intent)
        try:
            readonly, before = bytes.fromhex(case["input_hex"]), bytes.fromhex(case["before_hex"])
            typed = None
            if typed_head is None:
                code, after, receipt = self.actor.invoke(readonly, before, request_key=key)
            else:
                import struct
                if before != bytes([0xa5])*96:
                    raise ValueError("typed default output preimage differs from frozen case")
                state, operation = struct.unpack_from("<II", readonly, 20)
                typed = self.actor.step(typed_head, state, operation, request_key=key)
                receipt = typed["native_receipt"]
                code = receipt["values"][0]
                after = self.actor.service.store.get(receipt["buffers"][1]["artifact"])[0]
            call = self.actor.calls[-1]
            if canonical(call["native_receipt"]) != canonical(receipt):
                raise RuntimeError("actor and returned native receipt differ")
            payloads = {}
            for buffer in receipt["buffers"]:
                data = self.actor.service.store.get(buffer["artifact"])[0]
                payloads[buffer["sha256"]] = data.hex()
            item = dict(schema="hepta.lattice-native-completion.v1", state="returned-and-recorded",
                        intent=intent, code=code, after_hex=after.hex(), raw_call=call,
                        payloads=payloads, typed_result=typed)
            # Preserve an actual mismatch before refusing; never create a success record for it.
            try:
                inspect_completion(intent, item, case=case, image=intent["image"],
                                   source=intent["source"], runtime_id=intent["runtime_id"])
            except BaseException:
                save(Path(str(prefix)+".mismatch.json"), item)
                raise
            save(Path(str(prefix)+".complete.json"), item)
            self.completed += 1
            self.failed = False
            return item
        except BaseException as error:
            try:
                save(Path(str(prefix)+".exception.json"), dict(type=type(error).__name__, error=str(error),
                    outcome="retain original owner/service records; no automatic replay"))
            except BaseException:
                pass
            raise


def phase_records(directory, cases, receipt, runtime_id):
    directory = Path(directory)
    complete, invalid, unresolved, rows = 0, [], [], []
    for index, case in enumerate(cases, 1):
        prefix = directory/("call-"+format(index, "04d"))
        intent_path = Path(str(prefix)+".intent.json")
        completion_path = Path(str(prefix)+".complete.json")
        if not intent_path.exists():
            if completion_path.exists():
                invalid.append(dict(ordinal=index, error="completion without intent"))
            continue
        try:
            intent, item = json.loads(intent_path.read_bytes()), json.loads(completion_path.read_bytes())
            if intent.get("ordinal") != index or intent.get("phase") != directory.parent.name:
                raise ValueError("ordinal or phase differs from file path")
            if Path(str(prefix)+".exception.json").exists() or Path(str(prefix)+".mismatch.json").exists():
                raise ValueError("exception or mismatch record remains")
            inspect_completion(intent, item, case=case, image=receipt["native_image"],
                               source=receipt["source"], runtime_id=runtime_id)
            rows.append(item)
            complete += 1
        except (ValueError, KeyError, TypeError, OSError) as error:
            unresolved.append(index)
            if completion_path.exists():
                invalid.append(dict(ordinal=index, error=str(error)))
    expected = {"call-"+format(i, "04d")+".intent.json" for i in range(1, len(cases)+1)}
    expected_complete = {name.removesuffix(".intent.json")+".complete.json" for name in expected}
    extra = sorted([path.name for path in directory.glob("*.intent.json") if path.name not in expected]+
                   [path.name for path in directory.glob("*.complete.json") if path.name not in expected_complete])
    return dict(intents=len(list(directory.glob("*.intent.json"))), complete=complete,
                unresolved=unresolved, invalid=invalid, unexpected_intents=extra), rows

