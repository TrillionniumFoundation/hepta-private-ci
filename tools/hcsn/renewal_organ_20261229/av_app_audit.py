"""Read-only reconstruction of committed application receipts.
Run after both live strategies have finished. Compare the observable stream
fingerprints to an independent integer implementation before computing costs.
"""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json,sys,statistics
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_app_cases as env
from av_app_cases import pin
from av_app_reference import need,report
METHODS=('prior','posterior')


def add(target,key,value):
    target[key]=target.get(key,0)+value


def elapsed(target,name,d):
    wall,parent,children=d
    need(all(type(x) is int and x>=0 for x in d),'clock')
    add(target,name+'_wall_us',wall)
    add(target,name+'_parent_us',parent)
    add(target,name+'_children_us',children)
    add(target,name+'_cpu_us',parent+children)


def inspect(root,out,ref):
    from local_edit import rows_for
    from av_posterior_gate import PosteriorSelector,g
    last=sha256((ROOT/'av_app_inputs.json').read_bytes()).hexdigest()
    counts={m:{} for m in METHODS}
    fees={m:{} for m in METHODS}
    modal={m:{mode:{} for mode in env.MODES} for m in METHODS}
    lanes={m:[[] for _ in env.names()] for m in METHODS}
    stable_per_batch=[]
    elapsed_rows=[]
    mem={m:[] for m in METHODS}
    for k,mode in env.names():
        start,_=env.schedule(k,mode)
        mem['prior'].append(pin(rows_for(start)))
        mem['posterior'].append(pin(rows_for(start)))
    for t in range(env.N):
        payload=json.loads((out/f'round_{t:02d}.json').read_bytes())
        event=payload['record']
        need(last==event['previous'] and pin(event)==payload['digest'],'broken stream')
        last=payload['digest']
        live=event['results']
        need(live['prior']['report']==live['posterior']['report'] and
             live['prior']['rust']==live['posterior']['rust'],'paired numerical or Rust drift')
        for method in METHODS:
            c=counts[method]
            cost=fees[method]
            row=live[method]
            need(t==row['generation'] and method==row['method'],'receipt identity')
            report0=row['report']
            need(report0['frames']==report0['resumed']==56 and report0['symbols']==3136,'coverage')
            need(row['checks']==dict(callbacks=112,tasks=56,deferred=336)
                and row['rejected']==22*56 and row['hias'][1]==16*int(method=='posterior'),'coverage')
            add(c,'batches',1)
            add(c,'lane_generations',8)
            add(c,'action_hia',row['hias'][0])
            add(c,'selector_hia',row['hias'][1])
            add(c,'carrier_hia',report0['calls'])
            add(c,'rust_rows',7*56)
            add(c,'rust_rejections',row['rejected'])
            add(c,'resumed_queries',8*4)
            add(c,'prefixes',8)
            for field in ('exact_gemm_calls','integer_fallbacks','computed','reused'):
                add(c,field,report0['audit'][field])
            for field in ('compared','resumed','symbols'):
                add(c,field,report0[field])
            for field,v in row['checks'].items():add(c,field,v)
            elapsed(cost,'total',row['elapsed_us'])
            for key,d in row['phases_us'].items():elapsed(cost,key,d)
            states=event['states'][method]
            need(len(row['lanes'])==len(states)==8,'lane count')
            for i,(k,mode) in enumerate(env.names()):
                z=row['lanes'][i]
                bymode=modal[method][mode]
                for bucket in (cost,bymode):
                    elapsed(bucket,'acquisition',z['training_us'])
                    elapsed(bucket,'render',z['render_us'])
                    add(bucket,'decision_ns',z['decision_ns'])
                for bucket in (c,bymode):
                    add(bucket,'queries',z['cost'])
                    add(bucket,'flips',int(z['observed_flip']!=0))
                    add(bucket,'row_changes',z['row_changes'])
                    add(bucket,'gate_writes',z['vote_writes'])
                need(z['frames']==live['prior']['lanes'][i]['frames'],'test image and symbol pair')
                need(z['old']==mem[method][i] and z['child']==pin(states[i]['active']),'inheritance')
                mem[method][i]=z['child']
                if method=='posterior':
                    obj=PosteriorSelector.restore(states[i]['checkpoint'],g.IntegerCheck(),states[i]['token'])
                    need(obj.round==t+1 and pin(rows_for(obj.parent))==z['child'] and
                      pin(obj.hia_rows())==z['gate'],'controller restoration')
                lanes[method][i].append({k:v for k,v in z.items()
                       if k not in ('frames','decision_ns','render_us','training_us')})
        stable_per_batch.append([live['prior']['rust'],live['prior']['report'],
                  [row['frames'] for row in live['prior']['lanes']]])
        elapsed_rows.append([live[m]['elapsed_us'] for m in METHODS])
    for method in METHODS:
        for j,baseline in enumerate(ref['experiments']):
            need(pin(lanes[method][j])==baseline['observed'][method]['stable'],'observed integer replay')
        for mode in env.MODES:
            need(ref['aggregated'][mode]['costs'][method]==modal[method][mode]['queries'],'costs')
    paired={}
    for label,idx in [('all',range(env.N)),('after_first_pair',range(1,env.N)),
                      ('posterior_first',range(0,env.N,2)),('prior_first',range(1,env.N,2))]:
        subset=[elapsed_rows[i] for i in idx]
        view={}
        for name,measure in [('wall_us',lambda x:x[0]),('cpu_us',lambda x:x[1]+x[2])]:
            differences=[measure(u)-measure(v) for u,v in subset]
            view[name]=dict(total_saved=sum(differences),median_saved=statistics.median(differences),
                fewer=sum(v>0 for v in differences),pairs=len(differences))
        paired[label]=view
    return dict(chain=last,stable_numeric_digest=pin(stable_per_batch),batches_verified=len(elapsed_rows),
            aggregate=counts,costs=fees,by_mode=modal,paired=paired,times=elapsed_rows,
            time_layout=['wall_us','parent_cpu_us','child_cpu_us'],time_order=METHODS,
            external_actions=0,reference=ref,criterion=ref['query_criterion'])


def main():
    root=Path(sys.argv[1]).resolve()
    path=Path(sys.argv[2]).resolve()
    need((path/f'round_{env.N-1:02d}.json').is_file(),'do not score partial run')
    obj=inspect(root,path,report(root))
    print(json.dumps(obj,sort_keys=True,separators=(',',':')))


if __name__=='__main__':main()
