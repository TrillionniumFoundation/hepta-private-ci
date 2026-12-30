"""Wall-clock diagnosis. Censored stages stay missing instead of becoming zeros."""
import json,statistics,collections,sys
from pathlib import Path

def distribution(v):
    return dict(n=len(v),minimum=min(v),median=statistics.median(v),maximum=max(v)) if v else dict(n=0)

def stages(r):
    t=r['output'].get('timing',{})
    v=dict(full=r['total_to_read_us'],setup=r['setup_seen_us'],activation=r['arrival_to_read_us'])
    for name,a,b in [('install','event_received','installed'),('neuron_boot','neuron_open','neuron_bootstrapped'),
                     ('owner','owner_start','owner_done'),('open','owner_done','opened'),('grant','opened','grant'),
                     ('numeric','forward_start_us','computed'),('publish_verify','computed','lease_verified_us'),
                     ('feature_write','lease_verified_us','typed'),('settle','typed','settled_us'),
                     ('tick_tail','settled_us','tick_end')]:
        if a in t and b in t:
            if t[b]<t[a]: raise ValueError('backward clock')
            v[name]=t[b]-t[a]
    if 'native_execution' in t:v['native_execution']=t['native_execution']
    return v

def group(rows):
    d=[stages(r) for r in rows]
    keys=sorted(set().union(*(set(v) for v in d)))
    return dict(readouts=sum(r['output']['ok'] for r in rows),attempts=len(rows),
        reasons=dict(collections.Counter(r['output']['error'] for r in rows if not r['output']['ok'])),
        medians={k:distribution([v[k] for v in d if k in v]) for k in keys})

def pairwise(rows):
    index={(r['arm'],r['generation'],r['phase'],r['batch']):r for r in rows}
    values=collections.defaultdict(list)
    if len(index)!=len(rows):raise ValueError('duplicates')
    for (arm,g,phase,batch),r in index.items():
        for label,other in [('joined',(arm,g,phase,'joined')),('warm',(arm,g,'warm',batch))]:
            if (label=='joined' and batch!='serial') or (label=='warm' and phase!='cold'):continue
            x=index[other]
            if r['expected']!=x['expected'] or r['pitch']!=x['pitch']:raise ValueError('different input')
            a,b=stages(r),stages(x)
            for key in ('activation','full','owner'):
                if key in a and key in b:values[label+'_'+key].append(b[key]-a[key])
    return {k:{**distribution(v),'faster':sum(x<0 for x in v),'slower':sum(x>0 for x in v)} for k,v in values.items()}

def report(rows):
    stats={key:group([r for r in rows if key in (r['arm'],r['phase'],r['batch'])])
           for key in ('cell','neuron','cold','warm','joined','serial')}
    stats['all']=group(rows)
    return dict(groups=stats,pairs=pairwise(rows),units='microseconds, negative pair differences favor intervention',
       complete_costs=dict(setup_seen=sum(r['setup_seen_us'] for r in rows),
       full=sum(r['total_to_read_us'] for r in rows),activation=sum(r['arrival_to_read_us'] for r in rows),
       post_observation_audit=sum(r.get('audit',{}).get('process_us',0) for r in rows)))

if __name__=='__main__':
    print(json.dumps(report(json.loads(Path(sys.argv[1]).read_text())['rows']),sort_keys=True,indent=2))
