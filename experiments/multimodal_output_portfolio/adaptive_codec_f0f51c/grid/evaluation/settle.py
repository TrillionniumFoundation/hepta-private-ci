"""Matched risks for the frozen policies, using delivered word and media scores."""

from dataclasses import dataclass

import numpy as np

import contracts
import grading
import menu
import outcome_table as risk
import pricing

import holdout as h

CORE=(*grading.FIELDS,"net","paid","held","second","failure",
      "seen_none","seen_audio","seen_video","seen_both","bytes")
EXTRA=(*grading.FIELDS,"net","edit_text","edit_image","edit_audio","edit_video",
       "purchases","first","second","failure","paid","held","bytes")
COLUMNS=np.array([0,1,2,3,2,3,1,2,3,2])
MAIN=("stop","half","HS","FP","RP")
HEADS=("static","edit","observe","voice","base")


@dataclass(frozen=True)
class Observed:
    utility: np.ndarray
    stats: np.ndarray
    kernel: np.ndarray


def primary(base,actual,quote,*,copy=False):
    root,z=base["root"],base["signal"]
    counts=np.bincount(root,minlength=4)
    pi=risk.marginal(counts,quote)
    q=actual["quality"].copy()
    sizes=actual["sizes"].copy()
    if copy:
        q[:,:,1:]=base["quality"][:,:,1:]
        sizes[:,:,1:]=base["sizes"][:,:,1:]
    u,items=risk.settle(root,z,q,quote)
    prob=items[:,-4:]
    nb=np.sum(prob*sizes.sum(2),axis=1)
    kernel=np.einsum("bj,zjd->bzd",pi,contracts.KERNEL)
    checks=(1-(kernel[root,z]*risk.moment(q[:,:,:4])).sum(-1))/4
    if (
        not np.allclose(checks,u,rtol=0,atol=1e-13)
        or np.any(items[:,11]>items[:,12]+1e-13)
        or not np.allclose(items[:,14],items[:,11]/8,rtol=0,atol=1e-13)
    ):
        raise AssertionError("inconsistent purchase mass")
    return Observed(u,np.column_stack((items,nb)),kernel)


def supplementary(base,actual,plan):
    root,z=base["root"],base["signal"]
    if plan in ("voice","base"):
        pi=np.zeros((4,len(menu.RULES)))
        pi[:,menu.DIRECT.index(4 if plan=="voice" else 0)]=1
    else:
        pi=pricing.marginal(plan)
        if np.bincount(root,minlength=4).tolist()!=plan["counts"]:
            raise ValueError("cohort")
    seen=menu.SEEN
    revised=menu.SELECT.astype(bool)
    q=np.where(revised[None,:,COLUMNS],actual["quality"][:,seen],base["quality"][:,seen])
    sizes=np.where(revised[None],actual["sizes"][:,seen],base["sizes"][:,seen])
    observations=menu.delivered(base["quality"][:,:,:4],actual["quality"][:,:,:4])
    if not np.array_equal(q[:,:,:4],observations[0]):
        raise ArithmeticError("quality composition")
    utility,stats=menu.settle(root,z,observations,pi)
    p=np.einsum("bj,zje->bze",pi,menu.PROB)
    d=p[root,z]
    # Collapse events with the same output but different amounts paid.
    keys=[(s,m) for s,m,_ in menu.EVENTS]
    content=sorted(set(keys))
    indices=[keys.index(x) for x in content]
    kernel=np.zeros((4,4,len(content)))
    for j,key in enumerate(keys):
        kernel[:,:,content.index(key)]+=p[:,:,j]*np.exp(menu.CASH[j]/32)
    check=(1-(kernel[root,z]*np.exp(-4*grading.gross(q[:,indices]))).sum(1))/4
    columns=np.column_stack((
        np.einsum("ie,iek->ik",d,q),stats[:,4:],(d*sizes.sum(2)).sum(1),
    ))
    if (
        not np.allclose(check,utility,rtol=0,atol=1e-13)
        or not np.allclose(columns[:,:4],stats[:,:4],rtol=0,atol=1e-13)
        or not np.allclose(columns[:,18],columns[:,15]/8,atol=1e-13,rtol=0)
        or not np.allclose(columns[:,19],columns[:,11:16].sum(1),rtol=0,atol=1e-13)
        or np.any(columns[:,19]>columns[:,20]+1e-13)
    ):
        raise ArithmeticError("joint payment or quality")
    return Observed(utility,columns,kernel)


def batch(base,actual,plans):
    hp=actual["HP"]
    market={
        "HP":primary(base,hp,plans["HP"]["market"]),
        "stop":primary(base,hp,"stop"),
        "half":primary(base,hp,"half"),
        "HP_copy_media":primary(base,hp,plans["HP"]["market"],copy=True),
        "copy":primary(base,base,"stop"),
        **{arm:primary(base,actual[arm],plans[arm]["market"]) for arm in ("HS","FP","RP","HO")},
    }
    outputs={}
    for unit in ("rule","event"):
        menu_plans=plans["HP"][unit]
        outputs[unit]={
            k:supplementary(base,hp,menu_plans.get(k,k))
            for k in ("full",*HEADS)
        }
    return {"market":market,**outputs}
