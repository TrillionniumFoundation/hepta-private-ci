"""Read historical blobs as data only. Never load, link, or execute an emitted object."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess

from hepta import hia_agent_assembly as assembly
from hepta import hia_program_native as native

HERE = Path(__file__).resolve().parent
COMPILER = "632c7a928a762b2de842fed56f4d658ad07ff675"
INDEX = HERE / "system_sources_index.json"
TARGET = "x86_64-unknown-linux-gnu"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def reason(exc):
    # Do not copy error messages or fragments of old sources into reports.
    if "requires between 1 and 128 admitted entrypoints" in str(exc):
        return "missing_or_excess_entries"
    tag = str(exc).split(":", 1)[0]
    return tag if tag.startswith("E_HIA_") and tag.replace("_", "").isalnum() else type(exc).__name__


def compile_hia(data):
    record = {"assembly_v1": data.lstrip().startswith(b"hia-asm.v1")}
    try:
        p = assembly.assemble_program(data)
    except Exception as err:
        return dict(record, parse_error=reason(err))
    record["core"] = p.sha256
    try:
        img = native.emit_program_machine(p, target=TARGET)
    except Exception as err:
        record["default_error"] = reason(err)
        if record["default_error"] != "missing_or_excess_entries":
            return record
        # A separate, explicit experimental export policy, not a reconstruction
        # of the original deployment contract. No native code is invoked.
        exports = tuple((f["name"], 1 << 20) for f in p.as_dict()["functions"]
                        if any(arg["type"] in ("mutbuf", "readbuf") for arg in f["params"]))
        if not exports:
            return record
        record["test_exports"] = len(exports)
        try:
            img = native.emit_program_machine(p, target=TARGET, foreign_buffer_exports=exports)
        except Exception as exc:
            return dict(record, export_error=reason(exc))
    return dict(record, object=img.sha256, compiler=img.implementation_sha256)


def resolve_fragments(inputs):
    """Replay only the source assembly and export rules, preserving initial failures."""
    continuous = "c24ac38c4a5bffea44957c663b85d0d40df9bb6b"
    transition = "ba1a009aa6241e8b66e84274f9ca5bb28d2323c7"
    closure = "6644726f48163cc49ebfb03c1ae8c57620cfc6b5"
    editor = inputs["ea0aeed3478c2496b614e60bf8a5d8a7dac25a37"]
    q48 = inputs["c1f0aca788f5140f22f6f07f1c6e066e88f7a132"]
    header, body = inputs[continuous].split(b"\n", 1)
    add = editor[editor.index(b"fn add32("):editor.index(b"fn binary32_edit(")]
    names = ("q48_round", "q48_aggregate", "q48_compile", "q48_advance", "q24_output")
    recipes = {
        continuous: (header+b"\n"+add+body, (("continuous", 1 << 20),)),
        transition: (q48+inputs[transition], tuple((k, 8192) for k in names)),
        closure: (inputs[closure], (("sparse_closure", 1 << 20),)),
    }
    result = {}
    for oid, (src, exports) in recipes.items():
        p = assembly.assemble_program(src)
        img = native.emit_program_machine(p, target=TARGET, foreign_buffer_exports=exports)
        result[oid] = dict(combined_sha256=digest(src), core=p.sha256, exports=exports,
                           object=img.sha256, compiler=img.implementation_sha256)
    require(result[closure]["object"] ==
            "f545106fc33e76fb5e93c208afddc1a701c74962a25d343a5a7808d66f75244e",
            "historical sparse_closure object")
    return result


def audit(cache=None, checkout=None):
    index = json.loads(INDEX.read_text())
    tips = set(json.loads((HERE / "results/tip_audit.json").read_text())["heads"])
    extensions, hia, lines, sizes = Counter(), {}, Counter(), Counter()
    exact, inputs = [], {}
    for oid, refs in sorted(index.items()):
        require(len(oid) == 40 and all(c in "abcdef0123456789" for c in oid), "invalid Git ID")
        require(all(tip in tips and 1 <= n <= len(tips) for _, tip, n in refs), oid)
        (ext,) = {Path(path).suffix for path, _, _ in refs}
        if checkout is not None:
            data = subprocess.check_output(["git", "-C", str(checkout), "cat-file", "blob", oid])
        else:
            data = (cache / oid).read_bytes()
        require(sha1(b"blob %d\0" % len(data) + data).hexdigest() == oid, oid)
        extensions[ext] += 1
        lines[ext] += len(data.splitlines())
        sizes[ext] += len(data)
        if ext in (".hepta", ".hiaasm", ".hia"):
            inputs[oid] = data
            hia[oid] = compile_hia(data)
            if data == (HERE / "hia_q38.hepta").read_bytes():
                exact.append(oid)
    resolved = resolve_fragments(inputs)
    require(set(resolved) == {k for k,v in hia.items() if "object" not in v}, "unresolved")
    return dict(resolved=resolved, compiler_checkout=COMPILER, target=TARGET, index_sha256=digest(INDEX.read_bytes()),
                script_sha256=digest(Path(__file__).read_bytes()), counts=extensions, lines=lines,
                sizes=sizes, path_objects=sum(map(len, index.values())), unique=len(index), hia=hia,
                exact_q38=exact, parsed=sum("core" in v for v in hia.values()),
                default_objects=sum("object" in v and not v.get("test_exports") for v in hia.values()),
                test_objects=sum("object" in v and bool(v.get("test_exports")) for v in hia.values()),
                compile_only=True, production_admission=False)


if __name__ == "__main__":
    parser = ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cache", type=Path)
    mode.add_argument("--checkout", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.cache, args.checkout)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print({k:result[k] for k in ("unique", "path_objects", "parsed", "default_objects", "test_objects", "exact_q38")})
