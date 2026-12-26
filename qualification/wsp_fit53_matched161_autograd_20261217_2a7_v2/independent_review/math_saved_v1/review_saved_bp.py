#!/usr/bin/env python3
"""Independent saved-evidence audit. No Actor, value DP, training or world generation.

All values are read before checking Bellman equations; no state value is
constructed by recurrence. NumPy is used only to decode arrays and compare
saved numeric words. This script imports no project modules.
"""
from pathlib import Path
from fractions import Fraction as F
import argparse,gzip,hashlib,io,json,math,os,struct,sys,time,traceback
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np

PROTOCOL_SHA='b9908e6b5b702836e787316c2d07e22ca7945b97657f35cbfedfe7418c194b78'
INPUT_SHA='b7195f6183e758e57e4febcb9bd4c49ddaefe81c05242a4208ecb12be7cdc796'
LAWS=('independent','learned')
TERMINAL=(0,4,5)
TAGS=('bp01','bp02','bp03','bp04','directA3')
COUNT={'new_Actor':0,'new_represent':0,'new_value_DP':0,'new_solver':0,
       'new_backward':0,'new_worlds':0,'entropy':0,'saved_argmax':0,
       'saved_Bellman_substitutions':0,'saved_state_comparisons':0,
       'Boolean_reachability':0,'teacher_advantages':0,'actual_margin_comparisons':0}

def need(ok,what):
    if not ok:raise ValueError(what)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def hx(v):return [hex(v.numerator),hex(v.denominator)]
def ex(v):
    if isinstance(v,dict):v=v['exact']
    if isinstance(v,(list,tuple)):
        need(len(v)==2 and all(type(t) is str for t in v),'hex Fraction pair')
        return F(int(v[0],16),int(v[1],16))
    return F(v)
def numeric(x):
    need(type(x) in (int,float) and math.isfinite(x),'finite binary64 law word')
    y=float(x);need(type(x) is not int or int(y)==x,'lossless law integer conversion')
    return F(y)
def stat(v):return {'exact':hx(v),'value':float(v)}
def jsonable(x):
    if type(x) is F:return hx(x)
    if isinstance(x,np.generic):return x.item()
    raise TypeError(type(x))
def save(out,name,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False,default=jsonable)+'\n').encode()
    with (out/name).open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return {'path':name,'bytes':len(raw),'sha256':sha(raw)}

class Reader:
    def __init__(self,root,manifest,manifest_sha):
        self.root=root.resolve();self.pins={};self.ledger={}
        raw=(self.root/'PROTOCOL_FROZEN.json').read_bytes()
        need(sha(raw)==PROTOCOL_SHA,'frozen protocol');self.protocol=json.loads(raw)
        self.add('PROTOCOL_FROZEN.json',PROTOCOL_SHA,len(raw))
        raw=(self.root/'INPUT_MANIFEST.json').read_bytes();need(sha(raw)==INPUT_SHA,'frozen inputs')
        inputs=json.loads(raw)['files'];need(len(inputs)==501,'all 501 frozen inputs')
        self.add('INPUT_MANIFEST.json',INPUT_SHA,len(raw))
        raw=manifest.read_bytes();need(sha(raw)==manifest_sha,'sealed output manifest identity')
        obj=json.loads(raw);rows=obj['files'] if isinstance(obj,dict) else obj
        need(type(rows) is list,'output manifest rows')
        self.output_manifest={'path':str(manifest),'bytes':len(raw),'sha256':manifest_sha,'files':len(rows)}
        for row in inputs+rows:self.add(row['path'],row['sha256'],row['bytes'])
        for group in ('source_pins','declaration_pins'):
            for rel,pin in self.protocol[group].items():self.add(rel,pin,None)
        self.initial_pin_count=len(self.pins)
    def add(self,rel,pin,size):
        p=Path(rel);need(not p.is_absolute() and '..' not in p.parts,'relative manifest path')
        rel=str(p)
        if rel in self.pins:
            old=self.pins[rel];need(old['sha256']==pin,'consistent duplicate pin '+rel)
            need(size is None or old['bytes'] is None or size==old['bytes'],'consistent duplicate size')
            if old['bytes'] is None:old['bytes']=size
        else:self.pins[rel]={'sha256':pin,'bytes':size}
    def read(self,rel,role='saved-evidence'):
        rel=str(Path(rel));need(rel in self.pins,'manifest-bound read '+rel)
        p=self.root/rel;need(p.resolve().is_relative_to(self.root) and p.is_file(),'contained file '+rel)
        a=p.stat();raw=p.read_bytes();b=p.stat()
        need((a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),'stable read '+rel)
        pin=self.pins[rel];h=sha(raw)
        need(h==pin['sha256'] and (pin['bytes'] is None or len(raw)==pin['bytes']),'byte identity '+rel)
        row=self.ledger.setdefault(rel,{'path':rel,'bytes':len(raw),'sha256':h,'reads':0,'roles':[]})
        row['reads']+=1
        if role not in row['roles']:row['roles'].append(role)
        return raw
    def obj(self,rel):
        raw=self.read(rel);return json.loads(gzip.decompress(raw) if str(rel).endswith('.gz') else raw)
    def arrays(self,rel):
        with np.load(io.BytesIO(self.read(rel)),allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}
    def verify_all(self):
        for rel in sorted(self.pins):self.read(rel,'complete-manifest-byte-check')

