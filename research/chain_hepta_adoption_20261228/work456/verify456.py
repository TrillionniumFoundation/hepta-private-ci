"""P456 read-only accounting. No book, weight, training or numerical dependencies."""
from pathlib import Path
import base64
import hashlib
import json
import math
import runpy
import statistics
import struct
import sys
import zlib

HERE=Path(__file__).resolve().parent
SEEDS=(2931,2932,2933)
RATES=(3,10)
GRID=[(s,r)for s in SEEDS for r in RATES]
PINS={
    'TRIAL456.md':'44710c4276a14d0924b92c01a6c547eeb3fdb1aa91f0f7d8f76643124fff6851',
    'matrix456.py':'51501a55c79e9bf94d974545a9ba60c34057209fda782c17a55906c7421103f0',
    '../work442/run442.py':'21c89d712a46888510835e7d942b32e43438efe80852c9e5c2b2d6abe001a69b',
    '../work451/verify451.py':'3d0738eb3272c95f0c10346bf2ca7523de006abfe9dda9e2317cb10a3f133f20',
    '../work450b/control447.b64':'7df95f8aada0988ad28e6c2dcc49e7609f8952bfa241b7c13cfbf18f96a3ef9b',
    '../work453/control442.b64':'138f02068c6a4f8b3237fd6f1b0b4b06984bf3a2a03a60b0d150b6e404bb0b9a'}
HASHES={
    2931:'65eb100c8376b53974b854fe2fc9d66ce8d4edff1e3f9a1babbabdb77f879233',
    2932:'767ecf48dc42395ae699db1a37512254a3827bbb0e7b19d30ea1323fed2df69a',
    2933:'b6cbb3b1a84c7360186019146b98a69eb63fb9f7028266dfe732b2f58639e706'}
META=('python','numpy','torch','threads','cpu','wall_ns')
SPLIT=(23552,86,23638)
STEPS=list(range(0,401,100))

def need(value,key):
    if not value:
        raise ValueError(key)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def load(raw):
    return json.loads(zlib.decompress(base64.b64decode(raw.strip(),validate=True)))

def fixed():
    files={p:(HERE/p).read_bytes()for p in PINS}
    need(all(sha(raw)==PINS[p]for p,raw in files.items()),'fixed sources')
    # Use only our standard-library P451 receipt arithmetic. Neither trainer is loaded.
    v=runpy.run_path(str(HERE/'../work451/verify451.py'))
    return v,load(files['../work453/control442.b64']),load(files['../work450b/control447.b64'])

