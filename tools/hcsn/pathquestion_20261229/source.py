"""Only the independent fact graph, first entity and ordered predicates reach the compiler."""
from collections import defaultdict,Counter
from hashlib import sha1,sha256
from pathlib import Path
import json
from ..multihop_20261229.facts import check,CAPACITY
from ..fact_feedback_20261229.source import bind

REPORT=Path(__file__).resolve().parents[3]/'research/hcsn_pathquestion_20261229'
PAIR={'PQ-2H':'2H-kb','PQ-3H':'3H-kb','PQL-2H':'PQL2-KB','PQL-3H':'PQL3-KB'}
OOV=2**32-2
UNKNOWN=65533


def pinned(source,name):
    name=name+'.txt'
    data=(Path(source)/name).read_bytes()
    pins=json.loads((REPORT/'SOURCES.json').read_bytes())
    row=next(x for x in pins['files'] if x['path']=='PathQuestion/'+name)
    check(row['size']==len(data) and row['sha']==sha1(f'blob {len(data)}\0'.encode()+data).hexdigest(),name)
    return data.decode('utf-8').splitlines()


def bucket(*parts):
    check(all('\0' not in s for s in parts),'domain delimiter')
    h=sha256('\0'.join(parts).encode('utf8')).digest()
    return int.from_bytes(h[:8],'big')


def inventory(triples):
    graph=defaultdict(set)
    entities=set()
    relations=set()
    for raw in triples:
        s,p,o=[k.strip() for k in raw.split('\t')]
        check(s and p and o,'invalid triple')
        graph[s,p].add(o)
        entities.update((s,o))
        relations.add(p)
    sym={s:j+1 for j,s in enumerate(sorted(entities))}
    rel={p:j+1 for j,p in enumerate(sorted(relations))}
    check(len(sym)<OOV and len(rel)<UNKNOWN,'vocabulary')
    function={}
    ambiguous=set()
    eligible=[]
    for (s,p),objects in graph.items():
        key=(sym[s],rel[p])
        if len(objects)!=1:
            ambiguous.add(key)
        else:
            function[key]=sym[next(iter(objects))]
            if bucket('initial',s,p)%4==0:eligible.append(key)
    installed=sorted(eligible)[:CAPACITY]
    meta=dict(n_triples=len(triples),unique_triples=sum(map(len,graph.values())),
              entities=len(sym),relations=len(rel),keys=len(graph),multi=len(ambiguous),
              valid=len(function),preinstalled=len(installed),truncated=len(eligible)-len(installed),
              free=CAPACITY-len(installed),graph_sha256=bind(sorted(function.items())),
              preinstalled_sha256=bind(installed))
    return sym,rel,function,ambiguous,installed,meta


def requests(lines,name,sym,rel):
    n=int(name[-2])
    samples=[]
    skipped=[]
    outer=0
    for lineno,line in enumerate(lines,1):
        parts=line.split('\t')
        fields=parts[-1].split('#')
        if len(parts)!=3 or len(fields)!=(2*n+1+(2 if name.startswith('PQ-') else 0)):
            skipped.append(lineno)
            continue
        s=fields[0].strip()
        rs=tuple(fields[i].strip() for i in range(1,2*n,2))
        if not s or not all(rs):
            skipped.append(lineno)
            continue
        if s not in sym or not all(r in rel for r in rs):outer+=1
        samples.append((lineno,bucket('root',s),sym.get(s,OOV),tuple(rel.get(r,UNKNOWN) for r in rs)))
    def valid(q):return q[2]!=OOV and UNKNOWN not in q[3]
    programs=[sorted(set((a,b) for row,h,a,b in samples if h%2==g and a!=OOV and UNKNOWN not in b))
              for g in [0,1]]
    check(not set(programs[0])&set(programs[1]),'split')
    summary=dict(lines=len(lines),invalid=skipped,unknown=outer,spec_sha256=bind(samples),
          roots=[len({r[1] for r in samples if r[1]%2==g}) for g in (0,1)],
          rows=[sum(r[1]%2==g for r in samples) for g in (0,1)],
          programs=list(map(len,programs)),redundant_known=sum(map(valid,samples))-sum(map(len,programs)))
    return programs,samples,summary


def load(source,name):
    sym,rel,source_db,amb,base,info=inventory(pinned(source,PAIR[name]))
    groups,samples,meta=requests(pinned(source,name),name,sym,rel)
    return sym,source_db,amb,base,groups,samples,dict(graph=info,inputs=meta)