def decode_checkpoint(raw):
    need(len(raw)>=8,'complete checkpoint header');length=struct.unpack('<Q',raw[:8])[0]
    need(0<length<=4096 and 8+length<=len(raw),'bounded checkpoint header')
    def unique(pairs):
        result={}
        for k,v in pairs:need(k not in result,'unique checkpoint JSON field');result[k]=v
        return result
    header=json.loads(raw[8:8+length],object_pairs_hook=unique)
    shapes=(('w1',(48,85)),('b1',(48,)),('w2',(4,48)),('b2',(4,)))
    need(set(header)=={'network.'+k for k,_ in shapes},'four complete tensors')
    network={};offset=0
    for key,shape in shapes:
        count=math.prod(shape);h=header['network.'+key]
        need(h=={'dtype':'F32','shape':list(shape),'data_offsets':[offset,offset+4*count]},'canonical tensor '+key)
        a=np.frombuffer(raw,dtype='<f4',count=count,offset=8+length+offset).copy().reshape(shape)
        need(np.isfinite(a).all(),'finite complete tensor');network[key]=a;offset+=4*count
    need(8+length+offset==len(raw) and offset==4324*4,'complete payload and no trailing bytes')
    return network
def head(network):
    return np.c_[network['w2'].astype(np.float64),network['b2'].astype(np.float64)].reshape(-1)
def get_values(obj,n):
    need(obj['encoding']=='hex rational table and full integer indices','saved value format')
    table=list(map(ex,obj['table']));need(set(obj['indices'])==set(LAWS),'both saved laws')
    out={}
    for law,indices in obj['indices'].items():
        need(len(indices)==n and all(type(i) is int and 0<=i<len(table) for i in indices),'full saved indices')
        out[law]=[table[i] for i in indices]
    return out

def check_argmax(q,actions,masks,label):
    n=len(masks);need(q.shape==(n,6) and actions.shape==(n,) and actions.dtype.kind in 'iu' and np.isfinite(q).all(),'saved action dimensions '+label)
    found=[]
    for i,mask in enumerate(masks):
        legal=[a for a in range(6) if mask[a]];need(legal,'nonempty legal mask')
        winner=max(legal,key=lambda a:float(q[i,a]))
        need(int(actions[i])==winner,'first legal argmax '+label+':'+str(i))
        found.append(winner)
    COUNT['saved_argmax']+=n
    return found

def law_words(w,law):
    raw=w['raw_laws'][law];n=len(w['states']);need(len(raw['edges'])==len(raw['terminal_rewards'])==n,'complete raw law')
    rewards=[];edges=[]
    for i in range(n):
        need(len(raw['terminal_rewards'][i])==6 and len(raw['edges'][i])==3,'six-score/three-continuation axes')
        rewards.append(list(map(numeric,raw['terminal_rewards'][i])));action_rows={}
        for a in (1,2,3):
            row=raw['edges'][i][a-1]
            if not w['masks'][i][a]:need(not row,'illegal empty edges');continue
            need(0<len(row)<=64,'bounded legal edge row');parts=[]
            for p,child,fee in row:
                p,fee=numeric(p),numeric(fee)
                need(p>=0 and fee>=0 and type(child) is int and i<child<n,'nonnegative forward DAG edge')
                need(w['states'][child]['tick']==w['states'][i]['tick']+1,'one-layer original edge')
                parts.append((p,child,fee))
            total=sum((p for p,_,_ in parts),F(0));need(total>0,'positive raw mass')
            action_rows[a]=(total,parts)
        edges.append(action_rows)
    return rewards,edges
def action_backup(law,values,i,action):
    rewards,edges=law
    if action in TERMINAL:return rewards[i][action]
    total,parts=edges[i][action]
    return sum((p*(values[ch]-fee) for p,ch,fee in parts),F(0))/total
def check_bellman(law,actions,values,label):
    need(len(actions)==len(values)==len(law[0]),'full value row '+label)
    for i,action in enumerate(actions):
        if action in TERMINAL:need(values[i]==law[0][i][action],'saved terminal equality '+label+':'+str(i))
        else:
            total,parts=law[1][i][action]
            rhs=sum((p*(values[ch]-fee) for p,ch,fee in parts),F(0))
            need(total*values[i]==rhs,'saved Bellman substitution '+label+':'+str(i))
        COUNT['saved_Bellman_substitutions']+=1
def reach(law,actions,root):
    seen={root};stack=[root]
    while stack:
        i=stack.pop();a=actions[i]
        if a in TERMINAL:continue
        for p,ch,_ in law[1][i][a][1]:
            if p>0 and ch not in seen:seen.add(ch);stack.append(ch)
    COUNT['Boolean_reachability']+=1
    return sorted(seen)
