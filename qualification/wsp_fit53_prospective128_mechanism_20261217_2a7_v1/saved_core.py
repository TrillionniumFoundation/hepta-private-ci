"""Saved-world arithmetic; no network, optimizer, draw or policy evaluation."""
from pathlib import Path
from fractions import Fraction as F
import ast,gzip,hashlib,io,json,math,tarfile
import numpy as np
INPUT=Path('/tmp/hepta-fresh-next-design-2a7-v1')
TERMINAL=(0,4,5)
LABELS=('STOP','WAIT','READ','REPAIR','SUBMIT_0','SUBMIT_1')
def sha(raw):return hashlib.sha256(raw).hexdigest()
def encode(value):
    if type(value) is F:return [hex(value.numerator),hex(value.denominator)]
    if isinstance(value,np.ndarray):return value.tolist()
    if isinstance(value,np.generic):return value.item()
    raise TypeError(type(value))
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False,default=encode).encode()
def unpack(value):return F(int(value[0],16),int(value[1],16))
def word(value):
    assert type(value) in (int,float) and math.isfinite(value)
    return F(float(value))
def exact(value):return {'exact':value,'value':float(value)}
def npz(raw):
    with np.load(io.BytesIO(raw),allow_pickle=False) as arrays:return {k:arrays[k].copy() for k in arrays.files}

def load_world(item,ledger):
    path=INPUT/'run'/item['path'];raw=path.read_bytes()
    assert len(raw)==item['bytes'] and sha(raw)==item['sha256']
    ledger.append({'path':str(path),'bytes':len(raw),'sha256':sha(raw)})
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as tar:
        members=tar.getmembers();assert len(members)==6 and all(m.isfile() for m in members)
        data={m.name:tar.extractfile(m).read() for m in members}
    manifest=json.loads(data['WORLD_CONTENT_MANIFEST.json'])
    assert set(data)=={r['path'] for r in manifest['files']}|{'WORLD_CONTENT_MANIFEST.json'}
    for row in manifest['files']:assert len(data[row['path']])==row['bytes'] and sha(data[row['path']])==row['sha256']
    inputs=json.loads(gzip.decompress(data['INPUTS.private.json.gz']))
    forward=npz(data['FULL_FORWARD.private.npz'])
    table=json.loads(gzip.decompress(data['EXACT_VALUE_TABLE.private.json.gz']))
    decoded=list(map(unpack,table['table']))
    indices=npz(data['EXACT_VALUE_INDICES.private.npz'])
    values={k:[decoded[int(i)] for i in row] for k,row in indices.items()}
    report=json.loads(data['WORLD_RESULT.private.json'])
    assert len(inputs['states'])==report['states'] and inputs['root']==report['root']
    laws={name:prepare(raw,inputs['states'],inputs['masks']) for name,raw in inputs['raw_laws'].items()}
    return inputs,forward,values,report,laws

def prepare(raw,states,masks):
    n=len(states);assert n==len(masks)==len(raw['edges'])==len(raw['terminal_rewards'])
    rewards=[tuple(map(word,row)) for row in raw['terminal_rewards']];edges=[]
    for i,rows in enumerate(raw['edges']):
        new={}
        for a in (1,2,3):
            row=rows[a-1]
            if not masks[i][a]:assert not row;continue
            total=sum((word(x[0]) for x in row),F(0));assert total>0
            new[a]=tuple((word(p)/total,ch,word(fee)) for p,ch,fee in row)
            assert all(p>=0 and fee>=0 and i<ch<n and states[ch]['tick']==states[i]['tick']+1 for p,ch,fee in new[a])
        edges.append(new)
    return {'n':n,'rewards':rewards,'edges':edges,'masks':masks}

def action_value(law,V,i,a):
    assert law['masks'][i][a]
    if a in TERMINAL:return law['rewards'][i][a]
    return sum((p*(V[ch]-fee) for p,ch,fee in law['edges'][i][a]),F(0))

