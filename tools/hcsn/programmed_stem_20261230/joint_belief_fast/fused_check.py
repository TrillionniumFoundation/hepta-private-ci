"""Compare the fused dispatcher to stock HIA and exercise the cold fallback branch."""
from pathlib import Path
import json
import resource
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fused import Fused, Pipeline, reader
from equivalent import physical, same
from machines import Planned
from fastreader import Model, Alternate, Host
from fastkernel import ROOT, ref, np, check, sha, workspace, Kernel


class Wide:
    """Test adapter. Every valid score lies strictly inside this artificial band."""
    def __init__(self, unit):
        self.unit = unit

    def fn(self, *args):
        args = list(args)
        args[-3] = (1 << 63)-1
        return self.unit.fn(*args)


def main():
    packet = physical()
    receipts = json.loads((ROOT/"PLANS.json").read_bytes())
    previous = json.loads((ROOT/"EQUIV.json").read_bytes())
    rows = []
    with workspace() as ctx:
        pipeline = Pipeline(ctx)
        host = Host(ctx, ref.load())
        original = Model(host, Kernel(ctx, packet), packet)
        units = dict(scheduled=Planned(ctx, packet), bounded=Planned(ctx, packet, bounded=True),
                     translated=Alternate(ctx, packet))
        models = {}
        for k, unit in units.items():
            receipt = (previous["receipts"]["checked"] if k == "translated"
                       else receipts["receipts"][k])
            check(unit.receipt == receipt)
            models[k] = Model(host, unit, packet)
        for i, _, x in ref.panels():
            baseline = original(x)
            check(sha(baseline["score"].tobytes()) == previous["rows"][i]["protected"])
            y = x[:7]
            expected = ref.reference(ref.features(ref.load(), y), y, original.w)[0]
            for name, m in models.items():
                out = Fused(m, pipeline)(x)
                for k in baseline:
                    same(out[k], baseline[k], k)
                wide = Fused(m, Wide(pipeline))(y)
                check(wide["redirect"].all())
                same(wide["score"], expected, "forced F64")
                same(wide["fixed"], baseline["fixed"][:len(y)], "fixed")
            rows.append(dict(n=len(x), symbols=sha(x.tobytes()), scores=sha(baseline["score"].tobytes()),
                             forced_per_backend=len(y), mismatches=0))
            print(i, "matched", flush=True)
    rejected = 0
    for mode in models:
        with reader(packet, backend=mode) as call:
            same(call(y)["score"], baseline["score"][:len(y)], "public")
            for bad in (x[:1]*0, x[:0], x[0], x[:1, :-1], x[:1].astype(float)):
                try:
                    call(bad)
                except ValueError:
                    rejected += 1
        try:
            call(y)
        except ValueError:
            rejected += 1
    check(rejected == 18)
    payload = ref.encode(dict(pipeline=pipeline.receipt, rejected=rejected, rows=rows, backends=list(models)))
    path = ROOT/"FUSED.json"
    if sys.argv[1:] == ["--write"]:
        with path.open("xb") as fp:
            fp.write(payload)
    else:
        check(not sys.argv[1:] and path.read_bytes() == payload)
    print(path.name, len(payload), sha(payload), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    main()
