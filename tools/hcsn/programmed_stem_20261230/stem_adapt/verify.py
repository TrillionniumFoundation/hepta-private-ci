"""Recheck archived summaries and exercise a restored program. Add --all for full replay."""
from run import *
import stress
def verify(full=False):
    for name,h in json.loads((HERE/'MANIFEST.json').read_bytes()).items():
        assert sha((HERE/name).read_bytes())==h
    expected=json.loads((HERE/'RESULTS.json').read_bytes())
    records=json.loads((HERE/'PROGRAMS.json').read_bytes())
    assert expected['lock']==sha((HERE/'LOCK.json').read_bytes())
    for name,v in instances().items():
        y=truth(*v)
        state=Learner.restore(records[name])
        raw,pred,ref,approved=outputs(state)
        assert np.all(approved[:18]) and np.array_equal(pred[:18],y[:18])
        assert not np.any(approved[18:,HOLD])
        assert np.array_equal(pred,np.rint(ref))
        assert state.read(18,7) is None
        for i in range(18):
            for j in (7,31,127):
                assert state.read(i,j)==y[i,j]
        s=expected['groups'][name]
        assert s['main']['exact']==18*91==s['direct']['exact']
        assert s['outside']['exact']==0 and s['rollback']
        assert all(z['certified_errors']==0 for z in s['epochs'])
        print(name,s['updates']['observations'],s['main']['exact'])
    assert adverse()==expected['adverse']
    if full:
        new,checkpoints=run()
        assert checkpoints.keys()==records.keys()
        for k,r in new['groups'].items():
            for field in ('main','direct','linear','whole','outside','other_unseen',
                          'new_sources_accepted','per_source_observations','teacher','rollback'):
                assert r[field]==expected['groups'][k][field]
            assert Learner.restore(checkpoints[k]).fingerprint()==checkpoints[k]['combined']
        extra=stress.run()
        old=json.loads((HERE/'EXTRA.json').read_bytes())
        assert extra['trigger_cases']==old['trigger_cases'] and extra['restored']
        assert json.loads(json.dumps(extra['complement_counts']))==old['complement_counts']
        print('All updates and stress tests passed.')
if __name__=='__main__':verify('--all' in sys.argv)
