"""Aggregate original and reversed blocks without treating concurrent requests as independent replications."""
from pathlib import Path
import argparse,collections,itertools,json,statistics,runpy
api=runpy.run_path(str(Path(__file__).with_name("av_tail_trials.py")))
dist=api['distribution'];details=api['details']

def analyze(runs):
    assert len({r['sha256'] for r in runs})==1
    out={};times={}
    for i,run in enumerate(runs):
        for r in run['rows']:r['block']=i
    allrows=sum((v['rows'] for v in runs),[])
    for k in ('single-cold','single-warm','same_layout-warm','same_arm-warm','all'):
        g=[r for r in allrows if k=='all' or r['kind']+'-'+r['phase']==k]
        def key(r):return (r['block'],r['kind'],r['phase'],r['arm'],r['index'])
        d={v:{key(r):r for r in g if r['layout']==v} for v in ['append','slots']}
        assert d['append'].keys()==d['slots'].keys() and len(d['append'])*2==len(g)
        info={v:details(list(r.values())) for v,r in d.items()}
        a={};gain=loss=0;deltas=collections.defaultdict(list)
        for i,r in d['append'].items():
            s=d['slots'][i]
            assert r['installation']==s['installation'] and r['pitch']==s['pitch']
            gain+=int(s['output']['ok'] and not r['output']['ok'])
            loss+=int(r['output']['ok'] and not s['output']['ok'])
            for x in ('arrival_to_read_us','total_to_read_us','setup_seen_us'):
                deltas[x].append(s[x]-r[x])
            for name,left,right in zip(('grant','publish'),r['output'].get('timing',{}).get('barriers_ns',[]),
                       s['output'].get('timing',{}).get('barriers_ns',[])):
                deltas[name].append((right[-1]-left[-1])/1000)
        for x,v in deltas.items():a[x]={**dist(v),'faster':sum(n<0 for n in v)}
        info['paired']=dict(gain=gain,loss=loss,difference=a)
        out[k]=info
    footprints={}
    for layout in ('append','slots'):
        g=[r for r in allrows if r['layout']==layout]
        footprints[layout]={n:{x:sorted(set(r['setup'][n][x] for r in g))
                                 for x in ('extent_bytes','allocated_bytes')}
                            for n in ('primary_file','witness_file')}
    failures=[dict(block=r['block'],scenario=r['kind'],phase=r['phase'],arm=r['arm'],index=r['index'],
                   layout=r['layout'],reason=r['output']['error'],calls=r['output'].get('calls',0),
                   activation_us=r['arrival_to_read_us'],total_us=r['total_to_read_us'],
                   native_execution_us=r['output'].get('timing',{}).get('native_execution'),
                   audited_state=r.get('audit',{}).get('state'))
              for r in allrows if not r['output']['ok']]
    windows=sum((b['windows'] for b in runs),[])
    return dict(results=out,failures=failures,footprints=footprints,
         concurrency={k:dist([w[k] for w in windows]) for k in ('start_skew_us','overlap_us','pair_total_us')})

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('inputs',nargs=2)
    print(json.dumps(analyze([json.loads(Path(n).read_bytes()) for n in p.parse_args().inputs]),indent=2,sort_keys=True))
