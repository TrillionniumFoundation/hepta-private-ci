"""Check an archive of paired binary64 losses without treating it as fresh evaluation."""
from pathlib import Path
import sys,json,hashlib
from fractions import Fraction as Q
sys.path.insert(0,str(Path(__file__).resolve().parent))
from quartile import report

def check(x,m):
    if not x:raise ValueError(m)

def blob(path,h):
    a=path.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(a)).encode()+b'\0'+a).hexdigest()==h,'pinned source')
    return json.loads(a)

def parse(folder):
    doc=blob(folder/'METRICS.json','756f7cf7f5b631aaf26e9a43ef6c510a5ffbb721')
    result=blob(folder/'RESULTS.json','4a40373462384c51494a55f29b27653e132bc149')
    binding=blob(folder/'BOUND_PROTOCOL.json','e446837a2c8b363e4934044158557e85f384ee21')
    spec=binding['evaluation_contract']
    r=doc['row_metrics']
    check((doc['articles'],doc['rows'],doc['tail_articles'])==(64,128,16),'design')
    check({len(a) for a in r.values()}=={128},'positions')
    def pairs(a):return [(x+y)/2 for x,y in zip(a[::2],a[1::2],strict=True)]
    changes=pairs([Q(a)-Q(b)for a,b in zip(r['candidate_nll'],r['parent_nll'],strict=True)])
    divergences=pairs(list(map(Q,r['parent_to_candidate_kl'])))
    check(changes==list(map(Q,doc['article_delta_exact_operational_rationals'])),'article values')
    check(list(map(float,changes))==doc['article_delta_nll'] and list(map(float,divergences))==doc['article_kl'],'rounded')
    exact=dict(mean_delta_nll=sum(changes)/64,cvar_delta_nll=sum(sorted(changes)[-16:])/16,
               mean_parent_to_candidate_kl=sum(divergences)/64)
    for key,v in exact.items():
        check(float(v)==doc[key]==result['metrics'][key],key)
        flag='upper_quarter_cvar_delta_nll' if key=='cvar_delta_nll' else key
        check((v<=Q(spec[key+'_max']))==result['primary_gates'][flag],'gate')
    unit=max(x.denominator for x in changes)
    check(all((x*unit).denominator==1 for x in changes),'integer scale')
    return dict(scale=unit,deltas=[int(unit*x)for x in changes],
      kl=[str(x)for x in divergences],limits={k:spec[k+'_max']for k in exact},
      metrics={k:str(v)for k,v in exact.items()},gates=result['primary_gates'],
      engineering=result['all_engineering_gates_passed'],primary=result['all_primary_gates_passed'])

def measure(projection):
    rows=projection['deltas']
    out=[]
    for n in [1,2,4,8,16]:
        for scheme in (['block','stripe'] if n>1 else ['block']):
            data={i:[] for i in range(n)}
            for j,v in enumerate(rows):
                data[j//(64//n) if scheme=='block' else j%n].append((j,v))
            for batch in (1,2,4,8,16):
                a=report(data,batch_size=batch)
                g,l=a['global'],a['local']
                exact=Q(g['sum'],16*projection['scale'])
                check(exact==Q(projection['metrics']['cvar_delta_nll']),'exact global')
                out.append(dict(owners=n,rule=scheme,batch=batch,global_ids=g['ids'],local_ids=l['ids'],
                    local_sum=l['sum'],traffic={k:{u:r[u]for u in ['wire_bytes','rows','rounds']}for k,r in a['traffic'].items()}))
    return out

if __name__=='__main__':
    rec=parse(Path(sys.argv[1]))
    print(json.dumps(dict(reduction=rec,layouts=measure(rec)),sort_keys=True,indent=1))
