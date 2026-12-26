"""Post-exposure saved-policy attribution; no Actor or new value recurrence."""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,io,json,os,resource,sys,tarfile,time,traceback
import numpy as np
from fit53_saved_importer import import_law,validate_forward
from saved_policy_defect_decomposition import first_divergence,encoded
from one_step_attribution import backup,decompose

ARMS=('parent','robust_f32','matched_bp4_f32','new_direct_f32','new_autograd_f32')
LAWS=('independent','learned')
ACTION_NAMES=('STOP','WAIT','READ','REPAIR','SUBMIT_0','SUBMIT_1')
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,label):
    if not ok:raise ValueError(label)
def save(out,name,obj):
    b=(json.dumps(encoded(obj),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (out/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {'path':name,'bytes':len(b),'sha256':sha(b)}
def pair(x):
    need(type(x)is list and len(x)==2 and all(type(v)is str for v in x),'hex rational pair')
    n,d=(int(v,16) for v in x);need(d>0,'positive exact denominator');return F(n,d)

def occupancy(graph,policy,root,counts):
    """Forward mass only. No value is constructed here."""
    mass=[F(0)]*len(graph);mass[root]=F(1);terminal=F(0)
    for i in range(len(graph)):
        if not mass[i]:continue
        edges=graph[i][policy[i]][1]
        if not edges:terminal+=mass[i]
        else:
            need(sum((p for _,p in edges),F(0))==1,'full probability row')
            for child,p in edges:
                if p:mass[child]+=mass[i]*p;counts['occupancy_edge_updates']+=1
    need(terminal==1,'complete terminal occupancy')
    counts['occupancy_forward_passes']+=1
    return mass

def read_world(root,item,ledger):
    path=root/item['path'];raw=path.read_bytes()
    need(len(raw)==item['bytes'] and sha(raw)==item['sha256'],'original world archive SHA')
    ledger.append({k:item[k] for k in ('path','bytes','sha256')})
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
        members=t.getmembers();need(all(x.isfile() for x in members),'regular archived files')
        names=[x.name for x in members];need(len(names)==len(set(names))==6,'six complete archive roles')
        m=json.loads(t.extractfile('WORLD_CONTENT_MANIFEST.json').read())['files'];need(len(m)==5,'five content pins')
        data={}
        for row in m:
            b=t.extractfile(row['path']).read();need(len(b)==row['bytes'] and sha(b)==row['sha256'],'inner archive SHA')
            data[row['path']]=b
    world=json.loads(gzip.decompress(data['INPUTS.private.json.gz']));report=json.loads(data['WORLD_RESULT.private.json'])
    n=len(world['states']);need(n==item['states'] and world['root']==report['root']==item['root'],'original complete state index')
    need(report['split']==item['split'] and report['index']==item['index'] and report['signature_sha256']==item['signature_sha256'],'per-domain indexed world identity')
    with np.load(io.BytesIO(data['FULL_FORWARD.private.npz']),allow_pickle=False) as z:arrays={k:z[k].copy() for k in z.files}
    expected={'legal_masks','common_mass','common_bank'}|{a+'__'+k for a in ARMS for k in ('q','belief','logit','actions')}
    need(set(arrays)==expected and np.array_equal(arrays['legal_masks'],np.asarray(world['masks'],bool)),'complete forward roles and legal masks')
    policies={}
    for a in ARMS:
        need(arrays[a+'__q'].dtype==np.float64,'saved binary64 Q words')
        policies[a]=validate_forward(world,{'q':arrays[a+'__q'],'actions':arrays[a+'__actions']})
    table=json.loads(gzip.decompress(data['EXACT_VALUE_TABLE.private.json.gz']))
    need(table['schema']=='interned-exact-fraction-values-v1' and 0<len(table['table'])<=10*n,'saved global exact value table')
    values=[pair(v) for v in table['table']];decoded={}
    with np.load(io.BytesIO(data['EXACT_VALUE_INDICES.private.npz']),allow_pickle=False) as z:
        need(set(z.files)=={a+'__'+law for a in ARMS for law in LAWS},'all five arms and two law indices')
        for name in z.files:
            idx=z[name];need(idx.shape==(n,) and idx.dtype==np.uint32 and np.all(idx<len(values)),'full saved rational indices')
            decoded[name]=[values[int(i)] for i in idx]
    return world,report,arrays,policies,decoded

def analyze(root,item,ledger,counts):
    world,saved,arrays,policies,values=read_world(root,item,ledger)
    n=len(world['states']);base='matched_bp4_f32';edited=item['edited_arm'];tag=item['tag'];rid=world['root']
    counts['saved_argmax_checks']+=5*n;counts['worlds_read']+=1;counts['states_read']+=n
    changed=[i for i in range(n) if policies[base][i]!=policies[edited][i]]
    def scores(i):return {a:{'action':policies[a][i],'action_name':ACTION_NAMES[policies[a][i]],'q':arrays[a+'__q'][i].tolist(),'q_binary64_hex':[float(v).hex() for v in arrays[a+'__q'][i]]} for a in ARMS}
    rows={}
    for law in LAWS:
        graph,graph_receipt=import_law(world,law);counts['saved_law_graphs_parsed']+=1
        counts['raw_graph_edges']+=graph_receipt['raw_edge_records']
        mass={a:occupancy(graph,policies[a],rid,counts) for a in ARMS}
        left,right=values[base+'__'+law],values[edited+'__'+law]
        attribution=first_divergence(graph,policies[base],policies[edited],left,right,rid)
        counts['first_divergence_calls']+=1;counts['saved_Bellman_substitutions']+=attribution['saved_bellman_substitutions']
        counts['shared_prefix_edge_updates']+=attribution['new_shared_prefix_mass_updates']
        label='direct_minus_BP4' if edited=='new_direct_f32' else 'autograd_minus_BP4'
        need(attribution['root_delta']==pair(saved['pairwise'][label]['laws'][law]['root_delta_exact']),'same saved aggregate root difference')
        for point in attribution['frontier']:
            i=point['state'];point.update(tick=world['states'][i]['tick'],state_record=world['states'][i],saved_scores=scores(i),occupancy={a:mass[a][i] for a in ARMS})
            point['one_step']=decompose(graph,left,right,i,policies[base][i],policies[edited][i])
            point['root_gain_if_only_this_action_reverted_holding_edited_suffix']=mass[edited][i]*point['one_step']['right_policy_single_state_override_value_gain']
            counts['saved_one_step_action_backups']+=4
        negative=[]
        for i in range(n):
            if right[i]<left[i]:
                negative.append({'state':i,'tick':world['states'][i]['tick'],'state_record':world['states'][i],'value_gap':right[i]-left[i],
                    'base_value':left[i],'edited_value':right[i],'saved_scores':scores(i),'root_occupancy':{a:mass[a][i] for a in ARMS},
                    'unreachable_from_BP4_root':mass[base][i]==0,'unreachable_from_edited_root':mass[edited][i]==0})
        need(len(negative)==saved['pairwise'][label]['laws'][law]['negative_states'],'exact saved negative-state count')
        improvements=[]
        for i in changed:
            if not mass[edited][i]:continue
            advantage=backup(graph,left,i,policies[edited][i])-left[i];counts['saved_one_step_action_backups']+=1
            improvements.append({'state':i,'tick':world['states'][i]['tick'],'base_action':policies[base][i],'edited_action':policies[edited][i],
                'edited_occupancy':mass[edited][i],'advantage_holding_BP4_suffix':advantage,'root_contribution':mass[edited][i]*advantage})
        need(sum((x['root_contribution'] for x in improvements),F(0))==attribution['root_delta'],'exact occupancy-weighted reference advantage identity')
        rows[law]={'root_values':{a:values[a+'__'+law][rid] for a in ARMS},'root_support':{a:{'count':sum(bool(v) for v in mass[a]),'state_mass':[{'state':i,'probability':v} for i,v in enumerate(mass[a]) if v]} for a in ARMS},
            'first_divergence':attribution,'negative_states':negative,'reachable_changed_action_advantages':improvements,'performance_difference_identity_pass':True}
    return {'world':tag,'split':item['split'],'index':item['index'],'signature_sha256':item['signature_sha256'],'states':n,'root':rid,
        'reference_arm':base,'edited_arm':edited,'all_changed_action_states':changed,'policy_vector_sha256':{a:sha(arrays[a+'__actions'].tobytes()) for a in ARMS},'laws':rows}

def main():
    start=time.monotonic();cpu=time.process_time();raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],'protocol SHA')
    p=json.loads(raw);root=Path(p['execution_root']);out=root/'output';out.mkdir(exist_ok=False)
    save(out,'CLAIM.json',{'protocol_sha256':sha(raw),'pid':os.getpid(),'new_Actor_DP_optimizer_entropy':0})
    ledger=[];rows=[];pins=[]
    counts={'worlds_read':0,'states_read':0,'saved_argmax_checks':0,'saved_law_graphs_parsed':0,'raw_graph_edges':0,'occupancy_forward_passes':0,'occupancy_edge_updates':0,
      'first_divergence_calls':0,'saved_Bellman_substitutions':0,'shared_prefix_edge_updates':0,'saved_one_step_action_backups':0,
      'new_Actor':0,'new_head_forward':0,'new_value_DP':0,'new_optimizer':0,'new_backward':0,'new_worlds':0,'new_entropy':0}
    try:
        need(p['schema']=='hepta.fresh5.post-exposure-four-world-attribution.v1','schema')
        need(sha(Path(sys.executable).resolve().read_bytes())==p['python_sha256'] and np.__version__==p['numpy_version'],'frozen read-only analysis runtime')
        need(sys.float_info.mant_dig==53 and np.dtype('float64').itemsize==8,'stored binary64 decoding')
        for name,pin in p['source_pins'].items():
            b=(root/'source'/name).read_bytes();need(len(b)==pin['bytes'] and sha(b)==pin['sha256'],'source identity '+name)
        for name,pin in p['provenance_pins'].items():
            b=(root/name).read_bytes();need(len(b)==pin['bytes'] and sha(b)==pin['sha256'],'provenance '+name)
        master=json.loads((root/'inputs/ORIGINAL_ALL_EVIDENCE_MANIFEST.json').read_bytes());master={x['path']:x for x in master['files']}
        need(len(master)==353,'complete original evidence manifest')
        for item in p['worlds']:
            original=master['run/worlds/'+item['tag']+'.tar.gz'];need((original['bytes'],original['sha256'])==(item['bytes'],item['sha256']),'world in original result manifest')
            row=analyze(root,item,ledger,counts);rows.append(row);pins.append(save(out,item['tag']+'.json',row))
        need(counts['worlds_read']==4 and counts['states_read']==2066 and counts['new_value_DP']==0,'complete bounded saved attribution')
        result={'status':'COMPLETE_POST_EXPOSURE_SAVED_ATTRIBUTION','worlds':rows,'counts':counts,'source_algorithms_reused_unchanged':True,'protocol_sha256':sha(raw),
          'scope':'Saved-policy support and fixed-continuation attribution on four exposed worlds. Not new quality, parameter causation, candidate choice or generalization. No new value recurrence.'};code=0
    except BaseException as e:
        result={'status':'FAILED_PRESERVED','error':repr(e),'traceback':traceback.format_exc(),'completed_worlds':len(rows),'counts':counts,'protocol_sha256':sha(raw)};code=1
    result.update(wall_seconds=time.monotonic()-start,CPU_seconds=time.process_time()-cpu,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,python=sys.version,numpy=np.__version__)
    pins.append(save(out,'RESULT.json',result));pins.append(save(out,'READ_LEDGER.json',{'files':ledger}));save(out,'OUTPUT_MANIFEST.json',{'files':pins})
    print(json.dumps({'status':result['status'],'counts':counts,'wall_seconds':result['wall_seconds'],'result_sha256':pins[-2]['sha256']}),flush=True)
    return code
if __name__=='__main__':sys.exit(main())
