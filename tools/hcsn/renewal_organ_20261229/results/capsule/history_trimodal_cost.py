"""Counts for two-layer frozen decoders. These are arithmetic counts, not timings."""
import argparse, hashlib, json, math, pathlib

ROOT = pathlib.Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("verification")


def costs(arm,d):
    T, V, emitted = 50,90,17
    dense = arm.startswith("sdpa")
    common = (2*V+T)*d+V
    if dense:
        params = common + 2*(8*d*d+11*d)
        linear = 2*T*8*d*d
        pairs = 2*2*(T*(T+1)//2)*d
        state = 2*2*T*d
    else:
        params = common + 2*(d*d + (4 if arm=="lif" else 3)*d)
        linear = 2*T*d*d
        pairs = 0
        state = 2*d
    table = 2049*3 if arm in ("financial","smooth") else 0
    return dict(d=d, parameters=params, used_table_elements=table, persistent_state_scalars=state,
                projection_MACs=linear,causal_pair_MACs=pairs,readout_MACs=emitted*V*d,
                state_bytes_fp32=4*state)


def compute():
    b=(ROOT/"history_trimodal.json").read_bytes()
    check(hashlib.sha256(b).hexdigest()=="6455dc798f4d5bce5799a55599f0ebe0de05449021bdec29a8fba5078db03d31")
    r=json.loads(b)
    out={}
    for model in r["rows"]:
        arm=model["model"].split("-")[0]
        shape=costs(arm,model["width"])
        check(shape["parameters"]==model["parameters"])
        check(arm not in out or out[arm]==shape)
        out[arm]=shape
    check(len(out)==5)
    h,d=out["financial"],out["sdpa_matched"]
    diff=d["persistent_state_scalars"]-h["persistent_state_scalars"]
    crossing={}
    for copies in (1,2):
        gap=h["parameters"]+copies*h["used_table_elements"]-d["parameters"]
        batch=gap//diff+1
        check(gap-(batch-1)*diff>=0 and gap-batch*diff<0)
        crossing[str(copies)] = dict(batch=batch, extra_static_elements=gap,
                                    difference_at_batch_one=gap-diff)
    gain=r["gain"]
    check(0<gain<1)
    amplitude=max(abs(.15-math.log(1.12)+math.log1p(s*gain)) for s in (-1,1))
    maximum=.9+.85*amplitude
    rate=6/(1+math.sqrt(1-gain**2))
    # Synthetic scalar verification of a hold-input, single-layer derivative bound.
    for j in range(-500,501):
        u=j/500
        check(3*(1-u*u)/(1+gain*u)<=rate+1e-12)
    return dict(shape=out, fp32_batch_crossing_at_50=crossing,
                conditional_recurrent_bounds=dict(memory_factor=.995,after_50=.995**50,
                                                  drive=maximum,wire_state_derivative=rate))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    report=compute()
    if args.check:
        check(json.loads(pathlib.Path(__file__).with_suffix(".json").read_bytes())==report)
    print(json.dumps(report,sort_keys=True,separators=(",",":")))
