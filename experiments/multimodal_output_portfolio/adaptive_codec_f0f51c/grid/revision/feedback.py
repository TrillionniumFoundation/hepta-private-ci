"""One paid reference evaluation. Labels and candidate heads are never inputs."""

import numpy as np

import gauge
import menu
import render_selected
import score_rows


def disclose(view,draft,reference):
    if view.seen not in (1,2) or draft.shape!=(len(view.prompts),):
        raise ValueError("one observation")
    g,norm,cut=reference
    trunk=render_selected.trunk(view,g,"H",norm)
    logits=render_selected.words(trunk,g,view.cue)
    changed=(logits.argmax(1)!=draft).astype(np.int64)
    energy=gauge.paid(cut,view.seen,view.observe(view.seen))
    return changed,energy


def possible(raw,draft,reference):
    """Counterfactual evaluator, never called by the single-path service."""
    n=len(raw["audio"])*2
    if draft.shape!=(n,):
        raise ValueError("draft")
    d=np.zeros(n,dtype=np.int64)
    z=d.copy()
    for batch,ids,cue in score_rows.blocks(n//2,32):
        for which in (1,2):
            view=score_rows.evidence(raw,ids,cue,which)
            changed,energy=disclose(view,draft[batch],reference)
            d[batch]+=which*changed
            z[batch]+=which*energy
    return d,z


def fold(b,z,observed,u):
    """Every pricing cell is indexed by the original environment, even for D."""
    if (
        observed.shape!=b.shape or not np.isin(observed,range(4)).all()
        or observed.dtype.kind not in "iu"
    ):
        raise ValueError("signal type")
    bucket=4*b+z
    count=np.bincount(bucket,minlength=16).reshape(4,4)
    weight=count+count.mean(1,keepdims=True)/8
    gain=np.zeros((16,len(menu.RULES)))
    for bit in range(4):
        ids=observed==bit
        np.add.at(gain,bucket[ids],u[ids]@menu.PROB[bit].T)
    gain=gain.reshape(4,4,-1)
    return (gain+gain.mean(1,keepdims=True)/8)/weight[:,:,None]


def calibrate(base,candidate,d,original):
    b,z=base["root"],base["signal"]
    _,_,u=menu.delivered(base["quality"][:,:,:4],candidate["quality"][:,:,:4])
    prior,e=menu.table(b,z,u,unit="rule")
    if prior.tolist()!=original["signals"] or e.tolist()!=original["table"]:
        raise ArithmeticError("failed to restore original dev calibration")
    new=fold(b,z,d,u)
    static=menu.MENUS["static"]
    err=float(np.max(abs(e-fold(b,z,z,u))))
    common=float(np.max(abs(new[:,:,static]-e[:,:,static])))
    if max(err,common)>2e-14:
        raise ArithmeticError("common signal-independent terms")
    # Keep the original bytes for mathematically equal columns.
    new[:,:,static]=e[:,:,static]
    return dict(signals=prior.tolist(),D=new.tolist(),E=e.tolist(),
                recovered=err,static=common)