def addresses(v,seed):
    a=v['schedule'](seed,400)
    count,_=v['support'](a)
    need(count['visits']==204800 and count['n']==104061,'budget')
    h=hashlib.sha256(b'PG11-position-v1\0'+bytes.fromhex(v['BODY']))
    for i,pos in enumerate(a):
        for j,n in enumerate(v['LENGTHS'][:8],1):
            if pos<n-64:
                h.update(struct.pack('>IBBII',1+i//8,i%8,j,pos,64))
                break
            pos-=n-64
        else:
            raise ValueError('chapter')
    return dict(n=len(a),distinct=len(set(a)),starts=count['starts'],locations=h.hexdigest(),
                prefixes=[v['tape'](a[:s*8])for s in STEPS[1:]],exposure=count['visit_histogram'],same_stream=True)

def groups(row):
    if 'test_groups'in row:
        g=row['test_groups']
    else:
        g=list(struct.unpack('>48f',base64.b64decode(row['sums_f32be'],validate=True)))
    need(len(g)==48 and all(math.isfinite(x) and x>=0 for x in g),'48 nonnegative sums')
    need(list(struct.unpack('>48f',struct.pack('>48f',*g)))==g,'binary32 sums')
    need(row['test']==[400,23638,370,math.fsum(g)/23638],'test sum')
    return g

def identifier(x):
    return isinstance(x,str) and len(x)==64 and bytes.fromhex(x).hex()==x

def summaries(g):
    return dict(complete_nll=math.fsum(g[:46])/23552,tails_nll=math.fsum(g[-2:])/86,
                nll=math.fsum(g)/23638)

def signs(x):
    return dict(negative=sum(t<0 for t in x),tie=sum(t==0 for t in x),positive=sum(t>0 for t in x))

def compare(g,h):
    need(len(g)==len(h)==48,'common coverage')
    d=[x-y for x,y in zip(g,h)]
    # Difference of the reported scores, with the reduction by groups checked separately.
    gs,hs=summaries(g),summaries(h)
    out={k:gs[k]-hs[k]for k in gs}
    need(abs(out['nll']-math.fsum(d)/23638)<1e-12,'paired difference')
    return dict(**out,complete_signs=signs(d[:46]),tail_signs=signs(d[-2:]))

def summarize(pairs):
    ds=[p['nll'] for p in pairs]
    need(len(ds)==3,'three matched seeds')
    return dict(mean=statistics.fmean(ds),median=statistics.median(ds),signs=signs(ds),by_seed=pairs)

def hcsn(row,key,ref,base):
    seed,milli=key
    old=(key==GRID[0])
    need(row.get('config',row.get('configuration'))==HASHES[seed],'seed config')
    need(row['engine']=='PCG64' and row['windows']==ref,'actual chapter locations')
    need([row[k] for k in ('steps','parameters','declared_updates')]==[400,25088,204800],'HCSN budget')
    need(row['finite_gradient'] is True and row['training_wall_ns']>0 and row['seconds']>0,'gradient/time')
    need(all(identifier(row[k])for k in ('initial','final','checkpoint')),'model ids')
    val=row['validation']
    need([r[:3]for r in val]==[[step,26149,410]for step in STEPS],'five validation points')
    need(all(len(r)==4 and math.isfinite(r[-1]) and r[-1]>=0 for r in val),'validation nll')
    need(min(val,key=lambda r:r[-1])[0]==row['selected'],'selection')
    train=row['validation_metrics']
    need([r[0]for r in train]==STEPS[1:] and all(len(r)==3 and all(math.isfinite(x) and x>=0 for x in r)
                                               for r in train),'training checkpoints')
    if not old:
        need(row['reload_ok'] and row['selected_digest']==row['test_start']==row['final'],'in-memory reload')
        for k in ('gradient','first_delta','selected_delta'):
            need(len(row[k])==3 and all(math.isfinite(x) and x>=0 for x in row[k]),k)
        need(min(row['gradient'])>0 and min(row['first_delta'])>0,'first gradient and first update')
        need(row['changed']==(row['selected']>0 and min(row['selected_delta'])>0),'selected update')
    g=groups(row)
    m=summaries(g)
    return dict(source='P453'if old else 'P456',seed=seed,milli=milli,validation=[r[3]for r in val],
                selected=row['selected'],group_changes=row['changed'],parameter_change=row['initial']!=row['final'],
                in_memory_reload_id_equal=row.get('reload_ok'),gradient_sq=row.get('gradient'),
                first_delta_sq=row.get('first_delta'),selected_delta_sq=row.get('selected_delta'),
                train_last_objective_and_preclip=train,seconds=row['seconds'],observed_ns=row['training_wall_ns'],
                minus_bigram=m['nll']-base,**m),g

def verify(raw):
    v,h0,gru=fixed()
    new=load(raw)
    need(len(raw.strip())+1<=16000 and new['script']==PINS['matrix456.py'] and new['schema']=='P456-v1','driver')
    need(new['plan']==PINS['TRIAL456.md'] and h0['script']==new['driver']==PINS['../work442/run442.py'],'protocol')
    need(h0['seed']==2931 and h0['stage']=='complete' and h0['removed'],'P453')
    need(gru['phase']=='complete' and gru['source']==v['BODY']==h0['book'],'GRU book')
    need(sha(b''.join(bytes.fromhex(x)for x in gru['chapters']))==h0['chapters'],'chapter agreement')
    need([r['spec']for r in gru['runs']]==v['LOCKED'],'GRU registration')
    same=('source_count','source_bytes','pins','book','chapters','protocol','arm','threads','deterministic')
    env=lambda d:{k:d[k]for k in META if k in d}
    result=dict(schema='P456-review-v1',receipt=sha(raw.strip()),encoded_bytes=len(raw.strip()),
                trials_planned=5,stage=new['stage'],environment=dict(P447=env(gru),P453=env(h0),P456=env(new)),
                group_targets=[23552,86],test_targets=23638,novel_blind_clusters=0)
    fresh=new['runs']
    keys=[(r['seed'],r['milli'])for r in fresh]
    need(keys==GRID[1:len(fresh)+1],'fixed grid order')
    if new['stage']!='complete' or len(fresh)!=5 or 'error'in new or any('error'in r for r in fresh):
        result.update(complete=False,error=new.get('error'),statuses=[
            dict(seed=s,milli=m,status=('unreported'if i>=len(fresh) else fresh[i].get('error','recorded')))
            for i,(s,m)in enumerate(GRID[1:])])
        return result
    need(new['removed'] and all(new[k]==h0[k]for k in same),'same HCSN inputs')
    need(sum(r['training_wall_ns']for r in fresh)<=new['wall_ns'],'local timing')
    base=gru['bigram']
    obs={s:addresses(v,s)for s in SEEDS}
    h=[h0]+fresh
    g=gru['runs'][:6]
    left,right,hs,gs,issues=[],[],[],[],[]
    for i,(key,a,b) in enumerate(zip(GRID,h,g)):
        seed,milli=key
        z=v['training'](b,base)
        need(b['spec']==[seed,32,400,100,milli] and b['starts']==obs[seed]['starts'] and
             b['visits']==obs[seed]['exposure'],'GRU support')
        left.append(dict(seed=seed,milli=milli,selected=z['selected'],validation=[r[1]for r in z['validation']],
                         minus_bigram=z['nll_minus_bigram'],**summaries(b['test']['groups'])))
        gs.append(b['test']['groups'])
        try:
            H,sums=hcsn(a,key,obs[seed],base)
            right.append(H)
            hs.append(sums)
        except ValueError as exc:
            issues.append(dict(seed=seed,milli=milli,issue=str(exc)))
    result.update(windows=[dict(seed=s,targets_seen=sum(obs[s]['exposure'][1:]),**obs[s])for s in SEEDS],
                  HCSN=right,GRU=left,bigram=base,issues=issues,parameters=dict(GRU=29312,HCSN=25088))
    if issues:
        return dict(result,complete=False)
    equality=[]
    for i in (0,2,4):
        eq=dict(seed=SEEDS[i//2],HCSN_initial=h[i]['initial']==h[i+1]['initial'],
                HCSN_val0=right[i]['validation'][0]==right[i+1]['validation'][0],
                GRU_initial=g[i]['prefix']==g[i+1]['prefix'],
                GRU_val0=left[i]['validation'][0]==left[i+1]['validation'][0],
                HCSN_gradient_equal=None if i==0 else h[i]['gradient']==h[i+1]['gradient'])
        if any(x is False for x in eq.values()):
            issues.append(dict(seed=eq['seed'],issue='same-seed conditions'))
        equality.append(eq)
    if issues:
        return dict(result,complete=False,equality=equality)
    slopes={}
    anchor={}
    for model,group,rows in [('GRU',gs,left),('HCSN',hs,right)]:
        slopes[model]=summarize([dict(seed=GRID[i][0],**compare(group[i],group[i+1]))for i in (0,2,4)])
        anchor[model]=[dict(milli=milli,mean_nll=statistics.fmean(r['nll']for r in rows[j::2]),
                            minus_bigram_signs=signs([r['minus_bigram'] for r in rows[j::2]]))
                        for j,milli in enumerate(RATES)]
    pairs=[dict(milli=milli,**summarize([dict(seed=GRID[i][0],**compare(gs[i],hs[i]))
                    for i in range(j,6,2)]))for j,milli in enumerate(RATES)]
    return dict(result,complete=True,equality=equality,GRU_minus_HCSN=pairs,lr003_minus_lr010=slopes,reference=anchor)

if __name__=='__main__':
    path=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'matrix456.b64'
    print(json.dumps(verify(path.read_bytes()),sort_keys=True,indent=2,allow_nan=False))
