"""Restore original 177 worlds with old hashes; no new world generation."""
import io
import zipfile
import io_tools as c
from pathlib import Path


def world_features(I, actor, own, model, case, number, counts, np):
    public = case['public']
    states = sorted(I.planning['enumerate_states'](I.ctx, public, True, 5461).values(), key=lambda s:s['tick'])
    indices = {c.encoded(s).decode().strip():i for i,s in enumerate(states)}
    assert indices[c.encoded(I.ctx.initial(public)).decode().strip()] == 0
    masks = np.asarray([I.ctx.legal(public,s) for s in states],dtype=bool)
    assert len(states)==case['states'] and c.pin(masks.astype('u1').tobytes())==case['legal']
    laws = {}
    for name,law in (('learned',own),('independent',I.ctx.law)):
        oracle=I.ctx.Oracle(public,law,model['confusion'])
        raw=I.law_graph(I.ctx,public,states,indices,oracle)
        laws[name]={k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in raw.items()}
        counts['graph_calls']+=1
    world=dict(public=public,states=states,masks=masks.tolist(),root=0,raw_laws=laws)
    assert c.pin(c.encoded(world))==case['world_compact'],case['name']+'/graph'
    hidden,out,original_actions=[],[],[]
    for state,mask in zip(states,masks):
        mass,bank,pub=actor.represent(public,state)
        h=np.tanh(actor.network['w1']@np.r_[pub,mass,bank]+actor.network['b1'])
        hidden.append(h);out.append(actor.network['w2']@h+actor.network['b2'])
        counts['original_representation_calls']+=1
        if number==0:
            pred=actor.predict(public,state)
            original_actions.append(int(np.argmax(np.where(mask,pred['q'],-np.inf))))
            counts['original_full_Actor_predict_calls']+=1
    hidden,out=np.asarray(hidden,dtype='<f8'),np.asarray(out,dtype='<f8')
    assert c.pin(hidden.tobytes())==case['hidden48'],case['name']+'/hidden'
    assert c.pin(out.tobytes())==case['parent_out'],case['name']+'/out'
    belief=1/(1+np.exp(-np.clip(out[:,3],-700,700)))
    scores=np.column_stack((np.zeros(len(out)),out[:,:3],1-2*belief,2*belief-1))
    actions=np.argmax(np.where(masks,scores,-np.inf),axis=1).astype('u1')
    assert c.pin(actions.tobytes())==case['parent_actions']
    if number==0:assert actions.tobytes()==bytes(original_actions)
    return world,hidden,out,actions,masks


def regenerate(p,root,counts,np):
    source_root=Path(p['restored_root']);material=source_root/'materials'
    interface=c.module(material/'fresh_interfaces_4304.py','math_original_interfaces')
    I=interface.load_interfaces(np,material/'source_closure')
    model=c.load(Path(p['model']['file']),p['model']);actor=I.Actor(model)
    own=I.planning['OwnTableLaw'](actor,I.ctx)
    with zipfile.ZipFile(source_root/'code/QP_DEVELOPMENT177.private.zip') as z:
        for name in z.namelist():
            assert '/' not in name
            c.save(root,'inputs/'+name,z.read(name),binary=True)
    original=c.load(source_root/'resource/DATASET.json')
    rows,all_out,all_actions,all_masks=[],[],[],[]
    for number,case in enumerate(original['cases']):
        world,hidden,out,actions,masks=world_features(I,actor,own,model,case,number,counts,np)
        wr=c.save(root,'worlds/'+case['name']+'.json.gz',world)
        blob=io.BytesIO();np.save(blob,np.column_stack((hidden,np.ones(len(hidden)))),allow_pickle=False)
        fr=c.save(root,'features/'+case['name']+'.npy',blob.getvalue(),binary=True)
        assert {k:fr[k] for k in ('bytes','sha256')}=={k:case['features'][k] for k in ('bytes','sha256')}
        rows.append(dict(case,world=wr,features=fr))
        all_out.append(out);all_actions.append(actions);all_masks.append(masks)
        counts['complete_world_identity_checks']+=1
        if len(rows)%20==0:print(c.encoded(dict(worlds=len(rows))).decode(),end='',flush=True)
    out=np.concatenate(all_out);belief=1/(1+np.exp(-np.clip(out[:,3],-700,700)))
    arrays=dict(out=out,scores=np.column_stack((np.zeros(len(out)),out[:,:3],1-2*belief,2*belief-1)),
        actions=np.concatenate(all_actions),masks=np.concatenate(all_masks).astype('u1'))
    fixed={}
    for name,array in arrays.items():
        expected=original['global_arrays'][name]
        assert c.pin(array.tobytes())=={k:expected[k] for k in ('bytes','sha256')}
        fixed[name]=c.save(root,expected['file'],array.tobytes(),binary=True)
    return c.save(root,'DATASET.json',dict(original,cases=rows,global_arrays=fixed))
