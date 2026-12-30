"""Descriptive timing from actual trials. All values except explicit ns are in microseconds."""
import json,statistics,sys
from pathlib import Path
from collections import Counter

def dist(v):
    return dict(n=len(v),minimum=min(v),median=statistics.median(v),maximum=max(v)) if v else {'n':0}

def describe(rows):
    stages={}
    def collect(name,x):stages.setdefault(name,[]).append(x)
    for r in rows:
        v=r['output'];s=r.get('setup') or {};t=v.get('timing',{})
        collect('actual_full',r['total_to_read_us'])
        collect('observer',r['arrival_to_read_us'])
        if 'audit' in r:collect('independent_reopen',r['audit']['process_us'])
        if v['ok']:collect('accepted_observer',r['arrival_to_read_us'])
        if 'latency_us' in r.get('audit',{}):collect('measured_head_receipt',r['audit']['latency_us'])
        if 'native_execution' in t:collect('native_tick',t['native_execution'])
        if s:
            collect('prepared_cell',s['cell_prepared']-s['definition'])
            if r['arm']=='neuron':collect('prepared_neuron',s['neuron_prepared']-s['cell_prepared'])
        for name,a,b in [('install_dynamic','event_received','installed'),('neuron_dynamic','neuron_open','neuron_bootstrapped'),
           ('admit','owner_start','owner_done'),('open_dynamic','owner_done','opened'),('permit','opened','grant'),
           ('numeric_block','forward_start_us','computed'),('publish_verify','computed','lease_verified_us'),
           ('observe_settle','lease_verified_us','settled_us')]:
            if a in t and b in t:
                assert t[b]>=t[a]
                collect(name,t[b]-t[a])
        if all(k in t for k in ('settled_us','lease_verified_us','owner_start','owner_done','grant','opened','computed')):
            control=t['owner_done']-t['owner_start']+t['settled_us']-t['lease_verified_us']
            collect('control_only',control)
            hold=t['grant']-t['opened']+t['lease_verified_us']-t['computed']
            collect('lease_journal_witness',hold)
            collect('control_and_lease',control+hold)
    return dict(stages={k:dist(v) for k,v in stages.items()},trials=len(rows),
       rejections=dict(Counter(r['output']['error'] for r in rows if not r['output']['ok'])),
       accepted=sum(r['output']['ok'] for r in rows),
       forwards=sum(r['output'].get('calls',0) for r in rows))

if __name__=='__main__':
    trial=json.loads(Path(sys.argv[1]).read_text())
    rows=trial['rows']
    fresh=[r for r in rows if 'static' in r['entry']]
    previous=[r for r in rows if 'thin' in r['entry']]
    serial=[r for r in fresh if not r['parallel']]
    packed=[r for r in serial if 'packed' in r['entry']]
    parallel=[r for r in fresh if r['parallel']]
    out={n:describe(rr) for n,rr in [('all',rows),('previous',previous),('static_serial',serial),('packed_serial',packed),('parallel',parallel)]}
    out['pair_windows']={k:dist([w[k] for w in trial['windows']]) for k in trial['windows'][0] if k!='index'}
    out['micro']={k:v for k,v in trial['micro'].items() if k.endswith('min_median')}
    print(json.dumps(out,sort_keys=True,indent=2))
