"""Expand only calls to the checked word helpers in the three fixed HIA workloads."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from fp_compile import entries, emit
from fp_unroll import expand
from prefix_build import program
from word_bootstrap import HERE, check, digest, pinned
from word_build import BOOT, substitute, word, probe

PLAN = "033744abe73ec2bc48e4718b427b327246b0ffa3"
BASE = "07468e55ff551691c8d7797f722e358b3261c67a067372a6880d427dd2314b9f"
CALL = re.compile(r'^  (\w+):u64 = call\(([\w,]+)\) \{"function":"(fp64_read|read_work|fp64_put)"\}$', re.M)


def inline(name, raw):
    source = raw.decode("ascii")
    methods = (("read_work",) if name == "sequence" else ())+("fp64_read", "fp64_put")
    tail = "".join(map(word, methods))
    check(source.endswith(tail) and "wordoff" not in source, "helpers")
    body = source[:-len(tail)]
    calls = Counter()

    def replace(match):
        dest, args, fn = match.groups()
        calls[fn] += 1
        buf, pos, *value = args.split(",")
        off = "wordoff"+str(sum(calls.values()))
        check(len(value) == int(fn == "fp64_put"), "arity")
        cast = f'  {off}:usize = int.cast({pos}) {{"mode":"wrap"}}\n'
        if not value:
            return cast+f"  {dest}:u64 = buffer.load64({buf},{off})"
        return (cast+f"  _ = buffer.store64({buf},{off},{value[0]})\n"
                +f'  {dest}:u64 = const() {{"value":0}}')

    result = CALL.sub(replace, body)
    check(set(calls) == set(methods) and all(fn not in result for fn in methods), "residual call")
    check(result.count("buffer.store64(") == calls["fp64_put"] and
          result.count("buffer.load64(") == calls["fp64_read"]+calls["read_work"], "expansion")
    return result.encode("ascii"), dict(calls)


def run(tool, seed, source, folder, previous, out):
    pinned(tool, seed)
    sys.path.insert(0, str(tool))
    receipt = folder/"word_receipt.json"
    base = previous/"word_images.json"
    check(digest(receipt) == BOOT and digest(base) == BASE, "prerequisites")
    info = json.loads(receipt.read_bytes())
    exe = folder/"compiler2"
    desc = json.loads(base.read_bytes())
    check(info["images"] == [digest(exe)]*3 and desc["image"] == digest(exe), "compiler")
    check(desc["script"] == digest(HERE/"word_build.py"), "transform")
    original, _ = entries(source)
    out.mkdir(mode=0o700)
    built, calls = {}, {}
    for k in ("arithmetic", "route", "sequence", "unaligned"):
        if k == "unaligned":
            code = raw = probe()
        else:
            raw = substitute(program() if k == "route" else expand(k, original[k]))
            code, calls[k] = inline(k, raw)
        item = desc["programs"][k]
        check(sha256(raw).hexdigest() == item["source"], "prior source")
        check(digest(previous/(k+"0")/"kernel.so") == item["image"], "prior image")
        print(k, calls.get(k), len(code), flush=True)
        a, b = [emit(exe, code, out/(k+str(i))) for i in range(2)]
        check(a == b and a["instructions"] == item["instructions"] and
              a["linker"] == item["linker"], "repeat or shape")
        check((a == item) == (k == "unaligned"), "variant")
        built[k] = a
    report = dict(plan=PLAN, compiler=digest(exe), parent=BASE, script=digest(Path(__file__)),
                  programs=built, sites=calls, production=False, settlement=False)
    (out/"inline_images.json").write_text(json.dumps(report, sort_keys=True, separators=(",", ":"))+"\n")
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    run(*(Path(a).resolve() for a in sys.argv[1:]))
