"""Original scalar AST full-MLP inference on all exposed305 fixed worlds."""
from benchmark_common import *
import argparse

def run(expected):
    start,cpu=time.monotonic(),time.process_time();mc.bounds(360,420)
    family,models,nets=family_inputs(expected);arms=list(models)
    manifest=mc.load(DEP/'INPUT_MANIFEST.json')
    checked(DEP/'INPUT_MANIFEST.json',family['saved_input_manifest'])
    reader=mc.Reader(HERE.parent/'materialized/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip',manifest)
    interface=mc.head_programs.load(DEP/'pinned_source/pinned',np)
    r3actor=original_actor()(models['r3']) if 'r3' in models else None
    writer=mc.Writer(HERE/'old_applied');seals={};rows=[]
    counts=dict(worlds=0,states=0,full_MLP_forwards=0,r3_Actor_calls=0,e6_output_word_differences=0,
                e6_action_differences=0,r3_action_differences=0,direct_frozen_output_word_differences=0)
    for case in manifest['cases']:
        reader.clear_world_cache();world=reader.json(case['world']);name=case['output_name'];n=case['states']
        fwd=mc.array(reader,case['forward50'],(n,50));old_e6=reader.raw(case['baselines']['e6']['actions'])
        old_r3=reader.raw(case['baselines']['r3']['actions'])
        scores=np.empty((n,len(arms),8));actions=np.empty((n,len(arms)),dtype='u1')
        for i,mask in enumerate(world['masks']):
            x=x85(world['public'],world['states'][i],fwd[i,8:])
            for j,arm in enumerate(arms):
                if arm=='r3':
                    pred=r3actor.predict(world['public'],world['states'][i])
                    q=np.array(pred['q']+[pred['belief'],pred['logit']],dtype=np.float64)
                    counts['r3_Actor_calls']+=1
                else:q=full_forward(nets[arm],x,interface)
                scores[i,j]=q
                actions[i,j]=mc.first(q,mask);counts['full_MLP_forwards']+=1
            e6=scores[i,arms.index('e6')]
            counts['e6_output_word_differences']+=int(np.count_nonzero(e6.view('<u8')!=fwd[i,:8].view('<u8')))
            counts['e6_action_differences']+=int(actions[i,arms.index('e6')]!=old_e6[i])
            if 'r3' in arms:counts['r3_action_differences']+=int(actions[i,arms.index('r3')]!=old_r3[i])
            for j,arm in enumerate(arms):
                if family['models'][arm]['editable']=='READ49':
                    keep=[0,1,3,4,5,6,7]
                    counts['direct_frozen_output_word_differences']+=int(np.count_nonzero(scores[i,j,keep].view('<u8')!=e6[keep].view('<u8')))
        assert not any(counts[k] for k in ('e6_output_word_differences','e6_action_differences','r3_action_differences','direct_frozen_output_word_differences'))
        action_pin=writer.save(name+'/ACTIONS.u8',actions.tobytes())
        score_pin=writer.save(name+'/OUT8.f64le.gz',gzip.compress(mc.words(scores),mtime=0))
        seals[name]=dict(actions=action_pin,scores=score_pin,states=n)
        rows.append(dict(world=name,states=n,changes_vs_e6={a:int(np.count_nonzero(actions[:,j]!=np.frombuffer(old_e6,dtype='u1'))) for j,a in enumerate(arms)}))
        counts['worlds']+=1;counts['states']+=n
        if counts['worlds']%50==0:print(json.dumps(dict(phase='apply-saved',worlds=counts['worlds'])),flush=True)
    assert(counts['worlds'],counts['states'])==(305,134211);reader.assert_stable()
    writer.json('ACTION_SEAL.json',dict(family_sha256=expected,arms=arms,worlds=seals,all_actions_frozen_before_evaluation=True))
    writer.json('ACTION_SUMMARIES.json',rows);writer.json('NUMERIC_PROFILE.json',mc.profile())
    writer.json('READ_INPUTS.json',sorted(reader.read_files));reader.close()
    result=dict(completed=True,counts=counts,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,old_exposed_worlds=305,new_worlds=0)
    writer.json('RESULT.json',result);writer.finish();print(json.dumps(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--family-sha256',required=True)
    run(p.parse_args().family_sha256)
