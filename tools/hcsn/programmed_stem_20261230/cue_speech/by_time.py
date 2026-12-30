"""Show one recorded time and independently replay its known and blind word predictions."""
import json
import re
import sys
from hashlib import sha256
from check import HERE, C, panel, settings, summarize, joined, require, HEADS, CUTS, MODES, segments


def outcome(clock,condition=0):
    if not re.fullmatch(r'[0-2][0-9]:[0-5][0-9]',clock) or condition not in range(len(settings())):
        raise ValueError('expected HH:MM and condition index')
    digits=tuple(map(int,clock.replace(':','')))
    _,complete,small=panel()
    choices=small if condition else complete
    if digits not in choices:
        raise ValueError('time absent from this panel')
    index=choices.index(digits)
    receipt=json.loads((HERE/'RESULTS.json').read_bytes())
    for name,pin in receipt['source_sha256'].items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==pin)
    row=receipt['cases'][condition]
    k,_,_=C.verify()
    result={}
    for edited,name in enumerate(MODES):
        track=joined(digits,bool(edited),*settings()[condition],99002+condition*10000+index)
        predictions,_=summarize([track],k['full']['voice']['fingerprint'])
        cuts={}
        for j,kind in enumerate(CUTS):
            readings={}
            for h,head in enumerate(HEADS):
                mask=bytes.fromhex(row['correct_mask'][head][2*edited+j])
                correct=bool(mask[index//8] & (1<<(index%8)))
                symbols=predictions[0,j,:,h].tolist()
                require(correct==(tuple(symbols)==digits))
                readings[head]=dict(read=symbols,correct=correct)
            cuts[kind]=dict(readers=readings,
                sample_intervals=track.spans if not j else segments(track.pcm))
        result[name]=cuts
    return dict(clock=clock,condition=condition,setting=row['setting'],index=index,
                signals=result,authority='DENY_ALL')


if __name__=='__main__':
    if not 2<=len(sys.argv)<=3:
        raise SystemExit('by_time.py HH:MM [condition]')
    print(json.dumps(outcome(sys.argv[1],int(sys.argv[2]) if len(sys.argv)==3 else 0),sort_keys=True))
