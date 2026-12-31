"""High-precision replay policy for untrusted table content."""
from rq_slots import words,NOISE
FILL=set(('which is are were was for the that have has with has had a an of in to on by and from where when what who it did does as whose his name tell me show can you please find at be listed list do would give if there this having all').split())
def covers(w,tokens):
    """Dynamic programming. Cover by complete headers, full literals and grammatical fillers."""
    n=len(w);seen={0}
    for i in range(n):
        if i not in seen:continue
        if w[i]in FILL:seen.add(i+1)
        for v in tokens:
            if v and tuple(w[i:i+len(v)])==v:seen.add(i+len(v))
    return n in seen
def guards(data,q,reasons,heads):
    w,ty,events,positions,tokens,_,_=data
    if q is None:return {}
    j,a,conds=q
    select=heads[j];names=[heads[c]for c,o,v in conds]
    vals=[words(x)for c,o,x in conds]
    def has(h):return bool(h)and any(tuple(w[k:k+len(h)])==tuple(h) for k in range(len(w)))
    direct=not reasons and has(select) and bool(conds)
    labels=all(map(has,names))
    literals=all(map(has,vals))
    eq=all(o==0 for c,o,v in conds)
    raw=not a and eq and direct and literals
    exact=raw and labels
    full=raw and covers(w,[select]+names+vals)
    return dict(clear=direct,projection=raw,named=exact,grammar=full,tight=full and labels,
            text=raw and ty[j]=='text',text_named=exact and ty[j]=='text',
            text_tight=full and labels and ty[j]=='text')
