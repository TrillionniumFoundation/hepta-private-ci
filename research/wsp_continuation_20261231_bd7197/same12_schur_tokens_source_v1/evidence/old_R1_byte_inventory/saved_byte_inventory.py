"""Bounded saved-byte accounting only: no Fraction, solver, graph or model."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import time
import zipfile

ROOT = Path("/dev/shm/bd719729_wsp/schur_projection_source_v1")
ARCHIVE = ROOT / "input_custody/Same12_v5_Typing_Alias_r1_Actual_Complete.private.zip"
ARCHIVE_SHA = "8590fcf06014c23167b5ef4b9518a96b062040b51c06a860a35679f03b8c683d"
SCHEMA = "hepta.exact-evidence.string-token.v1"
TOKEN = re.compile(rb'"(?:[^"\\]|\\.)*"')
START = time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
signal.signal(signal.SIGALRM, lambda signum, frame: os._exit(124))
signal.setitimer(signal.ITIMER_REAL, 20.0)

def wire(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                       allow_nan=False)+"\n").encode("ascii")
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def save(path, raw):
    fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    try:
        pos = 0
        while pos < len(raw):
            n = os.write(fd, raw[pos:])
            if n <= 0:
                raise OSError("SHORT_WRITE")
            pos += n
        os.fsync(fd)
    finally:
        os.close(fd)
    assert path.read_bytes() == raw
    fd = os.open(path.parent, os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def main():
    original = ARCHIVE.read_bytes()
    assert len(original) == 7043918 and sha(original) == ARCHIVE_SHA
    tokens, index, files, groups = [], {}, [], {}
    dictionary_bytes = occurrences = occurrence_bytes = records = 0
    logical_bytes = envelope_bytes = 0
    with zipfile.ZipFile(ARCHIVE) as z:
        members = sorted((i for i in z.infolist()
            if i.filename.startswith("actual_once/science/")),key=lambda i:i.filename)
        assert sum(i.file_size for i in members) <= 32*1024**2
        for item in members:
            raw = z.read(item)
            assert len(raw) <= 3*1024**2
            kind = ("journal" if item.filename.endswith(".jsonl") else
                    "projection" if "/BP_PROJECTION_" in item.filename else
                    "json" if item.filename.endswith(".json") else "binary")
            g = groups.setdefault(kind,dict(files=0,records=0,logical_bytes=0,
                envelope_bytes=0,new_dictionary_bytes=0,token_occurrences=0))
            g["files"] += 1
            g["logical_bytes"] += len(raw)
            logical_bytes += len(raw)
            before_dict, before_occ, encoded_bytes = dictionary_bytes, occurrences, 0
            units = raw.splitlines(keepends=True) if kind == "journal" else [raw]
            for unit in units:
                records += 1
                g["records"] += 1
                if kind == "binary":
                    encoded_bytes += len(unit)
                    continue
                assert wire(json.loads(unit)) == unit
                segments, position, changed = [], 0, False
                for match in TOKEN.finditer(unit):
                    token = match.group(0)
                    if len(token) < 128:
                        continue
                    changed = True
                    if match.start() > position:
                        segments.append(unit[position:match.start()].decode("ascii"))
                    digest = sha(token)
                    occurrences += 1
                    occurrence_bytes += len(token)
                    if digest in index:
                        ordinal = index[digest]
                        assert tokens[ordinal] == token
                    else:
                        ordinal = len(tokens)
                        index[digest] = ordinal
                        tokens.append(token)
                        dictionary_bytes += len(wire(dict(id=ordinal,
                            raw_ascii=token.decode("ascii"),sha256=digest,bytes=len(token))))
                    segments.append(ordinal)
                    position = match.end()
                if not changed:
                    encoded_bytes += len(unit)
                    continue
                if position < len(unit):
                    segments.append(unit[position:].decode("ascii"))
                packed = wire(dict(schema=SCHEMA,logical_bytes=len(unit),
                    logical_sha256=sha(unit),segments=segments))
                decoded = json.loads(packed)
                rebuilt = b"".join(tokens[s] if type(s) is int else s.encode("ascii")
                    for s in decoded["segments"])
                assert rebuilt == unit
                encoded_bytes += len(packed)
            envelope_bytes += encoded_bytes
            g["envelope_bytes"] += encoded_bytes
            g["new_dictionary_bytes"] += dictionary_bytes-before_dict
            g["token_occurrences"] += occurrences-before_occ
            files.append(dict(name=item.filename,bytes=len(raw),sha256=sha(raw),
                envelope_bytes=encoded_bytes,new_dictionary_bytes=dictionary_bytes-before_dict,
                token_occurrences=occurrences-before_occ))
    assert ARCHIVE.read_bytes() == original
    result = dict(schema="hepta.saved-evidence-byte-inventory.v1",
        status="COMPLETED_BYTE_INVENTORY",source=dict(bytes=len(original),sha256=ARCHIVE_SHA),
        scope="saved R1 original science bytes, no numerical recomputation",
        source_files=len(files),logical_records=records,original_science_bytes=logical_bytes,
        proposed_codec=dict(schema=SCHEMA,minimum_token_bytes=128,
            token_occurrences=occurrences,occurrence_raw_bytes=occurrence_bytes,
            unique_tokens=len(tokens),unique_token_raw_bytes=sum(map(len,tokens)),
            dictionary_record_bytes=dictionary_bytes,envelope_bytes=envelope_bytes,
            total_encoded_bytes=envelope_bytes+dictionary_bytes,
            all_logical_bytes_reconstructed_exactly=True,
            storage_kind="byte-accounting model, not executed target Evidence code"),
        groups=groups,files=files,target_imports=0,fraction_operations=0,
        model_or_solver_calls=0,lost_warm96_reconstructed=False,
        guarantees_full_128_within_evidence_cap=False,
        cost=dict(wall_prefix_seconds=time.monotonic()-START,
            cpu_process_prefix_seconds=time.process_time(),
            interval_scope="prefix before report write and fsync"))
    public = dict(result)
    public.pop("files")
    save(ROOT/"SAVED_BYTE_INVENTORY.private.json",wire(result))
    save(ROOT/"SAVED_BYTE_INVENTORY.public.json",wire(public))
    print(json.dumps(public,sort_keys=True),flush=True)

if __name__ == "__main__":
    main()
