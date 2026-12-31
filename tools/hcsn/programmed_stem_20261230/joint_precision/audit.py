"""Consistency checks over both frozen reports. Does not regenerate models."""
import json
from pathlib import Path

D=Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError('assertions required')


def verify(key):
    main=json.loads((D/('PRECISION_'+key+'.json')).read_bytes())
    extra=json.loads((D/('FOLLOWUP_'+key+'.json')).read_bytes())
    assert main['tensors']==(256 if key=='05' else 320)
    assert main['requiredFlips']==16085
    for name,arm in main['results'].items():
        for tag in ('base','child'):
            for kind in ('project','dense'):
                record=arm[tag][kind]
                assert record['wrongAccepted']==0 and record['illegalAccepted']==0
                assert record['correct']+record['rejected']==record['validRows']
                if name in ('f32','fix16','fixBF','endpoints','compact'):
                    assert record['low']>.9 and record['illegalPeak']<.01
                if name in ('f16','input32','read32'):
                    assert record['wrongBits']==0 and record['rejected']>0
                    assert record['illegalViolation']==record['invalidRows']
                if name in ('i8','bf16'):
                    assert record['wrongBits']>0 and record['correct']==0
            if name not in ('i8','bf16'):
                assert not any(arm['edit'][k] for k in ('extra','missed','outsideFlips'))
    assert extra['compact']['failuresRejected']==4
    assert extra['compact']['packet']==main['compact']['base']
    assert extra['compact']['overlay']==main['compact']['overlay']
    for tag in ('base','child'):
        assert extra['compact'][tag]['sameBytes']
        assert extra['compact'][tag]['labels']==main['source' if tag=='base' else 'target']
        for name,arm in extra['results'].items():
            for mode in ('project','dense'):
                v=arm[tag][mode]
                assert v['wrongBits']==v['illegalViolation']==0
                if name=='fix8':
                    assert v['firstRejected']==extra['flagged']
                else:
                    assert v['low']>.9 and v['rejected']==0
            assert arm['edit']['extra']==arm['edit']['missed']==0
    assert len(extra['flagged'])==(0 if key=='05' else 5)
    print(key,'OK')


for k in ('05','10'):
    verify(k)
