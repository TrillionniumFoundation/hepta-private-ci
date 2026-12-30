"""Attach the measured F score envelope to two independently verified bounds."""
import argparse
import json
from fractions import Fraction as F
from replay import np, OUT, sha, save_json
from continuum import run

ARCHIVED = '07818d97d4ed7bcfc8687eadb0904fc3760857c5465a17ad9f9c71b2113601b6'
DIAMETER = F(3484,100)
ENVELOPE = F(128,10000)


def check(features,outcome,measurements):
    assert __debug__
    assert sha(measurements)==ARCHIVED
    with np.load(features,allow_pickle=False) as view, np.load(measurements,allow_pickle=False) as batch:
        # Numeric arrays only. No archive names, object arrays or weights.
        raw=batch['parent'].astype(float)
        witness=batch['witness'].astype(float)
        stats=batch['summary'].astype(float)
        index=int(batch['index'])
        diameter=float(batch['Fmax'])
        assert raw.shape==(935,7) and witness.shape==(3,935,7)
        assert stats.shape==(114,3,3,3) and 0<=index<114
        assert np.isfinite(stats).all() and np.all(stats>=0)
        assert F(0)<F(diameter)<DIAMETER
        sizes=[len(view[k+'_z']) for k in 'BCF']
        assert sizes==[224,229,482] and np.array_equal(raw,np.vstack([view[k+'_z'] for k in 'BCF']))
        left=0
        for j,size in enumerate(sizes):
            right=left+size
            contrast=witness[:,left:right]-raw[left:right]
            actual=np.ptp(contrast,axis=2).max(1)
            assert np.max(np.abs(actual-stats[index,:,j,0]))<1.e-8
            left=right
        scores=stats[:,:,2,0]
        assert int(np.argmax(scores[:,0]))==index
        maxima=scores.max(0).tolist()
        assert max(maxima)==maxima[0] and F(maxima[0])<ENVELOPE
    results=[]
    for ticks in (3000,4000):
        run(features,outcome,ticks=ticks)
        file=OUT / f'continuum_{ticks}_summary.json'
        proof=json.loads(file.read_text())
        assert proof['oscillation']==ticks/10**5
        bound=max(r['highest_relative'] for r in proof['sides'])
        assert bound<0
        cap=F(ticks,10**5)
        for residual in (F(0),ENVELOPE):
            # The rounded-down integer multiple of 1e-6 is conservative.
            units=int((cap-residual)*10**6//DIAMETER)
            total=DIAMETER*F(units,10**6)+residual
            assert total<=cap<total+DIAMETER/10**6
            results.append(dict(oscillation=float(cap),relative_upper=bound,
                fixed_archive_envelope=float(residual),additional_norm=units/10**6,
                combined_upper=float(total),proof=proof['proof']))
    report=dict(measurements=ARCHIVED, max_measured_diameter=diameter,
                measured_maxima=maxima, diameter_upper=float(DIAMETER),
                envelope_upper=float(ENVELOPE), bounds=results)
    save_json(OUT/'archive_f_summary.json',report)
    print(report,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('features','outcome','measurements'):
        parser.add_argument(name)
    check(**vars(parser.parse_args()))