def delta(values,baseline,root):
    diffs=[v-b for v,b in zip(values,baseline)];COUNT['saved_state_comparisons']+=len(diffs)
    return {'negative_states':sum(d<0 for d in diffs),'positive_states':sum(d>0 for d in diffs),
            'equal_states':sum(d==0 for d in diffs),'minimum_delta':min(diffs),'root_delta':diffs[root]}
def check_delta(saved,actual):
    for key in ('negative_states','positive_states'):need(saved[key]==actual[key],'saved state count '+key)
    for key in ('minimum_delta','root_delta'):need(ex(saved[key])==actual[key],'saved exact '+key)
def new_ce():
    return {'counterexamples':[],'reachable':[],'negative_on_actual_law_reach':{l:0 for l in LAWS},
            'negative_on_union_reach':{l:0 for l in LAWS},'new_policy_value_evaluations':0}

def add_ce(result,w,lawdata,actions,teachers):
    reaches={l:reach(lawdata[l],actions,w['root']) for l in LAWS}
    sets={l:set(reaches[l]) for l in LAWS};union=sorted(set.union(*sets.values()))
    result['reachable'].append({'world':w['key'],'per_law':reaches,'union':union})
    for i in union:
        adv={l:action_backup(lawdata[l],teachers[l],i,actions[i])-teachers[l][i] for l in LAWS}
        COUNT['teacher_advantages']+=2
        for l in LAWS:
            result['negative_on_union_reach'][l]+=adv[l]<0
            result['negative_on_actual_law_reach'][l]+=(i in sets[l] and adv[l]<0)
        if any(v<0 for v in adv.values()):
            result['counterexamples'].append({'world':w['key'],'state':i,
                'global_state':w['offset']+i,'action':actions[i],
                'reachable':{l:i in sets[l] for l in LAWS},
                'teacher_advantages':{l:stat(adv[l]) for l in LAWS}})

def empty_summary():
    return {'root_below_floor':0,'root_below_parent':0,'root_below_initial_robust':0,
            'states_below_parent':0,'states_below_initial_robust':0,'worlds':0,
            'root_delta_parent_sum':F(0),'root_delta_robust_sum':F(0),'root_value_sum':F(0)}
def merge_summary(s,v,floor,baselines,root):
    comparisons={name:delta(v,row,root) for name,row in baselines.items()}
    s['worlds']+=1;s['root_value_sum']+=v[root];s['root_below_floor']+=v[root]<floor
    for base,key in (('parent','parent'),('robust_f32','initial_robust')):
        s['root_below_'+key]+=comparisons[base]['root_delta']<0
        s['states_below_'+key]+=comparisons[base]['negative_states']
    s['root_delta_parent_sum']+=comparisons['parent']['root_delta']
    s['root_delta_robust_sum']+=comparisons['robust_f32']['root_delta']
    return comparisons
def finish_summary(s):
    n=s['worlds'];need(n>0,'nonempty stratum')
    return {k:v for k,v in s.items() if not k.endswith('_sum')}| {
        'mean_root_delta_parent':stat(s['root_delta_parent_sum']/n),
        'mean_root_delta_initial_robust':stat(s['root_delta_robust_sum']/n),
        'mean_root_value':stat(s['root_value_sum']/n)}
def check_summary(saved,actual):
    for k in ('root_below_floor','root_below_parent','root_below_initial_robust',
              'states_below_parent','states_below_initial_robust','worlds'):
        need(saved[k]==actual[k],'stratum summary '+k)
    for k in ('mean_root_delta_parent','mean_root_delta_initial_robust'):
        need(ex(saved[k])==ex(actual[k]),'stratum exact mean '+k)

