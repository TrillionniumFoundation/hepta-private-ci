"""Freeze finite byte-level HIA memory calls; this program never runs HIA."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys

from tools.hcsn.clock_memory_20261231.model import Gene, Memory, Sample, canonical


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main(output, native_source):
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location("clock_memory_raw_frozen", Path(native_source)/"raw.py")
    raw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(raw)
    calls = []
    genes = {}
    group_summaries = []

    def add(name, config, query, before, expected, status, metadata):
        number = len(calls)+1
        relative = f"calls/{number:04d}-{name}"
        path = root/relative
        path.mkdir(parents=True)
        payloads = dict(config=config, input=query, before=before, expected=expected)
        files = {}
        for key, content in payloads.items():
            target = path/(key+".bin")
            target.write_bytes(content)
            files[key] = dict(path=str(target.relative_to(root)), bytes=len(content), sha256=digest(content))
        entry = dict(number=number, name=name, status=status, files=files, metadata=metadata)
        (path/"CALL.json").write_bytes(canonical(entry))
        calls.append(entry)

    # Whole-buffer reference is constructed from an explicit newest-first list.
    # It does not call model.ingest, build.source, or native code.
    groups = [(2,1,4,2**63-4), (2,2,6,2**32-3), (5,2,9,0),
              (33,2,36,0), (33,8,36,123)]
    pattern = (0, 1, -1, -(2**31), 2**31-1, 17, -30000000, 213)
    for slots, channels, length, start in groups:
        name = f"s{slots}-c{channels}"
        gene = Gene(slots, channels, "declared-event-grid-v1", 1, 64, "signed-i32-observation")
        genes[name] = gene.dumps().decode()
        memory = Memory(gene)
        config = raw.config_bytes(gene)
        for offset in range(length):
            tick = start+offset
            values = tuple(pattern[(3*offset+i) % len(pattern)] for i in range(channels))
            event = digest(f"{name}/{offset}/{tick}".encode())
            query = raw.input_bytes(memory, tick, values, event, expected_state=memory.identity)
            before = raw.state_bytes(memory)
            after = Memory(gene, (Sample(tick, values, event),)+memory.rows[:slots-1])
            expected = raw.state_bytes(after)
            if raw.decode_state(gene, expected) != after:
                raise AssertionError("canonical raw codec round trip failed during preparation")
            add(f"{name}-step{offset:02d}", config, query, before, expected, 0,
                dict(group=name, ordinal=offset, before_identity=memory.identity,
                     after_identity=after.identity, clock_tick=tick, valid_count=len(after.rows),
                     reference="explicit immutable list shift; no model.ingest invocation"))
            memory = after
        group_summaries.append(dict(slots=slots, channels=channels, calls=length,
             first_tick=start, final_tick=memory.cursor, final_count=len(memory.rows),
             final_identity=memory.identity))

    gene = Gene(5, 2, "declared-event-grid-v1", 1, 64, "signed-i32-observation")
    memory = Memory(gene, (Sample(10, (-(2**31), 2**31-1), digest(b"old10")),
                           Sample(9, (0, -1), digest(b"old9"))))
    c = raw.config_bytes(gene)
    s = raw.state_bytes(memory)
    x = raw.input_bytes(memory, 11, (17, -30000000), digest(b"new11"), expected_state=memory.identity)
    def change(data, offset, value, width=4):
        result = bytearray(data)
        struct.pack_into("<I" if width == 4 else "<Q", result, offset, value)
        return bytes(result)
    def flip(data, offset):
        result = bytearray(data)
        result[offset] ^= 1
        return bytes(result)
    def reject(name, *, config=c, query=x, state=s, status=10):
        add("reject-"+name, config, query, state, state, status,
            dict(reference="entire state must remain byte-identical on normal rejection"))

    for name, target, data in [
        ("config-short-header","c",c[:127]), ("config-short-tail","c",c[:-1]),
        ("config-extra-tail","c",c+b"\0"), ("input-short-header","x",x[:127]),
        ("input-short-tail","x",x[:-1]), ("input-extra-tail","x",x+b"\0"),
        ("state-short-header","s",s[:95]), ("state-short-tail","s",s[:-1]),
        ("state-extra-tail","s",s+b"\0")]:
        reject(name, **{{"c":"config","x":"query","s":"state"}[target]:data})
    for name, at, value in [
        ("config-magic",0,0),("config-version",4,2),("slots-low",8,1),("slots-high",8,34),
        ("channels-low",12,0),("channels-high",12,9),("N-mismatch",16,11),
        ("record-width",20,41),("declared-config-length",24,len(c)+1),
        ("declared-state-length",28,len(s)+1),("zero-step-n",96,0),("zero-step-d",100,0),
        ("declared-input-length",104,len(x)+1),("entry-count",108,11),("config-reserved",112,1),
        ("entry-destination",128,1),("entry-source",132,1),("entry-selector",136,0),
        ("entry-weight-zero",140,0),("entry-weight-two",140,2),
        ("state-entry-source",128+16*2+4,1),("state-entry-selector",128+16*2+8,1)]:
        reject(name, config=change(c,at,value))
    swapped = bytearray(c)
    swapped[128:144], swapped[144:160] = c[144:160], c[128:144]
    reject("entry-order", config=bytes(swapped))
    for name, at, value in [
        ("input-magic",0,0),("input-version",4,2),("input-channel",8,3),
        ("input-reserved-a",12,1),("input-reserved-b",28,1),
        ("input-reserved-c",40,1),("input-reserved-d",112,1)]:
        reject(name, query=change(x,at,value))
    for name, at, value in [
        ("state-magic",0,0),("state-version",4,2),("state-slots",8,6),
        ("state-channel",12,3),("state-count",16,6),("state-reserved",20,1)]:
        reject(name, state=change(s,at,value))
    for name, target, at in [
        ("config-gene","c",32),("config-clock","c",64),("input-gene","x",48),
        ("input-clock","x",80),("state-gene","s",32),("state-clock","s",64),
        ("unavailable-value","s",96+2*40),("unavailable-event","s",96+2*40+8)]:
        reject(name, **{{"c":"config","x":"query","s":"state"}[target]:flip({"c":c,"x":x,"s":s}[target],at)})
    reject("expected-count", query=change(x,24,1), status=13)
    reject("expected-cursor", query=change(x,32,9,8), status=13)
    reject("repeated-tick", query=change(x,16,10,8), status=13)
    reject("skipped-tick", query=change(x,16,12,8), status=13)
    reject("input-tick-outside-u63", query=change(x,16,2**63,8), status=13)
    for name, old in [("clock-exhausted",2**63-1),("state-tick-outside-u63",2**63),("negative-derived-oldest",0)]:
        state = change(s,24,old,8)
        query = change(change(x,32,old,8),16,min(old,2**63-1),8)
        reject(name, state=state, query=query, status=13)
    empty = Memory(gene)
    empty_state = change(raw.state_bytes(empty),24,1,8)
    empty_query = raw.input_bytes(empty,2,(0,0),digest(b"bad-empty"),expected_state=empty.identity)
    reject("empty-nonzero-cursor",state=empty_state,query=change(empty_query,32,1,8))

    positive = sum(call["status"] == 0 for call in calls)
    negative = len(calls)-positive
    manifest = dict(schema="hepta.authored-clock-memory-native-prepared.v1",
        source_only_no_native_executions=True,
        native_domain=dict(slots=[2,33],channels=[1,8],state_value="i32",tick="u63"),
        groups=group_summaries, positive_calls=positive, rejected_calls=negative,
        prepared_calls=len(calls), new_explicit_list_reference_transitions=positive,
        model_ingest_calls=0, gradient_steps=0, gpu_calls=0, natural_task_calls=0,
        build_admission_calls="separate; freeze exact adapter count before native execution",
        equality="full state buffer; input/config unchanged; exact return status",
        genes={name:dict(bytes=len(value.encode()),sha256=digest(value.encode()))
               for name,value in genes.items()}, calls=calls)
    for name, value in genes.items():
        (root/(name+".gene.json")).write_text(value)
    (root/"MANIFEST.json").write_bytes(canonical(manifest))
    file_manifest = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            file_manifest[str(path.relative_to(root))] = dict(bytes=len(data),sha256=digest(data))
    (root/"FILES.json").write_bytes(canonical(file_manifest))
    print(json.dumps(dict(status="prepared_no_native",calls=len(calls),positive=positive,
        rejects=negative,manifest_sha256=digest((root/"MANIFEST.json").read_bytes()),
        files=len(file_manifest),bytes=sum(row["bytes"] for row in file_manifest.values()))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    parser.add_argument("--native-source",required=True)
    args = parser.parse_args()
    main(args.output,args.native_source)

