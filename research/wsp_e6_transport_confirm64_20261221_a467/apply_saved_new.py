"""Forward only the eight new frozen transports on the exposed305 worlds."""
from benchmark_common import *
import argparse


def run(expected):
    start,cpu=time.monotonic(),time.process_time();mc.bounds(360,420)
    family,models,nets=family_inputs(expected);arms=family['new_transport_models']
    assert len(arms)==8
    manifest=mc.load(DEP/'INPUT_MANIFEST.json');checked(DEP/'INPUT_MANIFEST.json',family['saved_input_manifest'])
    reader=mc.Reader(HERE.parent/'materialized/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip',manifest)
    interface=mc.head_programs.load(DEP/'pinned_source/pinned',np)
    writer=mc.Writer(HERE/'old_applied');seals={};counts=dict(worlds=0,states=0,new_transport_full_MLP_forwards=0,old_comparator_forwards=0)
    for case in manifest['cases']:
        reader.clear_world_cache();world=reader.json(case['world']);name=case['output_name'];n=case['states']
        fwd=mc.array(reader,case['forward50'],(n,50))
        scores=np.empty((n,len(arms),8));actions=np.empty((n,len(arms)),dtype='u1')
        for i,mask in enumerate(world['masks']):
            x=x85(world['public'],world['states'][i],fwd[i,8:])
            for j,arm in enumerate(arms):
                q=full_forward(nets[arm],x,interface)
                scores[i,j]=q;actions[i,j]=mc.first(q,mask);counts['new_transport_full_MLP_forwards']+=1
        ap=writer.save(name+'/ACTIONS.u8',actions.tobytes())
        sp=writer.save(name+'/OUT8.f64le.gz',gzip.compress(mc.words(scores),mtime=0))
        seals[name]=dict(actions=ap,scores=sp,states=n)
        counts['worlds']+=1;counts['states']+=n
        if counts['worlds']%50==0:print(json.dumps(dict(phase='apply-new8-saved',worlds=counts['worlds'])),flush=True)
    assert (counts['worlds'],counts['states'])==(305,134211);reader.assert_stable()
    writer.json('ACTION_SEAL.json',dict(family_sha256=expected,arms=arms,worlds=seals,all_actions_frozen_before_evaluation=True))
    writer.json('READ_INPUTS.json',sorted(reader.read_files));writer.json('NUMERIC_PROFILE.json',mc.profile());reader.close()
    result=dict(completed=True,counts=counts,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
        retrospective_only=True,new_worlds=0,new_fit_steps=0)
    writer.json('RESULT.json',result);writer.finish();print(json.dumps(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--family-sha256',required=True)
    run(p.parse_args().family_sha256)
