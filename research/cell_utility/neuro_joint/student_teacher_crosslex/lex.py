"""Transparent dictionary codecs and unlabelled context filtering. No activity logs or user calls."""
from collections import defaultdict
from itertools import permutations
from math import gcd

VOCAB=("cancel","return","all","both")
KNOWN=("release","finish","every","duo")
NEW=("withdraw","surrender","each","pair")
ROLES=(1,2,4,4)
ALL=tuple(permutations(range(4)))
FULL=(1<<24)-1
COUNT=(0,1,2,4,8,16,32)


def check(v):
    if not v:
        raise ValueError("bad lexicon record")


def pack(aliases,v,compact=False):
    # Each source word names an original role or is absent. Compact uses a fixed destination order.
    check(len(aliases)==4==len(v) and len(set(aliases))==4)
    rows=[(a,b) for a,b in zip(aliases,v,strict=True) if b is not None]
    check(len({j for _,j in rows})==len(rows))
    rows.sort(key=lambda t:t[1])
    bits=sum(1<<i for _,i in rows)
    out=bytearray(b"LX"+bytes([int(compact),bits]))
    for word,role in rows:
        check(0<=role<4 and word.isalpha() and word.isascii() and len(word)<=255)
        out.append(len(word))
        out.extend(word.encode())
        if not compact:
            out.append(role)
    return bytes(out)


def resolve(raw):
    check(raw[:2]==b"LX" and raw[2]<2 and raw[3]<16)
    pairs={}
    i=4
    for j in range(4):
        if raw[3]>>j&1:
            length=raw[i]
            i+=1
            word=raw[i:i+length].decode("ascii")
            i+=length
            check(length and len(word)==length and word.isalpha() and word not in pairs)
            if not raw[2]:
                check(raw[i]==j)
                i+=1
            pairs[word]=VOCAB[j]
    check(i==len(raw))
    return pairs


def translate(text,dictionary):
    return " ".join(dictionary.get(word,word) for word in text.split())


def slots(text,lexicon):
    # The nearest non-role word on each side and the observed position. No template number.
    row=text.split()
    for i,token in enumerate(row):
        if token in lexicon:
            left=next((q for q in row[:i][::-1] if q not in lexicon),"^")
            right=next((q for q in row[i+1:] if q not in lexicon),"$")
            yield lexicon.index(token),(i,left,right)


def training(phrases):
    choices=defaultdict(set)
    by_slot=defaultdict(set)
    for phrase in phrases:
        for role,key in slots(phrase,VOCAB):
            choices[key].add(role)
            by_slot[key[0]].add(ROLES[role])
    # Infer which position represents a quantity from canonical source templates alone.
    positions={k for k,v in by_slot.items() if v=={4}}
    check(positions=={1} and by_slot[0]=={1,2})
    return choices,positions


def mask(text,allowed):
    clues=tuple(slots(text,NEW))
    match=0
    for i,possible in enumerate(ALL):
        if all(possible[a] in allowed[k] for a,k in clues):
            match|=1<<i
    check(match)
    return match


def observations(phrases,allowed,truth):
    # The true permutation generates the input. Only words and allowed contexts reach mask().
    simulated={VOCAB[j]:NEW[i] for i,j in enumerate(truth)}
    distribution=defaultdict(int)
    for text,n in phrases.items():
        visible=translate(text,simulated)
        candidates=mask(visible,allowed)
        check(candidates&(1<<ALL.index(truth)))
        distribution[candidates]+=n
    scale=gcd(*distribution.values())
    return {k:v//scale for k,v in distribution.items()}


def stages(law):
    states={FULL:1}
    for n in range(max(COUNT)+1):
        if n in COUNT:
            check(sum(states.values())==sum(law.values())**n)
            yield n,states
        updated=defaultdict(int)
        for prior,z in states.items():
            for feasible,volume in law.items():
                key=prior&feasible
                check(key!=0)
                updated[key]+=z*volume
        states=updated


def infer(candidates):
    # Only unanimous functional meanings can be safely registered.
    allowed=[v for i,v in enumerate(ALL) if candidates&(1<<i)]
    result=[]
    for col in zip(*allowed,strict=True):
        hypothesis=set(ROLES[j] for j in col)
        result.append(next(iter(hypothesis)) if len(hypothesis)==1 else 0)
    return tuple(result)


def transmitted(known):
    assigned=[]
    count=0
    for role in known:
        if role==4:
            assigned.append(2+count)
            count+=1
        else:
            assigned.append((0,1).index(role-1) if role else None)
    data=pack(NEW,assigned,True)
    recovered=resolve(data)
    check(all((ROLES[VOCAB.index(recovered[q])] if q in recovered else 0)==r
              for q,r in zip(NEW,known,strict=True)))
    return data


def apply(pattern,directions):
    check(len(directions)==4)
    flags=0
    for j,b in enumerate(directions):
        if (pattern>>j)&1:
            flags|=b
    return flags
