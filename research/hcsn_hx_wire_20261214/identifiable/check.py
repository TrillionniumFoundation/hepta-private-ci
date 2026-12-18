"""Check the archived experiments and their source links without rerunning training."""
from pathlib import Path
import json
import ast
from hashlib import sha256

HERE=Path(__file__).resolve().parent


def load(name,source):
    filename='results.json' if name=='recover' else name+'.json'
    row=json.loads((HERE/filename).read_text())
    for field,path in [('code',name+'.py'),('source',source)]:
        data=(HERE/path).read_bytes()
        ast.parse(data.decode())
        assert sha256(data).hexdigest()==row[field],path
    return row


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    base=load('recover','../debt_put/arc.py')
    codec=load('codec','recover.py')
    collision=load('collision','codec.py')
    for s in ('13','41','97'):
        runs=base[s]['runs']
        for name in ('minimal','rotating4'):
            row=runs[name]
            assert row['scalars']==1456 and row['head']['n']*10==330
            assert row['n_queries']==(91 if name=='minimal' else 364)
            assert row['violations']==0 and all(v['rank']==v['cols'] for v in row['blocks'])
            err=row['errors']
            assert max(err['relative'],err['head_relative'])<1e-10
            assert err['audio']['flips']==err['digits']['flips']==0
        assert base[s]['permutation']['relative']>1.
        assert abs(codec[s]['fixed']['errors']['relative']-runs['bits8_moment']['errors']['relative'])<1e-10
        for label in ('fixed','horizon','predictive'):
            assert codec[s][label]['scalars']==5824 and codec[s][label]['clipped']==0
        assert codec[s]['predictive']['errors']['relative']<codec[s]['fixed']['errors']['relative']
    for key in ('fixed','predictive'):
        c=collision[key]
        assert c['replay_bitwise'] and c['transcript_scalars']==5824
        assert c['relative']>.05 and c['audio']['flips']+c['digits']['flips']>0
    fiber=load('fiber','recover.py')
    assert fiber['bitwise_quantized'] and fiber['score_error']<1.e-10
    assert fiber['rank']==1320 and fiber['nominal_nullity']==466
    assert fiber['hidden_delta']>1.e-4 and fiber['preserved_barriers']==5824
    terminal=load('terminal','fiber.py')
    for key in ('n179_radius0','n179_radius2','n240_radius2'):
        assert terminal[key]['jacobian']['rank']==1786
    for key in ('n179_radius2','n240_radius2'):
        trace=terminal[key]['trajectory']
        assert trace[-1][1]<trace[0][1]
    print('Verified source digests, ranks, active recovery, quantization and terminal scores.')
