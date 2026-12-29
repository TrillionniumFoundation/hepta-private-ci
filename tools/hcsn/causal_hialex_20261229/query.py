"""Read exactly one raw 64-byte prefix and 1..320 common bytes from stdin. No execution."""
import argparse
import json
import sys
from hia import State,load,ARMS
from grammar import need


def ask(data,model,target=None):
    need(type(data) is bytes and 65<=len(data)<=384,'expected 65..384 raw bytes')
    state=State(data[:64],model)
    for ch in data[64:]:
        state.observe(ch)
    q=state.query()
    if target is None:
        p=q.distribution()[0]
        return dict(actions=0,authority='DENY_ALL',model=ARMS[0],
                    distribution=p.tolist(),top=int(p.argmax()))
    return dict(actions=0,authority='DENY_ALL',target=target,
                probabilities=dict(zip(ARMS,q.probability(target).tolist(),strict=True)))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--target',type=int,choices=range(256),metavar='0..255')
    args=ap.parse_args()
    raw=sys.stdin.buffer.read(385)
    if not 65<=len(raw)<=384:
        ap.error('expected 65..384 raw bytes, including the 64-byte prefix')
    print(json.dumps(ask(raw,load()[0],args.target),allow_nan=False))
