"""Executable digit organ, protected PFT readout, no action authority."""
from dataclasses import dataclass, replace
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import numpy as np

import audio_cell
from pen_cell import PenHead, read_rows
from compiled_use import propose, verify
from stem import fingerprint

HERE = Path(__file__).resolve().parent
E = np.eye(10)
DIGITS = np.arange(10)
LEFT = np.repeat(DIGITS,10)
RIGHT = np.tile(DIGITS,10)
# 20 -> 100 ReLU conjunctions -> 10 outputs. Each column is a rule.
CONJ = np.vstack([E[LEFT].T, E[RIGHT].T])
SUM = E[(LEFT+RIGHT)%10]
SUB = E[(LEFT-RIGHT)%10]
MATCH = (LEFT==RIGHT).astype(float)


def load_pft():
    rel = "tools/parameter_field/observable_readout.py"
    src = next(p/rel for p in HERE.parents if (p/rel).is_file())
    b = src.read_bytes()
    if sha256(b).hexdigest()!=PFT_SOURCE:
        raise RuntimeError("PFT source mismatch")
    spec = importlib.util.spec_from_file_location("observable_readout",src)
    pft = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = pft
    spec.loader.exec_module(pft)
    return pft


PFT_SOURCE = "9781cfd4c316bdbbf7148be2c65e3351c85c43008bcc58fe9f053ae7c2f18487"


@dataclass(frozen=True)
class Cell:
    family: str
    role: str
    task: str
    parent: str
    generation: int
    weights: np.ndarray

    @property
    def key(self):
        desc = [self.family,self.role,self.task,self.parent,self.generation,fingerprint(self.weights)]
        return sha256(json.dumps(desc).encode()).hexdigest()

    def split(self,family,role,task,weights):
        roles = {"PERC":"Representation","PRED":"Predictor","CTRL":"Decision",
                 "VERIFY":"Evaluator","MEM":"MemoryRead","ACT":"ActionProposal",
                 "LEARN":"Plasticity"}
        if roles.get(family)!=role or not task or not np.isfinite(weights).all():
            raise ValueError("invalid specialization")
        w = np.copy(weights)
        w.flags.writeable = False
        return Cell(family,role,task,self.key,self.generation+1,w)


def events(left,right):
    a,b = np.asarray(left),np.asarray(right)
    if (a.ndim!=1 or a.shape!=b.shape or not a.size or a.dtype.kind not in 'iu'
            or b.dtype.kind not in 'iu' or a.min()<0 or b.min()<0 or max(a.max(),b.max())>9):
        raise ValueError("digit observations only")
    pairs = np.maximum(0,np.column_stack([E[a],E[b]])@CONJ-1)
    s = pairs@SUM
    return s,pairs@SUB,pairs@MATCH


def lp(logits):
    v = logits-logits.max(1,keepdims=True)
    return v-np.log(np.exp(v).sum(1,keepdims=True))


def guarded_edit(W,old,edit,targets):
    # Work in the right nullspace of the old observations. Fit *residual*
    # logits in centered coordinates, never divide by small lost singular modes.
    pft = load_pft()
    _,s,vt = np.linalg.svd(old,full_matrices=True)
    rank = int(np.sum(s>1e-11*s[0]))
    z = vt[rank:].T
    if not z.size:
        raise ValueError("no protected directions remain")
    hz = edit@z
    centered = targets-edit@W.T
    if np.max(abs(hz))<1e-11:
        raise ValueError("edit collides with protected coordinates")
    r = pft.solve_observable_readout(hz,lp(centered),rcond=1e-10)
    info = r.diagnostics
    if info["smallest_retained_singular_value"]<1e-6:
        raise ValueError("insufficient separation")
    delta = r.field@z.T
    candidate = W + delta
    drift = float(np.max(np.abs(old@delta.T)))
    err = float(np.max(abs(lp(edit@candidate.T)-lp(targets))))
    if max(drift,err)>1e-9 or not np.isfinite(candidate).all():
        raise ValueError("protection or fit failed")
    return candidate,dict(old_rank=rank,edit_rank=info["numerical_rank"],
                          sigma_min=info["smallest_retained_singular_value"],
                          delta_norm=float(np.linalg.norm(delta)),drift=drift,logp_error=err)