def check_selected_groups(reader,directory,payload,H,info,q_by_global,network,R_network,P_network):
    ids=payload['ids'];need(ids==sorted(set(ids)),'canonical cumulative constraint ids')
    train=reader.arrays(directory+'/train_inputs/REPRESENTATIONS.npz')
    masks=np.asarray([info[g]['mask'] for g in ids],bool)
    need(set(train)=={'hidden49','masks'} and train['hidden49'].dtype==np.float64,'train representation schema')
    need(np.array_equal(train['hidden49'],H[ids]) and train['hidden49'].tobytes()==H[ids].tobytes(),'unchanged original selected H')
    need(np.array_equal(train['masks'],masks),'selected masks')
    need(reader.obj(directory+'/train_inputs/GROUPS.json')=={
        'choices':payload['choices'],'comparison_constraints':payload['comparison_constraints']},'training semantic choices')
    rh=reader.arrays(directory+'/train_inputs/R_HEAD.npz')
    need(set(rh)=={'head'} and rh['head'].shape==(4,49) and rh['head'].tobytes()==head(R_network).reshape(4,49).tobytes(),'each training starts at R')
    groups={}
    for local,g in enumerate(ids):
        row=info[g];key=sha(H[g].tobytes()+np.asarray(row['mask'],bool).tobytes())
        if key not in groups:
            groups[key]={'members':[],'global_members':[],'safe':set(row['safe']),'q':row['robust_q']}
        group=groups[key];group['members'].append(local);group['global_members'].append(g);group['safe']&=set(row['safe'])
        need(group['q'].tobytes()==row['robust_q'].tobytes(),'equal source aliases include scores')
    choices=[];witness_map={};margins=[];unsafe_states=[];comparison_constraints=0
    for key,group in groups.items():
        safe=sorted(group['safe']);need(safe,'nonempty common alias safe set')
        first=group['global_members'][0];mask=info[first]['mask'];eligible=safe.copy()
        if 0 in eligible and mask[4] and mask[5] and 4 not in safe and 5 not in safe:eligible.remove(0)
        need(eligible,'positive margin domain excludes STOP-only obstruction')
        witness=max(eligible,key=lambda a:float(group['q'][a]));witness_map[key]=witness
        comparison_constraints+=sum(mask)-len(safe)
        choices.append({'group':len(choices),'members':group['members'],'global_members':group['global_members'],
                        'safe':safe,'witness':witness,'key_sha256':key})
        for g in group['global_members']:
            q=q_by_global[g];legal=[a for a in range(6) if info[g]['mask'][a]]
            if max(legal,key=lambda a:float(q[a])) not in safe:unsafe_states.append(g)
            for a in legal:
                if a in safe:continue
                margins.append(F(float(q[witness]))-F(float(q[a])));COUNT['actual_margin_comparisons']+=1
    need(choices==payload['choices'] and witness_map==payload['witness_map'],'independent fixed witnesses and aliases')
    need(comparison_constraints==payload['comparison_constraints'],'semantic comparison count')
    need(payload['total_constraints']==comparison_constraints+2*len(choices)+1,'total constraint count')
    expected_states=[info[g]['state_record'] for g in ids]
    need(payload['states']==expected_states,'exact safe sets and teacher advantages')
    actual=reader.obj(directory+'/ACTUAL_MARGIN.json')
    minimum=min(margins) if margins else None
    margin_pass=bool(margins) and minimum>=F(1,2**15) and not unsafe_states
    need(actual['comparisons']==len(margins) and actual['unsafe_selected_states']==unsafe_states
         and actual['pass']==margin_pass,'actual saved margin gate')
    need((actual['minimum_exact'] is None and minimum is None) or ex(actual['minimum_exact'])==minimum,'actual margin value')
    delta_R=[F(float(x))-F(float(y)) for x,y in zip(head(network),head(R_network))]
    sq=sum((d*d for d in delta_R),F(0))
    trusts=[abs(sum((F(float(x))*d for x,d in zip(H[group['global_members'][0]],delta_R[147:])),F(0))) for group in choices]
    max_trust=max(trusts) if trusts else F(0)
    region=reader.obj(directory+'/ROUNDED_REGION_EXACT.json');region_pass=sq<=16 and max_trust<=1
    need(ex(region['squared_norm_from_R'])==sq and ex(region['maximum_selected_group_belief_trust'])==max_trust
         and region['groups']==len(choices) and region['pass']==region_pass,'exact rounded region')
    theta=reader.arrays(directory+'/train/CANDIDATE_HEAD_FROZEN.npz')
    need(set(theta)=={'theta'} and theta['theta'].shape==(4,49) and theta['theta'].dtype==np.float64
         and np.isfinite(theta['theta']).all(),'finite fixed raw endpoint')
    need(theta['theta'].astype('<f4').tobytes()==head(network).reshape(4,49).astype('<f4').tobytes(),'single full-head F32 rounding')
    freeze=reader.obj(directory+'/CANDIDATE_FREEZE.json')
    error=max(abs(F(float(a))-F(float(b))) for a,b in zip(head(network),theta['theta'].reshape(-1)))
    need(ex(freeze['maximum_actual_rounding_error'])==error,'actual rounding error')
    sqP=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(head(network),head(P_network))),F(0))
    return {'selected_states':len(ids),'groups':len(choices),'comparison_constraints':comparison_constraints,
            'actual_comparisons':len(margins),'minimum_actual_margin':None if minimum is None else stat(minimum),
            'actual_margin_pass':margin_pass,'rounded_region_pass':region_pass,
            'head_squared_norm_from_R':stat(sq),'head_l2_from_R':math.sqrt(float(sq)),
            'head_squared_norm_from_parent':stat(sqP),'maximum_selected_belief_trust':stat(max_trust),
            'strict_F32_storage_not_F32_execution':True}

