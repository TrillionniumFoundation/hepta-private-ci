"""Visible clauses -> original step field -> signed predicate or route decoder."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bridge import L,F,need
from routes import V,DIR,Graph,ref_read,reference,Domain

# Do not store benchmark-specific direction lookup. Reuse the original lexicon.
NAME=r'(?:(?:(?:blue|pink|red|yellow) )?(?:triangle|rectangle|square|sphere)|bathroom|bedroom|kitchen|hallway|garden|office)'
PRED=r'(?:above|below|to the (?:left|right) of|(?:north|south|east|west) of)'
REL=re.compile(r'the ('+NAME+r') is ('+PRED+r') the ('+NAME+r')\.')
SIDE=re.compile(r'is the ('+NAME+r') ('+PRED+r') the ('+NAME+r')\?')
PATH=re.compile(r'how do you go from the ('+NAME+r') to the ('+NAME+r')\?')
ARMS=('wired_label','pure_axis','xy','yx','one_edge','no_inverse','full','direct','last')
LABEL=('above','right','below','left')


def clean(s):
    if not isinstance(s,str) or not 1<=len(s)<=512:
        raise Domain('bounds')
    return ' '.join(s.lower().strip().split())


def bind(story,q):
    """Only replace noun phrases by local aliases. Preserve predicate token order."""
    names={}
    def code(w,new):
        if w not in names:
            if not new:
                raise Domain('query_entity')
            if len(names)>=7:
                raise Domain('domain')
            names[w]=chr(65+len(names))
        return names[w]
    if not 1<=len(story)<=16:raise Domain('domain')
    rows=[]
    for phrase in story:
        m=REL.fullmatch(clean(phrase))
        if not m:raise Domain('statement')
        a,b=code(m[1],True),code(m[3],True)
        clause=L.clause(a+' is '+m[2]+' '+b+'.')
        if clause is None:raise Domain('alias')
        rows.append(clause)
    question=clean(q)
    if m:=SIDE.fullmatch(question):
        a,b=code(m[1],False),code(m[3],False)
        possible={L.AXIS[v] for v in m[2].split() if v in L.AXIS}
        if len(possible)!=1:raise Domain('predicate')
        d=V.index(next(iter(possible)))
        t,s=L.query('is '+a+' '+m[2]+' '+b+'?')
    elif m:=PATH.fullmatch(question):
        a,b=code(m[1],False),code(m[2],False)
        s,t=L.query('from '+a+' to '+b+'?')
        d=None
    else:
        raise Domain('question')
    if s==t:
        raise Domain('query_entity')
    return len(names),rows,s,t,d


def convert(rows,roles):
    coords=[]
    edges=[]
    for p in rows:
        z=L.translate(p,roles)
        if z is None or z[2:] not in V:
            raise Domain('translation')
        coords.append(z)
        # Field(u,v) is position(u)-position(v), so motion is v -> u.
        edges.append((z[1],V.index(z[2:]),z[0]))
    return coords,edges


def xy(z,reverse=False):
    x,y=z
    xs=('e' if x>=0 else 'w')*abs(x)
    ys=('n' if y>=0 else 's')*abs(y)
    return ','.join(ys+xs if reverse else xs+ys)


def test(z,d):
    return 'yes' if z[0]*V[d][0]+z[1]*V[d][1]>0 else 'no'


def caught(f,*args):
    try:return f(*args),'ok'
    except Domain as e:return None,str(e)


def one(story,q,roles):
    try:
        n,rows,s,t,d=bind(story,q)
        coords,edges=convert(rows,roles['hia48'])
        lastcoords,lastedges=convert(rows,roles['last'])
        field=F.compile_field(coords)
        z=field.offset(t,s)
        if type(z)!=tuple:raise Domain(z)
    except Domain as exc:
        return {name:(None,str(exc)) for name in ARMS},None
    native=field.predict((t,s))
    results={'wired_label':(native,'ok')}
    base=F.direct(coords,(t,s))
    need(base==z,'independent offset')
    lastz=F.compile_field(lastcoords).offset(t,s)
    if d is not None:
        def simple(es):
            out=F.direct(es,(t,s))
            return (test(out,d),'ok') if type(out)==tuple else (None,out)
        results.update(pure_axis=('yes' if native==LABEL[d] else 'no','ok'),
            xy=(test(z,d),'ok'),yx=(test(z,d),'ok'),
            one_edge=simple([e for e in coords if set(e[:2])=={s,t}]),
            no_inverse=(None,'not_applicable'),
            full=(test(z,d),'ok'),direct=(test(base,d),'ok'),
            last=(test(lastz,d),'ok') if type(lastz)==tuple else (None,lastz))
    else:
        graph=Graph.make(n,edges)
        results.update(pure_axis=(None,'not_applicable'),
           xy=(xy(z),'ok'),yx=(xy(z,True),'ok'),
           one_edge=caught(graph.shortest,s,t,False,True),
           no_inverse=caught(graph.shortest,s,t,True,False),
           full=caught(graph.shortest,s,t),
           direct=caught(ref_read,n,edges,s,t),last=caught(Graph.make(n,lastedges).shortest,s,t))
    metadata=(n,edges,s,t,d,z,native,tuple(p[2] for p in rows))
    return results,metadata