def differentiate():
    s,t,_ = events(LEFT,RIGHT)
    h0 = np.column_stack([s,s*0])
    h1 = np.column_stack([s,t-s])
    root = Cell("stem","shared","paired-digit-v1","source",0,CONJ.copy())
    root.weights.flags.writeable = False
    parent = root.split("CTRL","Decision","sum",np.column_stack([4*E,0*E]))
    # Select a basis using feature rank only. Semantics of both operations
    # were programmed into the feature maps before solving the readout.
    basis = []
    for i in range(100):
        if np.linalg.matrix_rank((t-s)[basis+[i]],tol=1.e-9)>len(basis):
            basis.append(i)
    w,diag = guarded_edit(parent.weights,h0,h1[basis],4*t[basis])
    child = parent.split("CTRL","Decision","sum+sub",w)
    verify_cell = root.split("VERIFY","Evaluator","equal",MATCH)
    blocked = []
    for name,k,v in (("protected_conflict",h0[[1]],4*t[[1]]),
                     ("duplicate_conflict",h1[[1,1]],4*t[[1,2]])):
        try:
            guarded_edit(parent.weights,h0,k,v)
        except ValueError as exc:
            blocked.append([name,type(exc).__name__])
        else:
            raise RuntimeError("accepted conflicting edit")
    old_ok = (h0@w.T).argmax(1)==s.argmax(1)
    new_ok = (h1@w.T).argmax(1)==t.argmax(1)
    if not (old_ok.all() and new_ok.all() and len(basis)==8):
        raise RuntimeError("exhaustive arithmetic qualification failed")
    retained = np.delete(new_ok,basis)
    report = dict(parent=parent.key,child=child.key,child_generation=child.generation,
                  parent_unchanged=bool(np.array_equal(parent.weights,np.column_stack([4*E,0*E]))),
                  basis=basis,checks=diag,old_correct=int(old_ok.sum()),new_correct=int(new_ok.sum()),
                  outside_basis_correct=int(retained.sum()),blocked=blocked,
                  independent_copy=not np.shares_memory(parent.weights,child.weights),
                  original_sub_correct=int(np.sum((h1@parent.weights.T).argmax(1)==t.argmax(1))),
                  child_weights=child.weights.tolist())
    return parent,child,verify_cell,report


def infer(left,right,child,verifier):
    s,d,_ = events(left,right)
    h0 = np.column_stack([s,s*0])
    h1 = np.column_stack([s,d-s])
    ok = np.maximum(0,np.column_stack([E[left],E[right]])@CONJ-1)@verifier.weights
    return (h0@child.weights.T).argmax(1),(h1@child.weights.T).argmax(1),ok==1


def combine(data,checkpoint):
    # The evaluation fields below are inaccessible to infer and the decision mask.
    xy,pen_y = read_rows(data,"test")
    pcm,lens,voice_y,info = audio_cell.read_split(data/"fsdd","test")
    if info["pcm_sha256"]!=json.loads((HERE/"AUDIO_TEST.json").read_text())["inputs"]["pcm_sha256"]:
        raise RuntimeError("audio mismatch")
    h = PenHead.load(checkpoint)
    expected = json.loads((HERE/"PEN_LOCK.json").read_text())["heads"]["paired"]["deployed_research_copy"]
    if h.digest()!=expected or h.arm!="paired":
        raise ValueError("unexpected paired checkpoint")
    a = h.logits(xy).argmax(1)
    idx = np.arange(len(xy))%len(voice_y)
    b = audio_cell.logits(pcm,lens).argmax(1)[idx]
    parent,child,verifier,report = differentiate()
    plus,minus,permit = infer(a,b,child,verifier)
    # Typed proposals remain DENY_ALL. Only the proposed digit is encoded.
    cap = sha256(b"offline-digit-codec-no-authority").digest()
    stamps = sha256()
    for v in plus[permit]:
        proposal = propose([("TypeText",str(int(v)))],2,cap,4)
        if verify(proposal,2,cap,4)!=(("TypeText",str(int(v))),) or proposal.authority!="DENY_ALL":
            raise RuntimeError("proposal mismatch")
        stamps.update(proposal.proposal_digest)
    y = voice_y[idx].astype(int)
    u = pen_y.astype(int)
    good = (a==u)&(b==y)
    results = dict(n=len(a),distinct_audio=len(voice_y),pen_correct=int((a==u).sum()),
                   voice_correct_before_repeat=int((b[:len(voice_y)]==voice_y).sum()),
                   plus=int((plus==(u+y)%10).sum()),minus_posthoc=int((minus==(u-y)%10).sum()),
                   both_correct=int(good.sum()),sum_errors_cancel=int(((plus==(u+y)%10)&~good).sum()),
                   equal_decision_correct=int((permit==(u==y)).sum()),
                   true_equal=int((u==y).sum()),declared_equal=int(permit.sum()),
                   proposals_both_correct=int((permit&good).sum()),
                   wrong_proposals=int((permit&~good).sum()),authority="DENY_ALL",
                   proposal_digest=stamps.hexdigest(),programmed_edit=report,
                   first_20_predicted_digits=plus[:20].tolist(),
                   first_20_reference_digits=((u+y)%10)[:20].tolist())
    results["controls"] = {}
    for arm in ["reset","mean","raw","attention","no_theta"]:
        pred = audio_cell.logits(pcm,lens,arm=arm).argmax(1)[idx]
        alt = infer(a,pred,child,verifier)[0]
        results["controls"][arm] = int((alt==(u+y)%10).sum())
    return results


if __name__=="__main__":
    print(json.dumps(combine(Path(sys.argv[1]),Path(sys.argv[2])),allow_nan=False,indent=2))
