"""Finite, self-contained candidate sets for a visible prefix and one schema field."""
from argument_lex import FROM,TO,PLACE,WHEN,HINT,named
from prefix import require

WIDTH = 64
LIMIT = 64
NEG = frozenset("no not never wrong don’t don't cannot instead different change".split())
DONT = frozenset("any whatever anything doesn't matter preference picky care".split())


def candidates(lines,f):
    """None sentinel means omit the field. The latest mention describes local context."""
    require(len(lines)>0 and len(lines)%2==1,"end at a user event")
    sites = {}
    base = dict.fromkeys(f.values)
    if f.default is not None and f.default!="dontcare":
        base[f.default] = None
    require(len(base)<LIMIT and None not in base,"value set")
    for k,line in enumerate(lines):
        for v in base:
            for hit in named(line,v):
                sites.setdefault(v,[]).append((k,hit))
        for hit in line.spans.get(f.kind,()):
            sites.setdefault(hit.value,[]).append((k,hit))
    def order(v):
        k,hit = sites[v][-1]
        return -k,-hit.lo,-hit.hi,v
    extra = sorted((v for v in sites if v not in base),key=order)
    values = (None,*sorted(base),*extra[:LIMIT-1-len(base)])
    return values,sites,max(0,len(extra)+1+len(base)-LIMIT)


def features(lines,f):
    values,sites,lost = candidates(lines,f)
    rows = bytearray()
    positions = [(history[-1][0],history[-1][1].lo) for history in sites.values()]
    early = min(positions,default=None)
    latest = max(positions,default=None)
    last = len(lines)-1
    now = set(lines[last].words)
    generic = not now.isdisjoint(DONT)
    negated = not now.isdisjoint(NEG)
    any_seen = bool(positions)
    pointed = not now.isdisjoint(f.cues)
    loc = not set(f.name.split("_")).isdisjoint({"city","origin","location","area","destination"})
    name = "name" in f.name
    for v in values:
        null = v is None
        enum = v in f.values
        default = f.default is not None and v==f.default
        h = sites.get(v)
        seen = bool(h)
        rows.extend((
            null,default,enum,f.optional,                                 # 0
            null and f.optional,null and any_seen,null and generic,null and pointed,
            f.kind=="open",f.kind=="clock",f.kind=="date",f.kind=="count",
            f.kind=="enum",f.side<0,f.side>0,loc,
            name,any_seen,seen,default and not any_seen,                   # 16
            v=="1",v=="True",v=="False",generic,
            negated,pointed,f.categorical,not seen and enum,
            default and seen,null and f.kind=="enum",null and f.kind=="open",null and f.kind=="date"))
        if not seen:
            rows.extend(bytes(31))
        else:
            k,t = h[-1]
            ws = lines[k].words
            pre = ws[t.lo-1] if t.lo else ""
            near = set(ws[max(0,t.lo-3):t.lo])
            after = set(ws[t.hi:t.hi+3])
            u = k%2==0
            start = not FROM.isdisjoint(near)
            end = not TO.isdisjoint(near)
            first,recent = (k,t.lo)==early,(k,t.lo)==latest
            aligned = (start and f.side<0) or (end and f.side>0)
            conflict = (start and f.side>0) or (end and f.side<0)
            rows.extend((
                u,k==last,k==last-1,k>=last-3,                            # 32
                len(h)>1,any(j%2==0 for j,_ in h),lines[k].question,t.lo==0,
                t.hi==len(ws),t.hi>t.lo+1,first,recent,
                start,end,aligned,conflict,                               # 44
                (first and f.side<0) or (recent and f.side>0),
                (first and f.side>0) or (recent and f.side<0),
                pre in PLACE,not HINT.isdisjoint(near),                   # 50
                pre in WHEN,not NEG.isdisjoint(near),not f.cues.isdisjoint(near|after),
                t.source in ("literal","absolute","marked","relative"),
                t.source=="following",t.source=="ambiguous_alt",t.source=="title",t.source=="tag",
                t.source=="piece",loc and pre in PLACE,not f.cues.isdisjoint(after)))  # 62
        rows.append(1)
    require(len(rows)==len(values)*WIDTH,"width")
    default = values.index(f.default) if f.default in values and f.default!="dontcare" else 0
    return values,rows,default,lost
