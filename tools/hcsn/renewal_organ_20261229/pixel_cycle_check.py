"""Exact finite checks and optional semantic checkpoints for pixel_cycle.
Run without Qt. The frozen arms keep their original 12-bit state.
"""
import json
from hashlib import sha256
from itertools import permutations, combinations, product
from pathlib import Path

import pixel_cycle as m
import hia_q38 as h

IDS=tuple(range(1,8))
INPUTS=tuple(range(-1,8))
SINK=470
PREFIXES=[w for k in range(4) for w in permutations(IDS,k)]
CYCLES=[w for w in permutations(IDS,4) if w[0]==min(w)]
TABLE=tuple(PREFIXES+CYCLES)
INDEX={w:i for i,w in enumerate(TABLE)}


def demand(ok,msg):
    if not ok:
        raise RuntimeError(msg)


def digits(s):
    return tuple((s>>(3*i))&7 for i in range(4))


def pack(z):
    """Semantic 9-bit streaming code. Only reachable raw states may enter."""
    if type(z) is not int or not 0<=z<=4095:
        raise ValueError('raw state range')
    q=digits(z)
    word=tuple(i for i in q if i)
    if q!=(0,)*(4-len(word))+word:
        raise ValueError('unreachable raw state')
    if len(set(word))!=len(word):
        return SINK
    if len(word)==4:
        start=word.index(min(word))
        word=word[start:]+word[:start]
    return INDEX[word]


def unpack(c):
    """Return a behaviorally equivalent canonical raw 12-bit register."""
    if type(c) is not int or not 0<=c<=SINK:
        raise ValueError('code range')
    if c==SINK:
        return 4095
    word=TABLE[c]
    return sum(k<<(3*i) for i,k in enumerate(word,4-len(word)))


def cycle_code(z):
    """8-bit terminal-cycle code with no invalid-state representation."""
    code=pack(z)
    if not len(PREFIXES)<=code<SINK:
        raise ValueError('no valid terminal cycle')
    return code-len(PREFIXES)


def from_cycle(code):
    if type(code) is not int or not 0<=code<len(CYCLES):
        raise ValueError('terminal code range')
    return unpack(code+len(PREFIXES))


def expected_next(z,k):
    if z==4095 or k<0 or (k>0 and (z&7)):
        return 4095
    return (z>>3)+(k<<9) if k else z


def expected_output(z,anchor):
    d=digits(z)
    if not all(d) or len(set(d))<4 or anchor not in d:
        return None
    return (d+d)[d.index(anchor)+1]


def reachable(trans):
    seen={0}
    todo=[0]
    while todo:
        for y in trans[todo.pop()]:
            if y not in seen:
                seen.add(y)
                todo.append(y)
    return sorted(seen)


def classify(ids,key):
    ids_map={}
    return {z:ids_map.setdefault(key(z),len(ids_map)) for z in ids}


def minimize(states,trans,outputs):
    cls=classify(states,lambda z:outputs[z])
    history=[len(set(cls.values()))]
    while True:
        new=classify(states,lambda z:(cls[z],tuple(cls[y] for y in trans[z])))
        history.append(len(set(new.values())))
        if cls==new:
            return new,history
        cls=new


def main():
    eng=h.CarryNative()
    asm=h.CarryAssembly()
    pin='50116eadf2a0523605dcf884f9ac6d91d36c641baea204e0d7e3359b43a58e71'
    demand(m.PIN==pin,'different hand-written coefficients')
    demand(m.Q==2**24 and m.S==2**38,'scale')
    patterns={tuple(map(int,w)):k for k,w in enumerate(m.WORDS,1)}
    demand(len(patterns)==7,'distinct words')
    accepted=0
    for bits in product((0,1),repeat=8):
        ans=m.recognize(eng,bits)
        demand(ans==patterns.get(bits,-1),'visual truth table')
        accepted+=int(ans>0)
        if ans>0 or not any(bits):
            demand(m.recognize(asm,bits)==ans,'interpreter agreement')
    diffs=[(sum(i!=j for i,j in zip(a,b)),patterns[a],patterns[b])
           for a,b in combinations(patterns,2)]
    dist=min(diffs)[0]
    conflicts=[(i,j) for d,i,j in diffs if d==dist]
    trans=[]
    out=[]
    for s in range(4096):
        row=tuple(m.update(eng,s,k) for k in INPUTS)
        response=tuple(m.successor(eng,s,cue) for cue in IDS)
        demand(row==tuple(expected_next(s,k) for k in INPUTS),'transition truth table')
        demand(response==tuple(expected_output(s,k) for k in IDS),'response truth table')
        trans.append(row)
        out.append(response)
    # Check every one of the 840 legal four-click inputs with blanks interleaved.
    queried=0
    for w in permutations(IDS,4):
        state=0
        for k in w:
            state=m.update(eng,state,k)
            demand(m.update(eng,state,0)==state,'hold failed')
        demand(digits(state)==w,'event order')
        canon=from_cycle(cycle_code(state))
        for cue in w:
            demand(out[canon][cue-1]==m.direct(list(w),cue),'final code response')
            queried+=1
    cross=0
    for w in ((1,5,7,3),(2,6,1,4),(7,6,5,4),(1,1,1,1)):
        state=0
        for k in (*w,0):
            trial=m.update(asm,state,k)
            demand(trial==expected_next(state,k),'transition interpreter')
            state=trial
            cross+=1
        for k in IDS:
            demand(m.successor(asm,state,k)==out[state][k-1],'output interpreter')
            cross+=1
    states=reachable(trans)
    cls,history=minimize(states,trans,out)
    demand(len(states)==2801 and len(set(cls.values()))==471,'reachability/minimality')
    demand(len(CYCLES)==210 and len(PREFIXES)==260,'codebook')
    for c in range(SINK+1):
        demand(pack(unpack(c))==c,'canonical round trip')
    # For all reachable states, every next input and every query are preserved.
    for z in states:
        canonical=unpack(pack(z))
        demand(out[z]==out[canonical],'checkpoint answer drift')
        demand(cls[z]==cls[canonical],'checkpoint equivalence drift')
        demand(tuple(map(pack,trans[z]))==tuple(map(pack,trans[canonical])),'checkpoint transition drift')
    pairs=0
    for w,v in combinations(CYCLES,2):
        mutual=set(w)&set(v)
        demand(mutual and any(w[(w.index(i)+1)%4]!=v[(v.index(i)+1)%4] for i in mutual),
               'cannot distinguish cycles with shared anchor')
        pairs+=1
    receipt=dict(source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                 weights=m.PIN,backend=eng.backend,backend_calls=eng.calls,
                 visual_cases=256,accepted_codes=accepted,min_hamming_distance=dist,
                 closest_pairs=conflicts,register_patterns=len(trans),update_checks=len(trans)*len(INPUTS),
                 response_checks=len(out)*len(IDS),valid_sequences=840,valid_queries=queried,
                 interpreter_visual_cases=8,interpreter_update_and_response_cases=cross,
                 reachable_states=len(states),refinement=history,closed_cycle_count=len(CYCLES),
                 shared_anchor_pair_witnesses=pairs,terminal_min_bits=(len(CYCLES)-1).bit_length(),
                 streaming_classes=history[-1],streaming_min_bits=(history[-1]-1).bit_length(),
                 equivalent_checkpoint_transitions=len(states)*len(INPUTS),
                 equivalent_checkpoint_query_cases=len(states)*len(IDS))
    print(json.dumps(receipt,indent=2,sort_keys=True))


if __name__=='__main__':
    main()
