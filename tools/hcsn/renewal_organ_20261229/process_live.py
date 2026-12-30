"""Two independently writable gates with explicit source and polarity evidence."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_life import *
# old_end vetoes positives. A new birth cannot by itself imply prior existence.
LIVE=(18,6,6,2,-52,-4,2,0,10,8,0,-11)
LOC=(16,6,12,2,2,0,6,-64,6,12,2,-9)
# Same codebook as the first revision. x4 is scoped to affirmative removal,
# y7 is set for loss of a known location through ungrounded movement.
def updated():
    result=[];evidence=[]
    for w,names in ((LIVE,EXIST),(LOC,PLACE)):
        raw=frozen(w,names)
        group=[]
        for d in (24,30,38):
            a,r=compile_gate(raw,d)
            require(r['margin']>.9)
            group.append(r)
        direct=np.array([score(w,k)for k in range(4096)])
        require(len({x['sha']for x in group})==1 and np.array_equal(a,direct))
        result.append(a);evidence.append(dict(bank=digest(raw),checks=group))
    return result,evidence
NEGATE=re.compile(r"\b(?:not|never|doesn't|don't|didn't|isn't|won't)\s+(?:be\s+|get\s+|yet\s+|fully\s+|completely\s+)?(?:disappear|vanish|destroy|remove|consume|transform|convert|turn|evaporate|decay|melt|freeze|dissolve|burn|move|go|leave|travel)\w*\b")
def polarity(s,noun,proxy):
    if proxy:return bool(NEGATE.search(s))
    # Require the subject in the same short left context as the negated predicate.
    for m in NEGATE.finditer(s):
        clause=re.split(r'[.;,:]|\b(?:and|but|while)\b',s[:m.start()])[-1]
        ctx=stems(tokens(clause)[-6:])
        if any(ctx[j:j+len(a)]==a for j in range(len(ctx)) for a in aliases(noun)):
            return True
    return False
def resolve(parser,row,out,heads,retro=True,donor='window',mode='both'):
    require(set(row)=={'sentence_texts','participants'} and (retro or not donor))
    lines=tuple(row['sentence_texts'])
    seqs=[(None,*parser.extract(lines,x))for x in row['participants']]
    own=[sum(bool(z and not z[0]) for z in cut)for cut in zip(*seqs)]
    words=['',*map(literal,lines)]
    ve,vl=heads
    base=out['policy' if retro else 'guarded']
    raw=out['selfedit' if retro else 'causal']
    result=[]
    for i,S in enumerate(seqs):
        hits=[t for t,z in enumerate(S)if z and not z[0]]
        y=[]
        gone=False
        stale=False
        for t,item in enumerate(S):
            cur=bool(item and not item[0])
            proxy=bool(item and item[0])
            past=[j for j in hits if j<=t]
            future=[j for j in hits if j>t] if retro else []
            a=past[-1] if past else -999
            b=future[0] if future else 999
            old=S[a] if past else None
            nxt=S[b] if future else None
            negated=bool(item and polarity(lines[t-1].casefold(),row['participants'][i],proxy))
            if cur:gone=False
            if item and not negated:
                if item[3] or item[4]:gone=True
                if gone or item[7]:stale=True
                if not gone and item[1] and not(item[7]and item[1]==item[5]):stale=False
            born=bool(nxt and nxt[6])
            q=raw[i][t]
            pred=base[i][t]
            stable=bool(past and (past[0]<=1 and not S[past[0]][6]))
            source=bool(nxt and (nxt[5] or nxt[7]) and not born)
            e=key(cur,past,future,t-a<=2,gone,born,len(past)>1,stable,source,proxy,
                  retro and not future)
            live=ve[e]>0
            if mode=='fixed':live=pred!='-'
            if not live:
                y.append('-');continue
            linked=out[donor][i][t] if donor else '?'
            if linked in MISSING or pred not in MISSING:linked='?'
            v=pred if pred not in MISSING else (linked if linked!='?'else q)
            if negated and y and y[-1] not in MISSING:v=y[-1]
            if v in MISSING:
                y.append('?');continue
            grounded=bool(item and item[1]==v and not negated)
            confirm=bool(nxt and v in (nxt[1],nxt[5]))
            before=bool((past and old[1]==v)or(negated and y and v==y[-1]))
            visible=contains(words[t],v)
            l=key(grounded,linked==q==v,confirm,t-a<=2,cur or proxy,
                  own[t]==1,before,stale,visible,pred==v,b-t<=2)
            place=vl[l]>0
            if mode=='prior':place=pred not in MISSING;v=pred
            if mode=='lax':place=True
            y.append(v if place else '?')
        result.append(y)
    return result
