"""Protocol unit tests use only generated data, with no price archive."""
import tempfile
import contextlib
import io
from pathlib import Path
import json
import match
import numpy as np


def make(folder, j, sign=1):
    rows={}
    for k,n in zip('YWXZA',(40,8,8,28,40)):
        t=np.datetime64(f'2026-10-{j:02}T06:00:00','ms').astype(np.int64)+900000*np.arange(n)
        ix=np.flatnonzero(np.arange(n)!=1)
        c=(ix%4).astype('i4')
        b=((ix//4)%2).astype(float)
        post=np.c_[b,1.-b]
        pay=np.full((n,3,2),np.nan)
        pay[ix,:,0]=(2*(c%2)-1)[:,None]*sign*(1.6+.05*b[:,None])
        pay[ix,:,1]=.02
        p=dict(t=t,ix=ix,code=c,age=ix*0,cost=np.full(len(ix),.025),post=post,pay=pay)
        rows.update({k+'_'+field:val for field,val in p.items()})
    np.savez(folder/f'{j:02}.npz',**rows)


def check():
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        doc=root/'pin.json'
        for d in match.DATES[:12]:make(root,d)
        record,w=match.lock(root)
        assert len(list(root.glob('*.npz')))==12 and record['n']==312
        assert record['fit_max_difference']<1.e-10
        doc.write_text(json.dumps(record))
        p=match.read(root,5,'Y')
        assert set(np.unique(match.features(p,'no_first')[:,0]))=={1.}
        for mode in ('direct','no_first','no_reset','no_belief','no_interaction','table','gross'):
            x=match.features(p,mode)
            y=match.target(p,mode)
            z=np.linalg.lstsq(np.vstack([np.tile(x,(8,1)),4*np.eye(x.shape[1])]),
                      np.r_[np.tile(y,8),np.zeros(x.shape[1])],rcond=None)[0]
            np.testing.assert_allclose(z,w[mode],atol=1.e-12,rtol=1.e-12)
        assert np.all(match.apply(p,match.proposals(p,'call',None),.875)==0)
        a=match.apply(p,match.proposals(p,'first',None),0)
        assert a[:4].tolist()==[-1,0,-1,0]
        assert np.all(np.abs(a).reshape(-1,4).sum(1)==2)
        for d in match.DATES[12:]:make(root,d)
        pos=match.trial(root,doc)
        assert pos['bp_compared']==992 and not pos['bp_changes']
        assert pos['clocks']['Y']['arms']['direct']['delete_day']==12
        assert pos['clocks']['Y']['arms']['wait']['pass_day']==0
        for d in match.DATES[12:]:make(root,d,-1)
        neg=match.trial(root,doc)
        assert neg['lock']==pos['lock'] and neg['hashes']!=pos['hashes']
        assert neg['clocks']['Y']['arms']['direct']['pass_day']==0
        make(root,match.DATES[0],-1)
        try:match.trial(root,doc)
        except AssertionError:pass
        else:raise ValueError('mutated fitting input was accepted')
        print('PASS split isolation, 7 independent ridge solves, strict cut, rights, deletion, altered outcomes and lock rejection')


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    with contextlib.redirect_stderr(io.StringIO()):
        check()
