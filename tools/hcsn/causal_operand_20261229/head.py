"""Export the source-only initial physical head. No use of target files."""
import argparse
from pathlib import Path
from trial_operand import ROOT,Transfer,check,digest,np


def export(path):
    engine=Transfer(None)
    original=engine.w
    check(not engine.t and original.shape==(28,1025),'initial')
    with path.open('xb') as f:
        np.savez_compressed(f,weights=original,direction=engine.dual,log_prior=engine.init_scores)
    return verify(path)


def verify(path):
    engine=Transfer(None)
    with np.load(path,allow_pickle=False) as z:
        w=z['weights']
        check(w.dtype==np.dtype('<f4') and np.array_equal(w,engine.w),'head')
        check(np.array_equal(z['log_prior'],engine.init_scores) and np.array_equal(z['direction'],engine.dual),
              'sufficient statistics')
    read=engine.field.H.astype(float) @ w.astype(float).T
    active=float(abs(read[:32]-engine.init_scores.ravel()).max())
    silent=float(abs(read[32]).max())
    check(max(active,silent)<2e-4,'identity')
    return dict(words=w.size,head=digest(w),active=active,silent=silent)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--new',type=Path)
    args=p.parse_args()
    print(export(args.new) if args.new else verify(ROOT/'initial.npz'))
