"""Full original Actor features and every candidate's own full MLP on new worlds."""
from benchmark_common import *
import argparse

def generation_inputs(root,expected):
    protocol=mc.load(root/'PROTOCOL.json')
    assert protocol['family']['sha256']==expected
    gen=root/'generation';assert mc.load(gen/'RESULT.json')['completed']
    pins={r['name']:r for r in mc.load(gen/'OUTPUT_MANIFEST.json')}
    raw=checked(gen/'ALL_GRAPHS_BEFORE_ACTOR.json',pins['ALL_GRAPHS_BEFORE_ACTOR.json'])
    seal=json.loads(raw)
    assert len(seal['cases'])==64 and seal['counts']['Actor_predict_calls']==0 and seal['counts']['graph_calls']==128
    return gen,seal

def run(expected,generation_root):
    start,cpu=time.monotonic(),time.process_time();mc.bounds(360,420)
    family,models,nets=family_inputs(expected);arms=list(models)
    gen,seal=generation_inputs(generation_root,expected)
    Actor=original_actor();actors={a:Actor(models[a]) for a in ('e6','r3') if a in models}
    interface=mc.head_programs.load(DEP/'pinned_source/pinned',np)
    writer=mc.Writer(HERE/'fresh_applied');seals={};counts=dict(worlds=0,states=0,
        full_Actor_calls=0,standalone_full_MLP_forwards=0,e6_Actor_MLP_word_differences=0,
        direct_frozen_output_word_differences=0,truth_inputs_read=0)
    for case in seal['cases']:
        raw=checked(gen/case['allowed_world'],case['allowed_pin']);world=json.loads(gzip.decompress(raw))
        name=case['output_name'];n=case['states'];assert n==len(world['states'])
        scores=np.empty((n,len(arms),8));actions=np.empty((n,len(arms)),dtype='u1');core42=np.empty((n,42))
        for i,(state,mask) in enumerate(zip(world['states'],world['masks'])):
            old=actors['e6'].predict(world['public'],state);counts['full_Actor_calls']+=1
            e6actor=np.asarray(old['q']+[old['belief'],old['logit']],dtype=np.float64)
            core42[i]=old['mass']+old['bank'];x=x85(world['public'],state,core42[i])
            for j,arm in enumerate(arms):
                if arm=='r3':
                    pred=actors['r3'].predict(world['public'],state);counts['full_Actor_calls']+=1
                    q=np.asarray(pred['q']+[pred['belief'],pred['logit']],dtype=np.float64)
                else:
                    q=full_forward(nets[arm],x,interface);counts['standalone_full_MLP_forwards']+=1
                scores[i,j]=q;actions[i,j]=mc.first(q,mask)
                if arm=='e6':counts['e6_Actor_MLP_word_differences']+=int(np.count_nonzero(q.view('<u8')!=e6actor.view('<u8')))
                if family['models'][arm]['editable']=='READ49':
                    keep=[0,1,3,4,5,6,7]
                    counts['direct_frozen_output_word_differences']+=int(np.count_nonzero(q[keep].view('<u8')!=e6actor[keep].view('<u8')))
        assert counts['e6_Actor_MLP_word_differences']==counts['direct_frozen_output_word_differences']==0
        ap=writer.save(name+'/ACTIONS.u8',actions.tobytes())
        sp=writer.save(name+'/OUT8.f64le.gz',gzip.compress(mc.words(scores),mtime=0))
        writer.save(name+'/CORE42.f64le.gz',gzip.compress(mc.words(core42),mtime=0))
        seals[name]=dict(actions=ap,scores=sp,states=n);counts['worlds']+=1;counts['states']+=n
        if counts['worlds']%16==0:print(json.dumps(dict(phase='apply-fresh',worlds=counts['worlds'])),flush=True)
    writer.json('ACTION_SEAL.json',dict(family_sha256=expected,arms=arms,worlds=seals,
        generation_root=str(generation_root),generation_seal=mc.pin((gen/'ALL_GRAPHS_BEFORE_ACTOR.json').read_bytes()),
        all_actions_frozen_before_evaluation=True))
    writer.json('NUMERIC_PROFILE.json',mc.profile())
    result=dict(completed=True,counts=counts,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,new_fit_steps=0)
    writer.json('RESULT.json',result);writer.finish();print(json.dumps(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--family-sha256',required=True);p.add_argument('--generation-root',type=Path,required=True)
    a=p.parse_args();run(a.family_sha256,a.generation_root.resolve())
