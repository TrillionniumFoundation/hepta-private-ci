"""Canonical typed table signatures, exchangeability and explicit dimension hypotheses."""
from collections import Counter
from rq_slots import columns,stem,words,NOISE
from sheet_split import canonical,check
from r2q_symmetry import map_query,permute
MEASURES=set("""point pt run goal win loss draw yard minute second hour area length distance height budget price revenue amount salary money income sales total capacity weight attendance population vote cost number count size score medal gold silver bronze game kilometre kilometer mile km m kg time match assist interception foul save td touchdown win seat year episode appearance start innings hit made possession penalty pass rush wicket""".split())
ORDINAL=set("""id code zip position rank place seed order round year day month date season week time no number num route milepost index track episode bib game age rank standing club player""".split())
IDENT=set("""name person title player country state candidate team city location event winner school driver athlete artist position year place film author rank singer date individual company club model id number""".split())
def column_info(table):
    # Every value is represented by its actual Python scalar type and JSON string.
    # No data dependent digest is exposed to lexical scoring.
    n=len(table['header'])
    out=[]
    for j in range(n):
        h=table['header'][j];t=table['types'][j]
        vals=sorted(canonical([type(r[j]).__name__,r[j]])for r in table['rows'])
        words_h=words(h)
        roots=set(map(stem,words_h))-NOISE
        key=(canonical(h),t,tuple(vals))
        out.append((key,roots,words_h,len(set(vals)),len(vals)))
    multi=Counter(q[0]for q in out)
    bad={j for j,r in enumerate(out)if multi[r[0]]>1}
    return out,bad

def precedence(header,text,classes,mode):
    key,roots,h,unique,total=header
    body,raw=classes
    entity=bool(roots&IDENT)
    ordinal=bool(roots&ORDINAL)
    measure=bool((roots-ORDINAL)&MEASURES)
    cue='when'in raw or 'date'in raw or 'year'in raw
    count='many'in raw or 'number'in raw or 'count'in raw
    score=0
    if mode=='role':
        score+=int(entity)*8+int(key[1]=='text')*3+int('name'in roots)*7
        score+=int(bool(total and unique==total))*2
        score+=int(cue and bool(roots&{'year','date','season'}))*12
        score+=int(bool(roots&body))*12
        score+=int(measure and len({'sum','total','combined','average'}&raw)>0)*18
        score+=int(ordinal and 'number'in raw)*2
        score+=int(count and bool(roots&{'year','season','player','name'}))*3
        score-=max(0,len(h)-1)
    return (-score,key)

def organize(table,info,text,mode='role'):
    cols,bad=info
    w=words(text);classes=(set(map(stem,w))-NOISE,set(w))
    order=tuple(sorted(range(len(cols)),key=lambda j:precedence(cols[j],text,classes,mode)))
    return order,bad

def schema(table,order):
    # Only for the lexical dictionary. Never execute on a reordered row association.
    import json
    data=permute(table,order)
    col=[sorted(v,key=lambda e:canonical([type(e).__name__,e]))for v in zip(*data['rows'])]
    data['rows']=list(zip(*col))
    return columns(data)

def back(pred,order,bad):
    if pred is None:return None
    used=[pred[0]]+[j for j,o,v in pred[2]]
    if any(order[j]in bad for j in used):return None
    return map_query(pred,order)