def visit(law,actions,start,stop_when=None):
    mass=[F(0)]*law['n'];mass[start]=F(1);frontier=[];updates=0
    for i in range(start,law['n']):
        if not mass[i]:continue
        if stop_when is not None and stop_when(i):frontier.append((i,mass[i]));continue
        a=int(actions[i]);assert law['masks'][i][a]
        if a not in TERMINAL:
            for p,ch,_fee in law['edges'][i][a]:mass[ch]+=mass[i]*p;updates+=1
    return mass,frontier,updates

def decompose(law,actions,base_actions,base_values,candidate_values,states,start,cost):
    masses,_,updates=visit(law,actions,start)
    cost['occupancy_passes']=cost.get('occupancy_passes',0)+1
    cost['occupancy_edge_updates']=cost.get('occupancy_edge_updates',0)+updates
    positive=F(0);negative=F(0);rows=[]
    for i,mass in enumerate(masses):
        if not mass:continue
        a=int(actions[i]);advantage=action_value(law,base_values,i,a)-base_values[i];term=mass*advantage
        if term:
            positive+=max(term,F(0));negative+=min(term,F(0))
            rows.append({'state_index':i,'tick':states[i]['tick'],'action':a,'action_name':LABELS[a],
                'baseline_action':int(base_actions[i]),'baseline_action_name':LABELS[int(base_actions[i])],
                'visit_probability':mass,'baseline_advantage':advantage,'contribution':term,
                'saved_state_value_delta':candidate_values[i]-base_values[i]})
    delta=candidate_values[start]-base_values[start];assert positive+negative==delta
    return {'start':start,'delta':exact(delta),'positive_contributions':exact(positive),
        'negative_contributions':exact(negative),'nonzero_contribution_states':len(rows),
        'first_negative_advantage_tick':min((row['tick'] for row in rows if row['contribution']<0),default=None),
        'contributions':rows}

def public_features_factory():
    source=INPUT/'inputs/original_sources'
    def extract(name,namespace):
        raw=(source/name).read_bytes();tree=ast.parse(raw)
        nodes=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='public_features']
        assert len(nodes)==1 and not nodes[0].decorator_list
        exec(compile(ast.Module(body=nodes,type_ignores=[]),str(source/name),'exec'),namespace)
        return namespace['public_features']
    old=extract('legacy_task.py',{'np':np})
    return extract('joint_task.py',{'np':np,'legacy_public_features':old})

def feature_record(inputs,forward,index,feature_fn):
    public,state=inputs['public'],inputs['states'][index]
    pub=feature_fn(public,state);mass=forward['common_mass'][index];bank=forward['common_bank'][index]
    vector=np.r_[pub,mass,bank];assert vector.shape==(85,) and np.isfinite(vector).all()
    scores={}
    for arm in ['parent','reference_f32','v2_f32','robust_f32','raw_autograd_f32']:
        q=forward[arm+'__q'][index];a=int(forward[arm+'__actions'][index]);parent=int(forward['parent__actions'][index])
        scores[arm]={'action':a,'action_name':LABELS[a],'q':q.tolist(),
            'belief':float(forward[arm+'__belief'][index]),'logit':float(forward[arm+'__logit'][index]),
            'score_advantage_over_parent_action':float(q[a]-q[parent])}
    return {'state_index':index,'state':state,'public43':pub.tolist(),'mass33':mass.tolist(),
        'bank9':bank.tolist(),'feature85':vector.tolist(),'checkpoint_outputs':scores,
        'saved_terminal_posterior':{law:float(raw['posterior'][index]) for law,raw in inputs['raw_laws'].items()}}

def physical_summary(public):
    result={key:float(public[key]) for key in ['prior_distance','latency_price','repair_price','failure_probability']}
    for key in ['duration','reliability','read_price','read_delay','drive']:
        xs=public[key];result[key+'_mean']=sum(map(float,xs))/len(xs)
        result[key+'_min']=min(xs);result[key+'_max']=max(xs)
    result['duration_total']=sum(public['duration'])
    result['positive_drive_count']=sum(v>0 for v in public['drive'])
    result['long_read_delay_count']=sum(v==2 for v in public['read_delay'])
    return result
