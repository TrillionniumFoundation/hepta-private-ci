"""Separate finite proof checks for side information; no UI, no labels beyond 1..127."""
import json
from collections import Counter

MAX=127
VALUES=range(1,MAX+1)

def check(b):
    if not b:raise ValueError("source bound")

def decode(y,bits,offsets,code):
    candidates=[y-e for e in offsets if 1<=y-e<=MAX and code(y-e)==bits]
    return candidates[0] if len(candidates)==1 else None

def short_words():
    settings={"plus_only":((0,3),lambda n:n%2),
              "plus_or_minus":((-3,0,3),lambda n:(n//3)%3),
              "up_to_three":(range(-3,4),lambda n:n%7)}
    data={}
    for label,(offsets,code) in settings.items():
        results={}
        for error in range(-6,7):
            c=Counter(valid=0,ok=0,wrong=0,refused=0)
            for n in VALUES:
                y=n+error
                if y not in VALUES:continue
                c["valid"]+=1
                x=decode(y,code(n),offsets,code)
                c["ok" if x==n else "wrong" if x is not None else "refused"]+=1
                if error in offsets:check(x==n)
            results[error]=c
        data[label]=results
    return data

def verify():
    trials=[]
    # All bounds, not just the perturbations selected for the Android program.
    for d in range(127):
        c=min(MAX,1+d)
        r=min(MAX,1+2*d)
        # A necessary clique: for detection, all numbers in one contiguous d+1 block
        # can be confused directly. For reconstruction, a common observation can
        # have up to 2d+1 different sources.
        check(len({n%c for n in range(1,c+1)})==c)
        max_candidates=0
        for y in VALUES:
            candidates=range(max(1,y-d),min(MAX,y+d)+1)
            max_candidates=max(max_candidates,len(candidates))
            check(len({n%r for n in candidates})==len(candidates))
            check([n for n in candidates if n%c==y%c]==[y])
        check(max_candidates==r)
        if d in (0,1,2,3,4,6,7,15,63,126):
            trials.append(dict(d=d,detection_symbols=c,correction_symbols=r,
                               detection_bits=(c-1).bit_length(),correction_bits=(r-1).bit_length()))
    escapes={b:sum(y!=x and x%(1<<b)==y%(1<<b) for x in VALUES for y in VALUES)
             for b in (0,1,2,3,7)}
    check(escapes[7]==0)
    return dict(all_integer_bounds=127,values=MAX,wrong_pairs=MAX*(MAX-1),
                undetected_by_mod_bits=escapes,examples=trials,decoders=short_words())

if __name__=="__main__":print(json.dumps(verify(),sort_keys=True,indent=2))
