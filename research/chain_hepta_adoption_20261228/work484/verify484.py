"""P471 CPU result checks. No texts, model files, training libraries or network."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import ast
import base64
import json
import math
import runpy
import zlib

ROOT=Path(__file__).resolve().parents[1]
SEEDS=(2963,2965,2967)
MODELS=('default','gru32')
PRIOR={'fast':'fast_baseline','gru29':'gru29'}
ORDER=('ABC','BCA','CAB')
GROUPS=('fast.A','gru29.A')+tuple(arm+'.'+mode for arm in MODELS for mode in 'ABC')
PINS={
    'work471/same471.py':'03d0f4cd2acdc19bfa59fce8d7a514ca16d1b421bebc6ad28aced50e69519f72',
    'work467/PLAN467.md':'e3ce718d2e9538346142971f0b3a210b0bc43cfdeb52f2e4f9175d7742476fda',
    'work464/projection464.json':'8bb5297b516c2f94646cca413335b1b68a35b21e5863116a51eb3c3bd43d810d',
    'work470/wire470.py':'51a5494b0d9c345e646a85923e3258f1e934dc4b68357dcbf95d3232c6c43e51',
    'work470/witness470.json':'19fab7589274160439313b9e37dcca8f4d9058bd38ab87f0819ccaef68ecdafa',
    'work470/results470.json':'f9de70b0444ae6e2dfd48e9999913834d182a621ae1638f210bdfc5597942774'}
OBSERVED={
    2963:'1e0138eaebf239e5329997d1bfefc1482400188f65357742812d2e4c03270df8',
    2965:'2ad3d6d2de2ebb94913766101b845a8f303c577e31da75c1cde7eaf73ffebce9',
    2967:'8ca990b8a79478d5f4278ffe7c81965b347f1a934fd601f04a4d0023e033ad32'}
FIXED={
    'script':PINS['work471/same471.py'],'plan':PINS['work467/PLAN467.md'],
    'driver':'21c89d712a46888510835e7d942b32e43438efe80852c9e5c2b2d6abe001a69b',
    'editions':'7139fa32ba8c8f29a433a2c18d3d71dd2a8cf5800ad5b8de5c436c7310ef559a',
    'pins':'67e787934726adf739c514074730deefaaa73a44ddb5061878f874acce39bcd3',
    'stage':'complete','schema':'P471-v1','removed':True,'threads':2}
EDITION='e40a38f5da841f9fb6acc557355c447b7c2ccb56a208caf5fcf2b05081f14d42'
N=173278
C=682
S=23638
V=26149
STEPS=list(range(0,101,25))
T=204800
SLOP=.001

def need(ok,msg):
    if not ok:
        raise ValueError(msg)

def digest(b):
    return sha256(b).hexdigest()

def average(seq):
    return math.fsum(seq)/len(seq)

def groups(seed):
    n=SEEDS.index(seed)
    return list(GROUPS[:2])+[a+'.'+m for j,m in enumerate(ORDER[n])
                             for a in (MODELS if (n+j)%2==0 else MODELS[::-1])]

def check_source_ids(prior):
    # Static source metadata only. The P442 file sizes supplement the seven
    # digests shared with P464. Two additional files are pinned by P442.
    sizes={'config.py':4854,'model.py':13012,'corpus.py':4924,'decode.py':2815,
           'memory_profiles.py':3822,'text_models.py':2994,'train_text.py':10708}
    pins={k:[n,prior['source_hashes'][k]] for k,n in sizes.items()}
    pins.update({'probe_memory.py':[5555,'112b252b797ad58e26eab8ededecbf76b8ba39b6dd4777404fd8598015e4b44f'],
                 'train_memory.py':[6362,'7708660d6b358a51d9fb104f1ffb62e105678f02fd70dae838e16040aded7d99']})
    need(digest(json.dumps(pins,separators=(',',':'),sort_keys=True).encode())==FIXED['pins'],'seven shared files')
    tree=ast.parse((ROOT/'work471/same471.py').read_bytes())
    vals={}
    for node in tree.body:
        if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name):
            k=node.targets[0].id
            if k in ('DRIVER','PLAN','EDITIONS','ORDERS'):
                vals[k]=ast.literal_eval(node.value)
    need(vals['ORDERS']==dict(zip(SEEDS,ORDER)) and
         all(vals[k]==FIXED[k.lower()] for k in ('DRIVER','PLAN','EDITIONS')),'driver constants')

def read_input():
    for path,checksum in PINS.items():
        need(digest((ROOT/path).read_bytes())==checksum,path)
    w=runpy.run_path(str(ROOT/'work470/wire470.py'))
    j=lambda p:json.loads((ROOT/p).read_bytes())
    a=j('work464/projection464.json')
    check_source_ids(a)
    b=j('work470/witness470.json')
    c=j('work470/results470.json')
    need(a['freeze']['training_source_sha256']==b['book']==c['book']==w['BOOK'] and
         b['program']==PINS['work470/wire470.py'] and b['chapters']==c['chapter_pins']==w['CHAPTERS'],'training source')
    need(a['freeze']['confirmation_source_sha256']==EDITION and a['confirmation_bytes']==196534,'confirmation edition')
    need(a['bigram']['target_bytes']==N and a['bigram']['train_smoothing']==.1 and
         a['bigram']['nll_nats_per_byte']==2.337201612329482 and
         a['older']['p456']['test_targets']==S,'baselines')
    need(a['freeze']['seeds']==[x['seed'] for x in b['rows']]==[x['seed'] for x in c['seeds']]==list(SEEDS),'seeds')
    cuts=w['CUTS']
    need((cuts[8]-cuts[0]-8,cuts[10]-cuts[8]-2,cuts[12]-cuts[10]-2)==(104061,V,S),'PG11 counts')
    need(w['BOUND']==102021 and c['parent_starts']==w['BOUND'] and len(a['rows'])==12,'sampler')
    for src,ref in zip(b['rows'],c['seeds']):
        seed=src['seed']
        expected=w['witness'](seed)
        need(all(src[x]==ref[x]==v for x,v in expected.items()),'PCG64 addresses')
        upstream=[r for r in a['rows'] if r['seed']==seed]
        need(sorted(r['arm'] for r in upstream)==sorted(a['freeze']['arms']) and
             {r['batch_stream_sha256'] for r in upstream}=={src['canonical_xy']}=={ref['upstream_xy']},'P464 XY')
        need(src['canonical_xy']!=src['raw_c'],'C interleaving')
    return a,b,c

def unpack(seed):
    name='host%d.b64'%seed
    matches=[p/name for p in (ROOT/'work471',ROOT/'recap471') if (p/name).is_file()]
    need(matches,'missing '+name)
    wire=matches[0].read_bytes().strip()
    need(all(p.read_bytes().strip()==wire for p in matches),'two receipts differ')
    need(digest(wire)==OBSERVED[seed], "fixed CPU receipt")
    raw=zlib.decompress(base64.b64decode(wire,validate=True))
    return json.loads(raw),digest(wire)

def book_geometry(bounds):
    need(len(bounds)==13 and bounds[0]==4332 and bounds[-1]==177622,'PG12 chapters')
    lens=[b-a-1 for a,b in zip(bounds,bounds[1:])]
    tails=[x%256 for x in lens if x%256]
    full=sum(x//256 for x in lens)
    need(min(lens)>0 and sum(lens)==N and full==670 and len(tails)+full==C and sum(tails)==1758,'PG12 counts')
    return dict(total=N,chunks=C,full_chunks=full,full_targets=full*256,tail_lengths=tails,tail_targets=sum(tails))

def selected(points):
    need([x[0] for x in points]==STEPS and all(math.isfinite(x[1]) and x[1]>=0 for x in points),'validations')
    return min(points,key=lambda item:(item[1],item[0]))[0]

def parameters(model):
    if model in ('fast','default'):
        return 25088
    h=int(model[-2:])
    return 256*h+2*3*h*(2*h+2)+256*(h+1)

def arm(r,seed,tape,ref,source):
    key=r['name']+'.'+r['mode']
    mode=r['mode']
    need(r['seed']==seed and key in GROUPS,'key')
    need(all(r[x]==tape[x] for x in ('locations','starts','starts_prefixes','canonical_xy')),'tape')
    need(r['raw_xy']==tape['raw_c' if mode=='C' else 'canonical_xy'],'raw XY')
    m=ref['modes'][mode]
    need((m['rows'],m['width'])=={'A':(8,256),'B':(32,64),'C':(8,64)}[mode],'shape')
    updates=400 if mode=='C' else 100
    need(r['calls']==r['updates']==m['calls']==m['updates']==updates and
         r['targets']==m['targets']==T==updates*m['rows']*m['width'],'layout')
    need(r['parameters']==parameters(r['name']) and selected(r['validation'])==r['selected'],'parameters and validation')
    need([x[0] for x in r['train_log']]==STEPS[1:] and
         all(math.isfinite(y) and y>=0 for x in r['train_log'] for y in x[1:]),'last calls')
    need(all(len(bytes.fromhex(r[x]))==32 for x in ('initial','final','after')) and
         r['final']==r['after'] and (r['initial']==r['final'])==(r['selected']==0),'parameter identity')
    w=r['whole']
    need(w['target_bytes']==N and w['chunks']==C and all(math.isfinite(x) and x>0 for x in
         (w['nll_nats_per_byte'],w['chunk_entropic_risk_nats'],r['test'],r['cpu_ns'],r['wall_ns'])),'scores')
    need(m['evaluation_update_order']==[v*updates//100 for v in STEPS],'validation indexing')
    i=STEPS.index(r['selected'])
    cross=w['nll_nats_per_byte']
    g=dict(pg11=r['test'],pg12=cross,risk=w['chunk_entropic_risk_nats'],wall=r['wall_ns']/1e9,cpu=r['cpu_ns']/1e9,
           val=[v for _,v in r['validation']],selected_big_step=r['selected'],selected_update=m['evaluation_update_order'][i],
           selected_targets=r['selected']*2048,updates=updates,params=r['parameters'],
           pg12_minus_bigram=cross-source['bigram']['nll_nats_per_byte'],
           pg11_minus_older_bigram=r['test']-source['older']['p456']['bigram'],
           logged_last_norm_over_5=sum(v[2]>5 for v in r['train_log']))
    return key,g

def original(row,old):
    fields=['parameters','training_steps','selected_step','target_updates','target_bytes','chunks',
            'nll_nats_per_byte','bits_per_byte','chunk_entropic_risk_nats']
    m=old['metrics']
    a=[old[k] for k in fields[:4]]+[m[k] for k in fields[4:]]
    b=[row['params'],row['updates'],row['selected_update'],T,N,C,row['pg12'],row['pg12']/math.log(2),row['risk']]
    diffs=[y-x for x,y in zip(a,b)]
    need(diffs[:6]==[0]*6,'P464 design')
    return dict(delta=dict(zip(fields,diffs)),exact={k:x==y for k,x,y in zip(fields,a,b)},
                earlier_selected=old['selected_step'],earlier_wall_s=old['elapsed_seconds'],
                observed_wall_difference_s=row['wall']-old['elapsed_seconds'])

def verify_receipt(seed,receipt,source,wit,idx):
    need(all(receipt[k]==v for k,v in FIXED.items()) and receipt['seed']==seed and receipt['book']==wit['book'],'run')
    need(abs(receipt['bigram']-source['bigram']['nll_nats_per_byte'])<1e-10,'bigram')
    geom=book_geometry(receipt['chapter_bounds'])
    q=SEEDS.index(seed)
    runs=receipt['runs']
    need([r['name']+'.'+r['mode'] for r in runs]==groups(seed),'order')
    rows=dict(arm(r,seed,wit['rows'][q],idx['seeds'][q],source) for r in runs)
    need(len(rows)==8 and set(rows)==set(GROUPS) and len({r['final'] for r in runs})==8,'eight unique outcomes')
    for model in MODELS:
        x=[r for r in runs if r['name']==model]
        need(len({r['initial'] for r in x})==len({r['validation'][0][1] for r in x})==1,'same initialized family')
    initial={r['name']:r['initial'] for r in runs}
    old={r['arm']:r for r in source['rows'] if r['seed']==seed}
    base={arm:original(rows[arm+'.A'],old[ref]) for arm,ref in PRIOR.items()}
    wall=sum(r['wall_ns'] for r in runs)
    need(0<wall<receipt['wall_ns'],'wall nesting')
    status=dict(order=list(rows),rows=rows,upstream=base,seed=seed,
                initial_fast_default_equal=initial['fast']==initial['default'],
                initial_validation_fast_minus_default=rows['fast.A']['val'][0]-rows['default.A']['val'][0],
                bigram_delta=receipt['bigram']-source['bigram']['nll_nats_per_byte'],
                script_wall_s=receipt['wall_ns']/1e9,outside_fit_wall_s=(receipt['wall_ns']-wall)/1e9,
                fit_wall_s=wall/1e9,fit_cpu_s=sum(r['cpu_ns'] for r in runs)/1e9)
    return status,geom

def paired(later,earlier):
    return {field:later[field]-earlier[field] for field in ('pg11','pg12','risk','wall','cpu')}

def tail_budget(tails,risk):
    # Jensen on a short-chunk distribution versus the uniform C-chunk base.
    t=sum(tails)
    return t*risk+.5*math.fsum(x*math.log(C*x/t) for x in tails)

def superiority(earlier,later,tails):
    # Conservative on each neural mean and the reported earlier risk.
    return N*(earlier['pg12']-later['pg12']-2*SLOP)-tail_budget(tails,earlier['risk']+SLOP)

def weight_interval(rows,field):
    # Uniformly lower NLL + lambda * one measured latency, for lambda >= 0.
    # Return strict lower and upper bounds except zero if feasible there.
    lower=None
    upper=None
    for row in rows:
        dt=row[field]
        dn=row['pg12']
        if dt==0 and dn>=0:
            return {'nonempty':False}
        if dt>0:
            upper=min(upper,-dn/dt) if upper is not None else -dn/dt
        if dt<0:
            lower=max(lower,-dn/dt) if lower is not None else -dn/dt
    possible=upper is None or max(0,lower or 0)<upper
    return dict(nonempty=possible,strict_lower=lower,strict_upper=upper,zero_allowed=all(x['pg12']<0 for x in rows))

def summary(rows):
    out={}
    for col in ('pg11','pg12','risk','wall','cpu'):
        v=[r[col] for r in rows]
        out[col]=[average(v),min(v),max(v),sum(x<0 for x in v)]
    return out

def aggregate(inputs,source,geometry):
    n=len(inputs)
    tails=geometry['tail_lengths']
    data=[r['rows'] for r in inputs]
    models={}
    for key in GROUPS:
        g=[x[key] for x in data]
        stats=summary(g)
        for col in stats:
            stats[col].pop()
        models[key]=dict(summary=stats,pg11_better_than_older_bigram=sum(r['pg11_minus_older_bigram']<0 for r in g),
                         pg12_better_than_bigram=sum(r['pg12_minus_bigram']<0 for r in g),
                         mean_curve=[average(q) for q in zip(*(r['val'] for r in g))])
    same_updates={}
    for name in MODELS:
        same_updates[name]=dict(
            C25_minus_A100=[g[name+'.C']['val'][1]-g[name+'.A']['val'][4] for g in data],
            C25_minus_B100=[g[name+'.C']['val'][1]-g[name+'.B']['val'][4] for g in data],
            C50_minus_B100=[g[name+'.C']['val'][2]-g[name+'.B']['val'][4] for g in data],
            C_earliest_logged_big_step_below_B100=[
                next((step for step,v in zip(STEPS,g[name+'.C']['val']) if v<g[name+'.B']['val'][-1]),None)
                for g in data])
    paired_rows={}
    for name in MODELS:
        for k,l in ('BA','CB','CA'):
            values=[paired(g[name+'.'+k],g[name+'.'+l]) for g in data]
            paired_rows[name+'.'+k+'-'+l]=dict(per_seed=values,summary=summary(values),
                conditional_full_chunk_advantage_nats_lower=[superiority(g[name+'.'+l],g[name+'.'+k],tails) for g in data])
    for k in 'ABC':
        values=[paired(g['default.'+k],g['gru32.'+k]) for g in data]
        paired_rows['default-gru32.'+k]=dict(per_seed=values,summary=summary(values),
             conditional_full_chunk_advantage_nats_lower=[superiority(g['gru32.'+k],g['default.'+k],tails) for g in data])
    for obj in paired_rows.values():
        obj['one_time_weight_for_all']={field:weight_interval(obj['per_seed'],field) for field in ('cpu','wall')}
    # With add-alpha smoothing the probability of every target is at least
    # alpha/(train_pairs + 256*alpha) for a training-only bigram.
    alpha=source['bigram']['train_smoothing']
    cap=math.log((104061+256*alpha)/alpha)
    budget=sum(tails)*cap
    bg=source['bigram']['nll_nats_per_byte']
    bigram_vs_C={name:[(bg-g[name+'.C']['pg12']-2*SLOP)*N-budget for g in data] for name in MODELS}
    old_results=[r for x in inputs for r in x['upstream'].values()]
    shared={key:dict(exact_count=sum(r['exact'][key] for r in old_results),
                     max_abs_delta=max(abs(r['delta'][key]) for r in old_results))
            for key in old_results[0]['exact']}
    return dict(per_arm=models,validation_diagnostic=same_updates,differences=paired_rows,earlier_paired=shared,earlier_pairs=len(old_results),
                max_nll_and_risk_slack_per_model=SLOP,assumed_bigram_tail_cap_nats=budget,
                conditional_bigram_minus_C_full_lower_nats=bigram_vs_C,
                total_updates=sum(r['updates'] for g in data for r in g.values()),trials=8*n,
                selected_update_histogram=Counter(r['selected_update'] for g in data for r in g.values()),
                pg12_better_than_bigram=sum(r['pg12_minus_bigram']<0 for g in data for r in g.values()),
                pg11_better_than_older_bigram=sum(r['pg11_minus_older_bigram']<0 for g in data for r in g.values()),
                total_model_targets=8*n*T,paired_targets=n*T,total_script_wall=math.fsum(i['script_wall_s'] for i in inputs),
                total_fit_wall=math.fsum(i['fit_wall_s'] for i in inputs),total_fit_cpu=math.fsum(i['fit_cpu_s'] for i in inputs))

def report(seeds=SEEDS):
    source,wit,idx=read_input()
    records=[]
    selected_digests=set()
    initial_by_family={group:set() for group in GROUPS}
    checksums={}
    envs=[]
    geometries=[]
    for seed in seeds:
        data,wire_id=unpack(seed)
        checksums[seed]=wire_id
        status,geometry=verify_receipt(seed,data,source,wit,idx)
        for r in data['runs']:
            k=r['name']+'.'+r['mode']
            initial_by_family[k].add(r['initial'])
            selected_digests.add(r['final'])
        records.append(status)
        geometries.append(geometry)
        envs.append({k:data[k] for k in ('python','cpu','threads','torch','numpy')})
    need(records and all(v==geometries[0] for v in geometries) and all(x==envs[0] for x in envs),'common geometry and environment')
    need(all(len(values)==len(seeds) for values in initial_by_family.values()),'different seed initials')
    return dict(distinct_selected_fp32_strings=len(selected_digests),schema='P484-v1',fixed=PINS,receipts_base64_sha256=checksums,
                seeds=list(seeds),comparison_source=source['commit'],environment=envs[0],older_environment=source['limits']['packages'],
                complete=tuple(seeds)==SEEDS,per_seed=records,summary_fields=['mean','min','max'],
                difference_fields=['mean','min','max','negative_count'],pg12=geometries[0],pg11=dict(validation=V,test=S),
                pg12_bigram=source['bigram']['nll_nats_per_byte'],pg11_older_bigram=source['older']['p456']['bigram'],
                overall=aggregate(records,source,geometries[0]),new_blind_units=0)

if __name__=='__main__':
    print(json.dumps(report(),indent=2,sort_keys=True,allow_nan=False))
