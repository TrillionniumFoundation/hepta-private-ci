"""Complete original Actor AST; no cached head or arithmetic replacement."""
import ast,copy,gzip,hashlib,struct
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
from fresh512_io import need,pin,first_legal

ARMS=('parent','exact_active','rejected_qp','gradient_original','gradient_guard')
MUTABLE=tuple(range(144,192))+(195,)
RHO2=F(7473634191514381335401,18889465931478580854784)


def definitions(raw,names,constants,ns,label):
    tree=ast.parse(raw,filename=label);nodes=[];found=set()
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names:
            nodes.append(node);found.add(node.name)
        elif isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in constants:
            nodes.append(node);found.add(node.targets[0].id)
    need(found==set(names)|set(constants),'exact original AST whitelist')
    module=ast.Module(body=nodes,type_ignores=[])
    need(not any(isinstance(n,ast.Name) and n.id=='checked_mm' for n in ast.walk(module)),'no checked_mm Actor rewrite')
    exec(compile(module,label,'exec'),ns)
    cls=next((n for n in nodes if isinstance(n,ast.ClassDef) and n.name=='NumpyPolicy'),None)
    predict=next((n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='predict'),None) if cls is not None else None
    return ns,dict(source=pin(raw),selected_AST_sha256=hashlib.sha256(ast.dump(module).encode()).hexdigest(),
        MatMult_nodes=sum(isinstance(n,ast.MatMult) for n in ast.walk(module)),
        predict_MatMult_nodes=sum(isinstance(n,ast.MatMult) for n in ast.walk(predict)) if predict is not None else None,
        AST_transforms=0)


def load(np,source_bytes):
    legacy,a=definitions(source_bytes['legacy_task.py'],{'public_features'},set(),{'np':np},'original_legacy_task')
    public,b=definitions(source_bytes['joint_task.py'],{'public_features'},set(),
        {'np':np,'legacy_public_features':legacy['public_features']},'original_joint_task')
    policy,c=definitions(source_bytes['joint_deploy.py'],{'prior_mass','NumpyPolicy'},{'SCHEMA','THRESHOLDS'},
        {'np':np,'public_features':public['public_features']},'original_joint_deploy')
    need(a['MatMult_nodes']==b['MatMult_nodes']==0 and c['predict_MatMult_nodes']==2,'original two predict MatMult')
    return SimpleNamespace(Actor=policy['NumpyPolicy'],identity=dict(legacy=a,public=b,policy=c))


def bodies(np,model,body_bytes):
    need(set(body_bytes)==set(ARMS) and model['family']=='renewal','fixed five arms and renewal family')
    base=np.r_[np.asarray(model['network']['w2'],dtype='<f8').reshape(-1),
        np.asarray(model['network']['b2'],dtype='<f8')].astype('<f8').tobytes()
    need(base==body_bytes['parent'] and len(base)==1568,'checkpoint exact parent body196')
    arrays={};evidence={}
    parent=struct.unpack('<196d',base);protected=set(range(196))-set(MUTABLE)
    for arm in ARMS:
        raw=body_bytes[arm];need(type(raw) is bytes and len(raw)==1568,'body196 extent')
        vals=struct.unpack('<196d',raw);need(all(np.isfinite(x) for x in vals),'finite body196')
        need(all(raw[8*j:8*j+8]==base[8*j:8*j+8] for j in protected),'147 original words protected')
        norm=sum((F(vals[j])-F(parent[j]))**2 for j in MUTABLE)
        need(norm<=RHO2,'original B49 exact squared edit ball')
        arrays[arm]=vals;evidence[arm]=dict(**pin(raw),norm2=str(norm),protected_words=147,within_original_ball=True)
    return arrays,evidence


def policies(np,Actor,model,arrays,body_bytes):
    result={}
    for arm in ARMS:
        artifact=copy.deepcopy(model);v=arrays[arm]
        artifact['network']['w2']=[list(v[i*48:(i+1)*48]) for i in range(4)]
        artifact['network']['b2']=list(v[192:])
        obj=Actor(artifact)
        actual=np.r_[obj.network['w2'].reshape(-1),obj.network['b2']].astype('<f8').tobytes()
        need(actual==body_bytes[arm],'actual Actor constructor retains all body words')
        result[arm]=obj
    return result