def audit(reader):
    p=reader.protocol
    need(p['new_alpha']==0 and p['limits']['candidates_per_arm']==4,'fixed BP scope')
    index=reader.obj('SANITIZED_WORLD_INDEX.json')
    need(index['world_count']==161 and index['states']==71433 and index['new_worlds']==0,'frozen exposed design')
    scope=reader.obj('WORLD_SCOPE.json')['worlds'];need(len(scope)==161,'world scope')
    arm=reader.obj('output/ARM_RESULT.json');result=reader.obj('output/RESULT.json')
    need(result['status']=='completed' and result['arm']==arm and result['migration_pass'],'completed migration/arm identity')
    need(len(arm['attempts'])==4,'all four complete BP endpoints')
    final=reader.obj('output/BP_FINALIZATION.json')
    need(final['candidate_selection_is_final'] and not final['further_training_or_CE_updates_permitted'],'fixed pre-A3 selection')
    need(sha(reader.read('output/ARM_RESULT.json'))==final['ARM_RESULT_sha256'],'frozen selection SHA')
    for row in final['all_existing_BP_and_migration_files']:
        raw=reader.read('output/'+row['path'],'pre-A3-finalization-binding')
        need((len(raw),sha(raw))==(row['bytes'],row['sha256']),'BP file unchanged after A3')
    a3report=reader.obj('output/same_platform_directA3/RESULT.json')
    need(a3report['status']=='completed' and a3report['selection_or_training_effect'] is False,'complete nonselective A3')
    need(a3report['BP_FINALIZATION_sha256']==sha(reader.read('output/BP_FINALIZATION.json')),'A3 finalization binding')
    networks={}
    for tag,path in [('parent','inputs/models/parent.safetensors'),
                     ('robust_f32','inputs/models/robust_f32.safetensors'),
                     ('directA3','inputs/eval_only/directA3.safetensors')]:
        raw=reader.read(path,'complete-checkpoint-decode-only');key='directA3_eval_only' if tag=='directA3' else tag
        need(sha(raw)==p['model_sha256'][key],'checkpoint protocol pin')
        networks[tag]=decode_checkpoint(raw)
    directories={tag:'output/candidate_'+str(i).zfill(2) for i,tag in enumerate(TAGS[:4],1)}
    directories['directA3']='output/same_platform_directA3'
    payloads={};selected=set()
    for i,tag in enumerate(TAGS[:4],1):
        d=directories[tag];raw=reader.read(d+'/CANDIDATE_FROZEN.safetensors','complete-candidate-decode-only')
        networks[tag]=decode_checkpoint(raw)
        frozen=reader.obj(d+'/CANDIDATE_FREEZE.json')
        need((len(raw),sha(raw))==(frozen['bytes'],frozen['sha256']),'full candidate freeze identity')
        need(arm['attempts'][i-1]['round']==i and arm['attempts'][i-1]['candidate_freeze']==frozen,'ordered raw endpoint')
        payloads[tag]=reader.obj(d+'/STATE_CONSTRAINTS.private.json.gz');selected.update(payloads[tag]['ids'])
    for tag in TAGS:
        for key in ('w1','b1'):need(networks[tag][key].tobytes()==networks['robust_f32'][key].tobytes(),'fixed R body '+tag)
    Hs=reader.arrays('inputs/FIXED_HIDDEN49.private.npz')
    need(set(Hs)=={'hidden49'},'complete frozen H49 schema');H=Hs['hidden49']
    need(H.shape==(71433,49) and H.dtype==np.float64 and np.isfinite(H).all(),'frozen hidden dimensions')
    need(np.all(np.abs(H)<=1) and np.all(H[:,-1]==1),'bounded frozen hidden and bias')
    quality={tag:reader.obj(directories[tag]+'/replay/FULL_REPLAY_RESULT.json') for tag in TAGS}
    quality_rows={tag:{r['world']:r for r in q['worlds']} for tag,q in quality.items()}
    for tag in TAGS:need(len(quality_rows[tag])==161,'complete saved world report '+tag)
    summaries={tag:{s:{l:empty_summary() for l in LAWS} for s in ('old33','new128')} for tag in TAGS}
    root_sums={tag:{s:{l:F(0) for l in LAWS} for s in ('old33','new128')} for tag in ('parent','robust_f32')}
    comparison_rows=[];ce=[new_ce() for _ in range(5)]
    selected_info={};selected_scores={tag:{} for tag in TAGS[:4]};offset=0
    migration_fields={};migration_action_mismatches={'parent':0,'robust_f32':0}
    def near(name,actual,saved):
        a=np.asarray(actual,np.float64);b=np.asarray(saved,np.float64)
        need(a.shape==b.shape and np.isfinite(a).all() and np.isfinite(b).all(),'migration finite shapes '+name)
        diff=np.abs(a-b);tol=2**-40
        need(not np.any(diff>tol),'migration absolute bound '+name)
        flat_a=a.reshape(-1);flat_b=b.reshape(-1)
        for j in np.flatnonzero(diff.reshape(-1)==tol):
            need(abs(F(float(flat_a[j]))-F(float(flat_b[j])))<=F(1,2**40),'exact migration boundary')
        row=migration_fields.setdefault(name,{'words':0,'different_words':0,'maximum_float_absolute_difference':0.})
        row['words']+=a.size;row['different_words']+=int(np.sum(a.view(np.uint64)!=b.view(np.uint64)))
        row['maximum_float_absolute_difference']=max(row['maximum_float_absolute_difference'],float(diff.max()) if diff.size else 0.)
    for item,declared in zip(index['worlds'],scope):
        key=item['key'];base='inputs/worlds/'+key+'/'
        w=reader.obj(base+'WORLD.private.json.gz');n=len(w['states'])
        identity=sha(canonical({k:w[k] for k in ('public','states','masks','root','raw_laws')}))
        actual={'key':key,'stratum':item['stratum'],'states':n,'offset':offset,'root':w['root'],'state_mask_law_identity':identity}
        need(actual==declared and (n,offset,w['root'],identity)==(item['states'],item['offset'],item['root'],item['state_mask_law_identity']),'full frozen world identity '+key)
        need(len(w['masks'])==n and all(len(m)==6 and all(type(t) is bool for t in m) and any(m) for m in w['masks']),'full masks')
        w.update(key=key,offset=offset,stratum=item['stratum']);offset+=n
        b=reader.arrays(base+'BASELINES.private.npz');v=reader.obj(base+'VALUES.private.json.gz')
        values={l:{name:list(map(F,row)) for name,row in v[l].items()} for l in LAWS}
        actions={}
        actions['parent']=check_argmax(b['parent_q'],b['parent_actions'],w['masks'],key+'/sourceP')
        actions['robust_f32']=check_argmax(b['robust_q'],b['robust_actions'],w['masks'],key+'/sourceR')
        laws={l:law_words(w,l) for l in LAWS}
        teachers={l:values[l]['parent'] if values[l]['parent'][w['root']]>values[l]['robust_f32'][w['root']] else values[l]['robust_f32'] for l in LAWS}
        for l in LAWS:
            need(set(values[l])=={'parent','robust_f32'},'baseline roles only')
            for name in ('parent','robust_f32'):
                check_bellman(laws[l],actions[name],values[l][name],key+'/'+l+'/'+name)
                root_sums[name][w['stratum']][l]+=values[l][name][w['root']]
        migrated=reader.arrays('output/migration/'+key+'.npz')
        for name,qkey,actionkey in [('parent','parent_q','parent_actions'),('robust_f32','robust_q','robust_f32_actions')]:
            aa=check_argmax(migrated[qkey],migrated[actionkey],w['masks'],key+'/migration/'+name)
            mismatch=sum(a!=old for a,old in zip(aa,actions[name]));migration_action_mismatches[name]+=mismatch
            need(mismatch==0,'same full baseline policy on target platform')
            near(name+'_q',migrated[qkey],b[qkey])
        for name,saved_name in [('belief','robust_belief'),('logit','robust_logit'),('mass','mass'),('bank','bank')]:
            near('robust_'+name,migrated[name],b[saved_name])
        near('hidden49',migrated['target_hidden49'],H[w['offset']:w['offset']+n])
        add_ce(ce[0],w,laws,actions['robust_f32'],teachers)
        endpoint_values={}
        for j,tag in enumerate(TAGS):
            rel=directories[tag]+'/replay/'+key;record=reader.arrays(rel+'.npz')
            need(set(record)=={'q','belief','logit','actions'},'saved endpoint arrays '+tag)
            need(record['belief'].shape==(n,) and record['logit'].shape==(n,)
                 and np.isfinite(record['belief']).all() and np.isfinite(record['logit']).all(),'finite belief/logit')
            need(np.all(record['q'][:,0]==0) and np.all((record['belief']>=0)&(record['belief']<=1)),'original score and belief domain')
            aa=check_argmax(record['q'],record['actions'],w['masks'],key+'/'+tag)
            vv=get_values(reader.obj(rel+'.values.private.json.gz'),n);endpoint_values[tag]=vv
            row=quality_rows[tag][key]
            need(row['stratum']==w['stratum'] and row['states']==n,'saved report scope')
            need(row['action_changes_from_initial_robust']==sum(a!=r for a,r in zip(aa,actions['robust_f32'])),'full action-change count')
            for l in LAWS:
                check_bellman(laws[l],aa,vv[l],key+'/'+l+'/'+tag)
                floor=max(values[l]['parent'][w['root']],values[l]['robust_f32'][w['root']])
                comparisons=merge_summary(summaries[tag][w['stratum']][l],vv[l],floor,values[l],w['root'])
                saved=row['laws'][l]
                need(ex(saved['root_value'])==vv[l][w['root']] and ex(saved['root_floor_delta'])==vv[l][w['root']]-floor,'root exact value/floor')
                for name in ('parent','robust_f32'):check_delta(saved['baselines'][name],comparisons[name])
            if j<4:
                add_ce(ce[j+1],w,laws,aa,teachers)
                for i in range(n):
                    g=w['offset']+i
                    if g in selected:selected_scores[tag][g]=record['q'][i].copy()
        pair={}
        for l in LAWS:
            pair[l]=delta(endpoint_values['bp04'][l],endpoint_values['directA3'][l],w['root'])
        comparison_rows.append({'world':key,'stratum':w['stratum'],'laws':pair})
        for i in range(n):
            g=w['offset']+i
            if g not in selected:continue
            safe=[];advances=[]
            for a in range(6):
                if not w['masks'][i][a]:continue
                adv={l:action_backup(laws[l],teachers[l],i,a)-teachers[l][i] for l in LAWS}
                COUNT['teacher_advantages']+=2
                if all(v>=0 for v in adv.values()):safe.append(a)
                advances.append({'action':a,'advantage':{l:stat(adv[l]) for l in LAWS}})
            state={'global_state':g,'world':key,'state':i,'safe':safe,'advantages':advances}
            selected_info[g]={'mask':w['masks'][i],'safe':safe,'robust_q':b['robust_q'][i].copy(),'state_record':state}
    need(offset==71433 and set(selected_info)==selected,'complete selected and world extent')

    migration=reader.obj('output/MIGRATION_RESULT.json')
    need(migration['pass'] and migration['complete_policy_action_mismatches']==migration_action_mismatches,'saved migration gate')
    for name,actual in migration_fields.items():
        saved=migration['field_statistics'][name]
        for key in ('words','different_words','maximum_float_absolute_difference'):
            need(saved[key]==actual[key],'saved migration field statistic '+name+'/'+key)
        need(saved['pass'],'migration checked field pass')
    rounds=[];cumulative=set();passed_rounds=[]
    for i,tag in enumerate(TAGS[:4]):
        directory=directories[tag];attempt=reader.obj(directory+'/ATTEMPT.json')
        need(attempt==arm['attempts'][i],'complete attempt identity')
        need(reader.obj(directory+'/PRECEDING_CANDIDATE_REACH.private.json.gz')==ce[i],'preceding candidate own-reach/advantage chain')
        need(reader.obj(directory+'/CANDIDATE_OWN_REACH.private.json.gz')==ce[i+1],'candidate own-reach/advantage evidence')
        next_ids={r['global_state'] for r in ce[i]['counterexamples']}
        added=next_ids-cumulative;cumulative|=next_ids
        need(added and payloads[tag]['ids']==sorted(cumulative),'monotone counterexample accumulation')
        need(attempt['new_states']==len(added) and attempt['accumulated_states']==len(cumulative),'counterexample counts')
        geometry=check_selected_groups(reader,directory,payloads[tag],H,selected_info,selected_scores[tag],
                                       networks[tag],networks['robust_f32'],networks['parent'])
        root_pass=all(summaries[tag][s][l]['root_below_floor']==0 for s in ('old33','new128') for l in LAWS)
        edit_pass=geometry['actual_margin_pass'] and geometry['rounded_region_pass']
        common=bool(root_pass and edit_pass)
        need(attempt['root_floor_pass']==root_pass and attempt['actual_nonlinear_edit_gate_pass']==edit_pass
             and attempt['common_gate_pass']==common,'separate gates')
        need(quality[tag]['all_161_by_2_root_floors_pass']==root_pass,'full replay root gate')
        need(attempt['own_reach_negative_advantages']==ce[i+1]['negative_on_actual_law_reach'],'own-reach negative counts')
        if common:passed_rounds.append(i+1)
        if i<3:need(edit_pass and not common and ce[i+1]['counterexamples'],'fixed continuation rule')
        rounds.append({'round':i+1,'geometry':geometry,'root_floor_pass':root_pass,'common_gate_pass':common,
                       'new_states':len(added),'accumulated_states':len(cumulative),
                       'negative_on_actual_law_reach':ce[i+1]['negative_on_actual_law_reach'],
                       'negative_on_union_reach':ce[i+1]['negative_on_union_reach']})
    need(passed_rounds==[4] and arm['accepted']['round']==4 and arm['stop']['status']=='first_common_gate_pass',
         'first accepted fixed endpoint and stop rule')
    need(arm['accepted']['candidate_sha256']==sha(reader.read('output/candidate_04/CANDIDATE_FROZEN.safetensors')),
         'final full-checkpoint identity')
    aggregated={}
    for tag in TAGS:
        aggregated[tag]={}
        for stratum in ('old33','new128'):
            aggregated[tag][stratum]={}
            for law in LAWS:
                actual=finish_summary(summaries[tag][stratum][law])
                check_summary(quality[tag]['strata'][stratum][law],actual)
                aggregated[tag][stratum][law]=actual
        if tag!='directA3':
            for stratum in ('old33','new128'):
                for law in LAWS:
                    check_summary(arm['attempts'][int(tag[-2:])-1]['strata'][stratum][law],aggregated[tag][stratum][law])
    need(quality['directA3']==a3report['quality'],'A3 result/replay agreement')
    need(result['same_platform_fixed_directA3']==a3report,'same-platform comparator identity')
    for tag in ('parent','robust_f32'):
        aggregated[tag]={s:{l:{'worlds':33 if s=='old33' else 128,
           'mean_root_value':stat(root_sums[tag][s][l]/(33 if s=='old33' else 128))} for l in LAWS} for s in ('old33','new128')}
    paired={}
    for stratum in ('old33','new128','all161'):
        rows=[r for r in comparison_rows if stratum=='all161' or r['stratum']==stratum]
        paired[stratum]={}
        for law in LAWS:
            root_diffs=[r['laws'][law]['root_delta'] for r in rows]
            paired[stratum][law]={'worlds':len(rows),'BP4_root_better':sum(v>0 for v in root_diffs),
                'BP4_root_worse':sum(v<0 for v in root_diffs),'BP4_root_equal':sum(v==0 for v in root_diffs),
                'mean_BP4_minus_A3':stat(sum(root_diffs,F(0))/len(rows)),
                'worst_BP4_minus_A3':stat(min(root_diffs)),
                'states_BP4_below_A3':sum(r['laws'][law]['negative_states'] for r in rows),
                'states_BP4_above_A3':sum(r['laws'][law]['positive_states'] for r in rows)}

    cost=result['cost'];a3cost=cost['directA3_after_BP']
    expected={'baseline_actor_calls':142866,'candidate_actor_calls':285732,'training_process_attempts':4,
        'training_backward_calls':8192,'completed_optimizer_steps':8192,'candidate_F32_roundings':4,
        'direct_representation_calls':71433,'fresh_value_passes':1288,'fresh_value_updates':571464,
        'new_worlds':0,'new_entropy':0,'new_alpha':0,'solver_calls':0}
    for key,value in expected.items():need(cost[key]==value,'reported complete science count '+key)
    need(a3cost['candidate_actor_calls']==71433 and a3cost['fresh_value_passes']==322
         and a3cost['fresh_value_updates']==142866,'reported A3 complete scope')
    train_fields=('training_backward_calls','completed_optimizer_steps','training_head_forward_calls',
                  'probe_autograd_backward_calls','probe_head_forward_calls','probe_numpy_forward_calls')
    totals={key:0 for key in train_fields}
    for tag in TAGS[:4]:
        receipt=reader.obj(directories[tag]+'/TRAINER_RECEIPT.json')
        report=receipt['trainer_report']
        need(receipt['returncode']==0 and not receipt['timeout'] and receipt['endpoint_available']
             and report['status']=='completed','complete finite training endpoint receipt')
        for key in train_fields:totals[key]+=int(report['cost'].get(key,0))
    for key,value in totals.items():need(cost[key]==value,'sum saved training receipts '+key)
    need(COUNT['saved_Bellman_substitutions']==1000062,'complete baseline+five-endpoint Bellman audit scope')
    need(COUNT['saved_argmax']==642897,'complete source+target baseline and five-endpoint argmax scope')
    need(COUNT['Boolean_reachability']==1610,'initial R plus four BP dual-law reach scope')
    return {'status':'PASS_INDEPENDENT_SAVED_EVIDENCE_AUDIT','scope':'161 exposed worlds; 4 complete BP endpoints and same-platform fixed A3',
       'protocol_sha256':PROTOCOL_SHA,'input_manifest_sha256':INPUT_SHA,
       'sealed_output_manifest':reader.output_manifest,'counts':COUNT.copy(),'rounds':rounds,
       'root_and_all_state_quality':aggregated,'same_platform_BP4_vs_A3':paired,
       'per_world_BP4_vs_A3':comparison_rows,'migration_saved_fields_checked':migration_fields,
       'reported_science_cost_consistent_with_saved_receipts':cost,'all_frozen_pins_read':reader.initial_pin_count,
       'limits':['No new Actor/represent/optimizer/solver/world/entropy or policy-value recurrence.',
                 'Checkpoint words and saved predictions are manifest-bound; prediction causation is not re-executed.',
                 'Direct-represent mass/bank are not separately saved, so their field checks are not independently re-executed.',
                 'Conservative compiler primal diagnostics are retained but not recompiled or used as quality gates.',
                 'This is exposed-design consistency, not prospective generalization or production admission.',
                 'File manifests alone do not prove OS role isolation, execution chronology, or independently observed CPU costs.']}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True)
    parser.add_argument('--manifest',required=True)
    parser.add_argument('--manifest-sha256',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    root=Path(args.root).resolve();out=Path(args.out).resolve()
    need(not out.is_relative_to(root),'audit output must be outside immutable science root')
    out.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter();reader=None;answer={'status':'FAIL','counts':COUNT}
    try:
        reader=Reader(root,Path(args.manifest),args.manifest_sha256)
        reader.verify_all()
        answer=audit(reader)
        code=0
    except BaseException as error:
        answer={'status':'FAIL','error':repr(error),'traceback':traceback.format_exc(),'counts':COUNT.copy()}
        code=1
    answer['wall_seconds']=time.perf_counter()-start
    answer['review_source_sha256']=sha(Path(__file__).read_bytes())
    pins=[save(out,'REVIEW.json',answer)]
    pins.append(save(out,'READ_LEDGER.json',{'files':[] if reader is None else list(reader.ledger.values()),
        'output_manifest':None if reader is None else reader.output_manifest}))
    save(out,'OUTPUT_MANIFEST.json',{'files':pins})
    print(json.dumps({'status':answer['status'],'wall_seconds':answer['wall_seconds'],'counts':COUNT},sort_keys=True),flush=True)
    return code
if __name__=='__main__':
    raise SystemExit(main())
