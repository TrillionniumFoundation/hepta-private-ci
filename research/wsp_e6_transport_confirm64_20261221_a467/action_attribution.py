"""Post-result occupancy attribution; no forward, graph evaluation or fitting."""
from benchmark_common import *


def run():
    start,cpu=time.monotonic(),time.process_time();mc.bounds(120,150);sys.set_int_max_str_digits(500000)
    root=HERE/'fresh_evaluation';applied=HERE/'fresh_applied'
    result=mc.load(root/'RESULT.json');assert result['completed']
    manifest={x['name']:x for x in mc.load(root/'OUTPUT_MANIFEST.json')}
    seal=mc.load(applied/'ACTION_SEAL.json');assert seal['family_sha256']==result['family_sha256']
    arms=seal['arms'];per_world=[];root_actions={a:[0]*6 for a in arms};checks=0
    for name,entry in seal['worlds'].items():
        raw=checked(applied/entry['actions']['name'],entry['actions'])
        actions=np.frombuffer(raw,dtype='u1').reshape(entry['states'],len(arms))
        file=name+'/EXACT_DETAILS.json.gz';detail=json.loads(gzip.decompress(checked(root/file,manifest[file])))
        values={}
        for j,arm in enumerate(arms):root_actions[arm][int(actions[0,j])]+=1
        for law in mc.LAWS:
            values[law]={}
            for j,arm in enumerate(arms):
                occ=list(map(F,detail[law][arm]['occupancy']));assert len(occ)==entry['states']
                counts=[F(0)]*6
                for act,mass in zip(actions[:,j],occ):
                    assert mass>=0;counts[int(act)]+=mass
                assert sum(counts,F(0))==F(detail[law][arm]['calls'][0])
                assert counts[0]+counts[4]+counts[5]==1;checks+=2
                values[law][arm]=list(map(str,counts))
        per_world.append(dict(world=name,laws=values))
    out={}
    for law in mc.LAWS:
        out[law]={}
        for arm in arms:
            counts=[[F(row['laws'][law][arm][a]) for row in per_world] for a in range(6)]
            out[law][arm]=dict(mean_expected_action_counts=[mean_record(v) for v in counts],root_action_counts=root_actions[arm])
    writer=mc.Writer(root/'action_attribution')
    writer.json('ALL_WORLD_ACTION_COUNTS.json.gz',per_world);writer.json('AGGREGATES.json',out)
    info=dict(completed=True,scope='post-result descriptive attribution, not used for model fitting or selection',
        actions=['STOP','WAIT','READ','REPAIR','SUBMIT0','SUBMIT1'],worlds=64,models=len(arms),exact_identities=checks,
        new_forward_calls=0,new_DP_calls=0,new_fit_steps=0,new_worlds=0,production_adoption=False,
        CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start)
    writer.json('RESULT.json',info);writer.finish();print(json.dumps(info),flush=True)


if __name__=='__main__':run()
