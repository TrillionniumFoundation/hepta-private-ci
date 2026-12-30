"""Known-source replay, synthetic controls and selective classification."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np
from domain import AUTHORITY, HERE, ROOT, KEYS, DomainGate, check, sha, support, t
sys.path.insert(0,str(ROOT/"optical_balance"))
import external
import balance

CAL = "1faed9b9d5b6518492051d15ed55a7046491acdd37e253165ca0f954b409ed3f"
EXTERNAL = "66c2c0fd064e169c72439841f44aecfd31ea32bf8db22a3de52ed9551cd07ee0"
BALANCE = "98730875c7abb0a10f9941dd24ff78da3fd1dfb4a553059fdda772086448253f"
MODELS = ("literal", "balanced_third")


def digest_indices(x):
    return sha(np.asarray(x,dtype="u1").tobytes())


def load_json(path,digest=None):
    raw=path.read_bytes()
    if digest is not None:
        check(sha(raw)==digest)
    return json.loads(raw)


class Recognizers:
    def __init__(self, data, heads, child):
        lock=load_json(balance.HERE/"LOCK.json", BALANCE)
        check(external.identity()==lock)
        initial=load_json(ROOT/"optical"/"RESULTS.json",lock["base"])
        final=load_json(balance.HERE/"DIAGNOSTIC.json")["arms"]["inherited_clock"]
        x, f=support(data/"optdigits.tra")
        self.gate=DomainGate(x,f,load_json(HERE/"CALIBRATION.json",CAL))
        self.keys=f
        optical=initial["fields"]["literal_clock"]
        with np.load(child/"optical.npz",allow_pickle=False) as saved:
            a,y,v=saved["prototypes"],saved["ids"],saved["field"]
            check(np.array_equal(saved["keys"],f))
        check(t.fingerprint(f,a,y)==optical["key_fingerprint"])
        check(sha(v.tobytes())==optical["field_sha256"] and v.dtype==np.dtype("<f4"))
        base, ids=balance.templates(heads,"inherited")
        c=t.embed(base,"clock")
        check(t.fingerprint(f,c,ids)==final["keys_sha256"])
        w=np.fromfile(balance.HERE/"weights"/"balanced.f32",dtype="<f4").reshape(3823,10)
        check(sha(w.tobytes())==final["v_sha256"])
        self.readouts={MODELS[0]:(a,y,0,v),MODELS[1]:(c,ids,np.asarray(final["bias"]),w)}
        self.expected=(initial["arms"]["literal_clock_graph"],final["graph"])

    def analyze(self, images):
        masks,ranks,scores,f=self.gate.assess(images)
        valid=masks["valid"]
        predictions={}
        if valid.any():
            hood=balance.neighbors(f[valid],self.keys)
        for k,(c,y,b,v) in self.readouts.items():
            pred=np.full(len(images),-1,np.int32)
            confidence=np.zeros(len(images))
            if valid.any():
                dist=balance.predict(hood,t.scores(f[valid],c,y),b,v)
                check(np.isfinite(dist).all())
                pred[valid]=dist.argmax(1)
                confidence[valid]=dist.max(1)
            predictions[k]=(pred,confidence)
        return masks,ranks,scores,predictions

    def advice(self, images):
        """Return a proposed class or None. No probability is an action permission."""
        masks,_,_,out=self.analyze(images)
        return [dict(authority=AUTHORITY, accepted=bool(ok),
                     digits={k:int(v[0][i]) if ok else None for k,v in out.items()})
                for i,ok in enumerate(masks["joint"])]


def suite():
    known=16*np.random.default_rng(271828).integers(0,2,size=(256,8,8))
    uniform=np.random.default_rng(8141).integers(0,17,size=(256,8,8))
    coarse=16*np.random.default_rng(8142).integers(0,2,size=(256,4,4)).repeat(2,1).repeat(2,2)
    dim=np.random.default_rng(8143).integers(6,11,size=(256,8,8))
    rng=np.random.default_rng(8144)
    stripes=16*rng.integers(0,2,size=(256,8,1)).repeat(8,2)
    stripes[::2]=stripes[::2].transpose(0,2,1).copy()
    return dict(known_binary=known,uniform=uniform,coarse=coarse,dim=dim,stripes=stripes)


def changes(x):
    gap=x.copy()
    gap[:,3:5,:]=0
    shift=np.zeros_like(x)
    shift[:,:,2:]=x[:,:,:-2]
    return dict(contrast=4+x*.5,drop_two_rows=gap,mirror=x[:,:,::-1],
                shift_two=shift,rotate_180=x[:,::-1,::-1])


def stats(mask,pred,y):
    ok=pred==y
    n=len(y)
    m=int(mask.sum())
    correct=int((mask&ok).sum())
    return dict(accepted=m, coverage=m/n, accepted_correct=correct,
                selective_accuracy=correct/m if m else None, answered_errors=m-correct,
                rejected_correct=int((~mask&ok).sum()), rejected_errors=int((~mask&~ok).sum()),
                correct_of_all=correct/n, error_of_all=(m-correct)/n)


def counts(labels,mask):
    return np.bincount(labels[mask],minlength=10).tolist()


def masks_summary(masks,ranks):
    joint=masks["joint"]
    good=masks["valid"]
    n=len(joint)
    reasons=good[:,None] & (60*ranks<=824)
    check(np.array_equal(joint,good & ~reasons.any(1)))
    return dict(n=n,valid=int(good.sum()),covered=int(joint.sum()),coverage=float(joint.mean()),
                primary_mask_sha256=digest_indices(joint), format_rejected=int((~good).sum()),
                reason_counts_including_overlap=dict(zip(KEYS,reasons.sum(0).tolist())),
                solely_rejected_by=dict(zip(KEYS,(reasons & (reasons.sum(1,keepdims=True)==1)).sum(0).tolist())))


def natural(record,y):
    masks,ranks,_,decisions=record
    check(masks["valid"].all())
    out=masks_summary(masks,ranks)
    out["class_total"]=np.bincount(y,minlength=10).tolist()
    out["class_accepted"]=counts(y,masks["joint"])
    for name,(pred,conf) in decisions.items():
        all_masks={**masks,"score_090":(conf>=.90)&masks["valid"]}
        out[name]={k:stats(mask,pred,y) for k,mask in all_masks.items()}
        out[name].update(prediction_sha256=digest_indices(pred),
                         class_total_correct=counts(y,pred==y),
                         class_accepted_correct=counts(y,masks["joint"]&(pred==y)),
                         high_score_accepted_errors=int(((conf>=.9)&masks["joint"]&(pred!=y)).sum()))
    return out


def synthetic(record,reference=None):
    masks,ranks,_,decisions=record
    out=masks_summary(masks,ranks)
    out["marginal_accepts"]={k:int(masks[k].sum()) for k in KEYS}
    for name,(pred,conf) in decisions.items():
        primary=masks["joint"]
        high=(conf>=.90)&masks["valid"]
        row=dict(max_score=float(conf.max()),score_090=int(high.sum()),
                 score_090_and_joint=int((high&primary).sum()))
        if reference is not None:
            old=reference[3][name][0]
            both=reference[0]["joint"] & primary
            row.update(accepted_changed=int(((pred!=old)&primary).sum()),accepted_before_and_after=int(both.sum()),
                       accepted_both_changed=int(((pred!=old)&both).sum()))
        out[name]=row
    return out


def main(data,heads,child):
    model=Recognizers(data,heads,child)
    # Calibration is a separately built, pinned artifact. Neither evaluation set enters it.
    raw=(data/"optdigits.tes").read_bytes()
    check(sha(raw)=="6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8")
    opt=t.sensor(raw,1797)
    second=load_json(balance.HERE/"EXTERNAL.json",EXTERNAL)
    ext=(data/"semeion.data").read_bytes()
    check(sha(ext)==second["source_digest"])
    sem=16*(external.overlap(8)@external.sample(ext)@external.overlap(5).T)
    base=model.analyze(opt)
    outside=model.analyze(sem)
    noise={name:synthetic(model.analyze(x)) for name,x in suite().items()}
    interventions={name:synthetic(model.analyze(x),base) for name,x in changes(opt).items()}
    # First interpretation of the two evaluation label columns.
    opt_report=natural(base,t.labels(raw,1797))
    sem_report=natural(outside,external.truth(ext))
    initial, final=model.expected
    check(opt_report["literal"]["prediction_sha256"]==initial["predictions"])
    check(opt_report["balanced_third"]["prediction_sha256"]==final["predictions"])
    expected=second["models"]["clock"]
    check(sem_report["literal"]["class_total_correct"]==expected["literal"]["old_by_class"])
    check(sem_report["balanced_third"]["prediction_sha256"]==expected["source"]["predictions"])
    check(sem_report["balanced_third"]["class_total_correct"]==expected["source"]["new_by_class"])
    return dict(scope="retrospective selective classification, known sources",authority=AUTHORITY,
                calibration_sha256=CAL,optical_balance_lock_sha256=BALANCE,external_sha256=EXTERNAL,
                optdigits=opt_report,semeion=sem_report,noise=noise,perturbations=interventions,
                script_sha256=sha(Path(__file__).read_bytes()))


def args():
    p=argparse.ArgumentParser()
    for name in ["data","heads","child"]:
        p.add_argument(name,type=Path)
    return vars(p.parse_args())


if __name__=="__main__":
    print(json.dumps(main(**args()),sort_keys=True,indent=2,allow_nan=False))
