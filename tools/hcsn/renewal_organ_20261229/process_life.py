"""Separate existence and location commitments, with a causal alternative.
The readout program sees only HCSN cells, lexical observations and locations.
"""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_guarded import *
from process_field import aliases,stems,tokens
# Explicit births and later references are separate evidence from old whereabouts.
EXIST=('current','mentioned','again','recent','old_end','future_birth','repeat',
       'stable_subject','pre_source','anaphor','terminal','one')
PLACE=('direct','agrees','confirmed','recent','mentions','unique_agent','prior_place',
       'displaced','in_sentence','typed','adjacent','one')
E=(20,4,6,2,-18,-8,4,6,12,6,-2,-9)
L=(14,6,10,2,2,2,2,-12,6,2,2,-9)
def frozen(v,names):
    j=json.loads(freeze(v))
    j['names']=names
    return encode(j)
def tables():
    result=[];notes=[]
    for weights,names in ((E,EXIST),(L,PLACE)):
        raw=frozen(weights,names)
        group=[]
        for d in (24,30,38):
            a,n=compile_gate(raw,d)
            require(n['margin']>.9)
            group.append(n)
        require(len({x['sha']for x in group})==1)
        result.append(a);notes.append(dict(bank=digest(raw),checks=group))
    return result,notes
def key(*bits):
    require(len(bits)==11)
    return 2048+sum(int(bool(x))<<i for i,x in enumerate(bits))
MISSING=('-','?')
def literal(s):
    return ' '.join(stems(tokens(s)))
def contains(s,v):
    return v not in MISSING and ' '+literal(v)+' ' in ' '+s+' '
def gridlife(parser,row,out,heads,retro=True,donor='window',force=None):
    require(set(row)=={'sentence_texts','participants'})
    lines=tuple(row['sentence_texts'])
    seqs=[(None,*parser.extract(lines,x))for x in row['participants']]
    own=[sum(bool(z and not z[0]) for z in cut)for cut in zip(*seqs)]
    words=['',*map(literal,lines)]
    ve,vl=heads
    base=out['policy' if retro else 'online']
    raw=out['selfedit' if retro else 'causal']
    result=[]
    for i,S in enumerate(seqs):
        hits=[t for t,z in enumerate(S)if z and not z[0]]
        y=[]
        for t,item in enumerate(S):
            cur=bool(item and not item[0])
            proxy=bool(item and item[0])
            past=[j for j in hits if j<=t]
            future=[j for j in hits if j>t] if retro else []
            a=past[-1] if past else -999
            b=future[0] if future else 999
            old=S[a] if past else None
            nxt=S[b] if future else None
            end=bool(old and (old[3]or old[4]))
            born=bool(nxt and nxt[6])
            q=raw[i][t]
            pred=base[i][t]
            stable=bool(past and (past[0]<=1 and not S[past[0]][6]))
            source=bool(nxt and (nxt[5] or nxt[7]) and not born)
            e=key(cur,past,future,t-a<=2,end,born,len(past)>1,stable,source,proxy,
                  retro and not future)
            live=ve[e]>0
            if force=='live':live=bool(past and not end)
            if force=='seed':live=pred!='-'
            if not live:
                y.append('-');continue
            # On first mention use an explicit place in preference to any residual.
            linked=out[donor][i][t] if donor else '?'
            if linked in MISSING or pred not in MISSING:linked='?'
            v=pred if pred not in MISSING else (linked if linked!='?'else q)
            if v in MISSING:
                y.append('?');continue
            grounded=bool(cur and item[1]==v)
            confirm=bool(nxt and v in (nxt[1],nxt[5]))
            before=bool(past and old[1]==v)
            moving=bool(old and old[7]and not old[1]and not cur and not proxy)
            visible=contains(words[t],v)
            l=key(grounded,linked==q==v,confirm,t-a<=2,cur or proxy,
                  own[t]==1,before,moving,visible,pred==v,b-t<=2)
            place=vl[l]>0
            if force=='raw':place=True
            if force=='none':place=False
            y.append(v if place else '?')
        result.append(y)
    return result