def run(np,ctx,reader,writer,protocol,index,previous,counts,check):
    graphs=ctx.previous_index('generation',previous['generation'],'GRAPH_INDEX.json')
    need(graphs['complete'] and len(graphs['cases'])==512 and graphs['counts']['Actor_calls']==0,'all512 graphs sealed before Actor')
    for ref in index['actor_sources'].values():reader.scope.admit(ref['path'],ref)
    raw={n:reader.raw(r['path'],r) for n,r in index['actor_sources'].items()}
    original=load(np,raw)
    model,raw_bodies=ctx.fixed_bodies(reader,index)
    arrays,body_report=bodies(np,model,raw_bodies)
    actors=policies(np,original.Actor,model,arrays,raw_bodies)
    for case in graphs['cases']:reader.scope.admit(case['allowed']['path'],case['allowed'])
    cases=[];counts.update(Actor_calls=0,Actor_returned=0,Actor_finite_complete=0,worlds_started=0,worlds_completed=0,
        full50_words=0,suffix_word_comparisons=0,full_reconstruction_comparisons=0,
        protected_score_mismatches={arm:0 for arm in ARMS})
    for case in graphs['cases']:
        check();counts['worlds_started']+=1;world=reader.zipped(case['allowed']['path'],case['allowed'])
        n=case['states'];need(len(world['states'])==len(world['masks'])==n and world['root']==0,'complete allowed state axes')
        need(set(world)=={'public','states','masks','root'} and world['states'][0]['charges']==0,'no evaluation law in Actor input')
        packed=bytearray();actions={a:bytearray() for a in ARMS};hashes={a:hashlib.sha256() for a in ARMS}
        root_words={};changed={a:0 for a in ARMS}
        for si,(state,mask) in enumerate(zip(world['states'],world['masks'])):
            check();parent_words=None;parent_action=None
            for arm in ARMS:
                counts['Actor_calls']+=1;need(counts['Actor_calls']<=13980160,'five times formal state cap')
                pred=actors[arm].predict(world['public'],state);counts['Actor_returned']+=1
                words=pred['q']+[pred['belief'],pred['logit']]+pred['mass']+pred['bank']
                need(len(words)==50 and len(pred['mass'])==33 and len(pred['bank'])==9 and
                     all(np.isfinite(v) for v in words),'complete original finite50')
                counts['Actor_finite_complete']+=1;counts['full50_words']+=50
                actual=struct.pack('<50d',*words);hashes[arm].update(actual)
                action=first_legal(pred['q'],mask);actions[arm].append(action)
                if si==0:root_words[arm]=actual[48:56].hex()
                if arm=='parent':
                    parent_words=actual;parent_action=action;packed.extend(actual)
                else:
                    # Every candidate already computed all50 words above.
                    counts['suffix_word_comparisons']+=42
                    need(actual[64:]==parent_words[64:],'exact common42 suffix before lossless packing')
                    counts['full_reconstruction_comparisons']+=1
                    need(actual[:64]+parent_words[64:]==actual,'complete50 reconstruction exact')
                    packed.extend(actual[:64]);changed[arm]+=int(action!=parent_action)
                    counts['protected_score_mismatches'][arm]+=int(actual[:32]!=parent_words[:32])
        need(len(packed)==n*82*8 and all(len(a)==n for a in actions.values()),'lossless packed full axis')
        name=case['case_id'];ref=writer.raw(name+'/PACKED82.f64le.gz',gzip.compress(bytes(packed),mtime=0))
        refs={a:writer.raw(name+'/'+a+'_ACTIONS.u8',bytes(actions[a])) for a in ARMS}
        row=dict(ordinal=case['ordinal'],case_id=name,split=case['split'],states=n,packed=ref,actions=refs,
            root_belief_F64le_hex=root_words,changed_actions=changed,
            actual_full50_sha256={a:h.hexdigest() for a,h in hashes.items()},
            packed_layout='per state: parent50; exact_active8; rejected_qp8; gradient_original8; gradient_guard8',
            full50_layout='q0..q5,belief,logit,mass33,bank9',lossless_suffix_comparison_before_storage=True)
        writer.json(name+'/ACTOR_METADATA.json',row);cases.append(row);counts['worlds_completed']+=1
    total=sum(c['states'] for c in cases)
    need(counts['Actor_calls']==counts['Actor_returned']==counts['Actor_finite_complete']==5*total,'all five complete forwards per state')
    need(not any(counts['protected_score_mismatches'].values()),'all protected original Q0..Q3 words unchanged')
    record=dict(complete=True,cases=cases,counts=counts.copy(),body_binding=body_report,original_Actor=original.identity,
        all_graphs_preceded_all_Actors=True,all_Actors_precede_evaluation=True,source_graph_index=graphs['source_ref'])
    ref=writer.json('ACTOR_INDEX.json',record)
    return dict(complete=True,phase='actor',index=ref,worlds=512,states=total,counts=counts.copy(),body_binding=body_report,
        actual_full_Actor_not_cached_head=True,lossless_storage_does_not_skip_forward_work=True)
