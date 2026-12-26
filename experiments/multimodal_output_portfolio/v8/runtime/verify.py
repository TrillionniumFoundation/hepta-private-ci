"""Check aggregate consistency and v7 comparisons without access to GRID or model data."""
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent
REF=HERE.parents[1]/'v7/results'


def run():
    reports=json.loads((HERE/'runs.json').read_text())
    if (HERE/'precision.json').exists():
        reports.update(json.loads((HERE/'precision.json').read_text()))
    history=json.loads((REF/'hybrid_replay.json').read_text())
    for key,report in reports.items():
        source,policy=report['source'],report['policy'].removesuffix('q')
        if source=='audio':
            ref=json.loads((REF/f'hybrid_{policy}.json').read_text())
        else:
            ref={k:v[policy] for k,v in history[str(report['seed'])].items()}
        hits=total=macs=0
        times=[0.,0.,0.,0.,0.]
        assert set(report['request_ms'])==set('BMLD')
        assert all(ms[0]==28 and ms[1]>0 and ms[2]>0 for ms in report['request_ms'].values())
        for group,n in [('evaluation',64),('external',128),('replica',256)]:
            v=report['splits'][group]
            baseline=ref[group]
            counts=v['mask_counts']
            assert len(counts)==16 and sum(counts)==n//4 and not sum(counts[::2])
            tiles=n//4+sum(k*sum(c for i,c in enumerate((1,64,48,192)) if m&(1<<i))
                          for m,k in enumerate(counts))
            assert v['peak_macs']<=397312 and v['total_macs']==512*tiles
            assert v['n']==n and v['observations']==[n,n//2,n//4] and v['files']==4*n
            assert v['first_changes']==v['mask_changes']==0
            if policy=='post':
                assert v['second_changes']==0
            if report['policy'].endswith('q'):
                assert v['decimal_changes']==0
            assert v['same_v7_counts']==(counts==baseline['masks'])
            assert abs(v['expected'][0]-baseline['expected'][0]-v['expected_minus_v7'])<1.e-9
            if source=='audio':
                assert v['same_v7_bundle']==(v['bundle_sha256']==baseline['sha256'])
                if not report['policy'].endswith('q'):
                    assert v['same_v7_bundle'] and v['actual']==baseline['actual']
            hits+=v['actual']['correct']
            macs+=v['total_macs']
            total+=v['second_changes']
            for i,t in enumerate([sum(v['observations_sec']),v['decision_plus_inputs_sec'],
                                 v['decode_sec'],v['file_sec'],v['ack_sec']]):
                times[i]+=t
        print(key,hits,total,macs,round(sum(times),4),[round(v,4) for v in times])


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    run()
