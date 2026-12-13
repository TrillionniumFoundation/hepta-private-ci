"""Recount all branch tips by propagating multiplicities over Git directory objects."""
import sys,collections,gzip,csv,json,hashlib,subprocess as sp
from pathlib import Path
from audit import Git,refs,parse_tree,frame,dump_csv,dump_json,gzwrite,jline
from source9 import enumerate_data
base=Path(__file__).resolve().parent
out=base/'data'
out.mkdir(exist_ok=True)
g=Git(sys.argv[1])
allheads=refs(Path(sys.argv[2]))
heads={k:h for k,h in allheads.items() if 'hia' not in k.lower()}
commits={h:g.read(h,'commit').splitlines()[0][5:].decode() for h in sorted(set(heads.values()))}
roots={k:commits[h]for k,h in heads.items()}
N=collections.Counter
pending=N(('',t) for t in roots.values())
pairs=N()
cache={}
while pending:
    level=N()
    for (prefix,t),cnt in pending.items():
        if t not in cache: cache[t]=parse_tree(g.read(t,'tree'))
        for mode,name,h in cache[t]:
            p=prefix+name
            if mode=='40000':level[p+'/',h]+=cnt
            else:pairs[sys.intern(p),mode,sys.intern(h)]+=cnt
    pending=level
    print(len(cache),len(level),len(pairs),sum(pairs.values()),flush=True)
g.close()
dump_csv(out/'heads.csv.gz',['branch','sha','tree'],([k,heads[k],roots[k]]for k in sorted(heads)))
def mainfiles(tree):
    ls=g.call('ls-tree','-r','-z',tree).split(b'\0')[:-1];m={}
    for row in ls:
        obj,name=row.split(b'\t',1);mode,kind,h=obj.decode().split()
        assert kind=='blob' and pairs[name.decode(),mode,h]>0
        m[name.decode()]=mode,h
    assert len(m)==len(ls)
    return m
m=mainfiles(roots['main'])
rows,stats,objects=frame(pairs,m,len(heads))
gzwrite(out/'pairs.jsonl.gz',(jline([*k,n])for k,n in sorted(pairs.items())))
dump_csv(out/'paths.csv.gz',['path','present','versions_incl_mode','same_main','different_main','missing','main_object'],rows)
watch=['codex-rs/hepta-neuron/src/'+n+'.rs' for n in ['cell','cell_roles','cell_types','population_v2','shared_encoder','multimodal_stem','weight_edit','plasticity','head_learning_contract','hcsn_qvi','continuous_time']]
watch+=['scripts/hepta_cells/'+n+'.py' for n in ['population','improvement_program','hia_component','owner_hia_state']]
watch+=['codex-rs/hepta-agentd/src/'+n+'.rs'for n in ['terminal_host','intelligence_product','shared_terminal_replay','cell_split_owner']]
watch+=['codex-rs/hepta-intelligence/src/cell_circuit_route.rs','codex-rs/hepta-memory-retrieval/src/memory_cell.rs']
from functools import cache as memo
@memo
def at(t,path):
    k,_,nextpart=path.partition('/')
    for mode,name,h in cache[t]:
        if name==k:return (at(h,nextpart) if mode=='40000' else '') if nextpart else h
    return ''
bv={k:[at(t,w) for w in watch]for k,t in roots.items()}
dump_csv(out/'bindings.csv.gz',['branch']+watch,([k,*bv[k]]for k in sorted(heads)))
summary=[]
for i,w in enumerate(watch):
    a=N(row[i]for row in bv.values() if row[i])
    assert a==N({h:n for (p,_,h),n in pairs.items() if p==w})
    summary.append([w,sum(a.values()),len(a),bv['main'][i]])
dump_csv(out/'bindings.csv',['path','heads','versions','main'],summary)
co=[[sum(bool(r[i] and r[j]) for r in bv.values())for j in range(len(watch))]for i in range(len(watch))]
stats.update(heads_total=len(allheads),reserved=len(allheads)-len(heads),root_trees=len(set(roots.values())),commits=len(commits),trees=len(cache),main_sha=heads['main'],main_tree=roots['main'],keys=watch,coexist=co)
dump_json(out/'summary.json',stats)
print('scope',stats['all'],stats['objects'],flush=True)
if len(sys.argv)>3:
    with gzip.open(sys.argv[3],'rt')as f:sizes={r['oid']:int(r['bytes'])for r in csv.DictReader(f)}
    new=objects-sizes.keys()
    print('fresh',len(new),flush=True)
    g.fetch(new)
    for h in new:sizes[h]=len(g.read(h,'blob'))
    g.close()
    dump_csv(out/'objects.csv.gz',['oid','bytes'],([k,sizes[k]]for k in sorted(objects)))
    stats.update(new_blobs=len(new),bytes=sum(sizes[k]for k in objects),main_bytes=sum(sizes[v[1]]for v in m.values()))
    dump_json(out/'summary.json',stats)
else:
    g.fetch(set(enumerate_data(out)))
    content=g.call('cat-file','--batch-check',data=''.join(h+'\n' for h in sorted(enumerate_data(out))).encode())
    dump_csv(out/'objects.csv.gz',['oid','bytes'],([h,k] for h,_,k in (x.split()for x in content.decode().splitlines())))
