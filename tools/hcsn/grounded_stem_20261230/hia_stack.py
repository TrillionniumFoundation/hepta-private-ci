"""Five roles in a physical stem, CPU only. The reserved field is allocated before division."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
from hia_stack_route import h,replay
import hia_child_pft as pft
need=h.need


def sig(x):
    return hashlib.sha256(x.tobytes(order="C")).hexdigest()


def run(weights):
    scope,booking=(h.frozen(k+"_physical.json") for k in ("scope","booking"))
    fields=np.asarray(scope["table"],np.int64)
    terms=np.asarray(booking["table"],np.int64)
    need(fields.shape==(66,56) and terms.shape==(17,15),"field schema")
    old=h.assemble(weights)
    old_key=old.digest()
    need(old_key==h.frozen("hia_child_results.json")["records"]["child"]["model"],"old digest")
    q0,err0,l0=h.read(old)
    old_act=old.actions()
    need(old_act==scope["act"]==booking["act"],"action profile")
    z=np.zeros((1017,955),dtype=np.int64)
    z[:,15:]=q0
    need(np.array_equal(z[:48,917:],fields[:48,18:]),"turn coordinates")
    delta=np.zeros_like(z)
    delta[48:66,899:917]=fields[48:,:18]
    extra=np.zeros_like(z)
    extra[66:83,:15]=terms
    need(not ((z!=0)&((delta!=0)|(extra!=0))).any(),"namespace overlap")
    need(np.count_nonzero(delta)==14 and np.count_nonzero(extra)==17,"physical edits")
    stem=h.m.Bank(weights,h.SCALE,z)
    records={}
    start=stem.cfg.width-955-h.m.act.J
    need(start==62,"boundary")
    def probe(bank,key,target):
        before=bank.digest()
        raw,err,latent=h.read(bank)
        need(np.array_equal(raw,target) and np.array_equal(raw,bank.writable),"weight proof "+key)
        need(bank.actions()==old_act and bank.digest()==before,"ACT or mutation")
        # Only the explicit-only ablation is allowed to alter the old draft.
        first=749 if key=="explicit" else 77
        need(np.array_equal(latent[:,first:961],l0[:,first:961]) and np.array_equal(latent[:,979:],l0[:,979:]),"old protected activations")
        records[key]=dict(full=before,raw=sig(latent),projected=sig(raw),error=err,
                          field=sig(bank.w[h.TENSOR]),protected_start=first,legacy_except_intervention=sig(np.c_[latent[:,first:961],latent[:,979:]]))
        return raw,latent
    base,lbase=probe(stem,"reserved",z)
    need(np.array_equal(lbase[:,77:],l0[:,77:]),"extension disturbed original")
    a,b=h.fork(stem),h.fork(stem)
    need(not np.shares_memory(a.w[h.TENSOR],b.w[h.TENSOR]),"sibling alias")
    def apply(bank,edit):
        ij=edit!=0
        need(not bank.writable[ij].any(),"occupied")
        bank.writable[ij]=edit[ij]
    apply(a,delta)
    probe(a,"scope",z+delta)
    apply(b,extra)
    probe(b,"booking",z+extra)
    apply(a,extra)
    final,lfinal=probe(a,"both",z+delta+extra)
    need(np.array_equal(final[:66,899:],fields),"scope binding")
    field=pft.field(a,lfinal,final)
    via=replay(final)
    # A terminal action sent without re-stating the minute is suppressed in the stricter sibling.
    control=h.fork(a)
    control.writable[:961,15:687]=h.slot_rows(True)
    target=final.copy()
    target[:961,15:687]=h.slot_rows(True)
    sibling,lexp=probe(control,"explicit",target)
    need(np.array_equal(lexp[:,62:77],lfinal[:,62:77]) and np.array_equal(lexp[:,749:],lfinal[:,749:]),"explicit intervention escaped draft")
    strict=replay(sibling,False)
    need(strict["events"]!=via["events"],"inactive transition channel")
    apply(b,delta)
    probe(b,"reverse",z+delta+extra)
    need(records["reverse"]==records["both"],"permutation")
    saved=control.digest()
    a.writable[extra!=0]=0
    probe(a,"undo_booking",z+delta)
    need(records["undo_booking"]==records["scope"],"first inverse")
    a.writable[delta!=0]=0
    probe(a,"undo_both",z)
    need(records["undo_both"]==records["reserved"],"second inverse")
    apply(a,delta+extra)
    probe(a,"rewrite",z+delta+extra)
    need(records["rewrite"]==records["both"],"replay")
    need(control.digest()==saved and old.digest()==old_key and stem.digest()==records["reserved"]["full"],"parent drift")
    hidden=lfinal[:,:start]-lbase[:,:start]
    edits=[]
    for i,j in zip(*np.nonzero(delta+extra),strict=True):
        edits.append(dict(tensor_row=int(j+start),tensor_col=int(i+h.m.act.J),value=int(final[i,j])))
    diff=np.count_nonzero(a.w[h.TENSOR]!=stem.w[h.TENSOR])
    need(diff==len(edits)==31,"field count")
    return dict(schema="HCSN5.1",positions=final.size,shape=list(final.shape),tensor=h.TENSOR,
                original=old_key,original_error=err0,act=old_act,records=records,edits=edits,
                address_bound=field,unprotected=dict(total=hidden.size,changed=int(np.count_nonzero(hidden)),
                max_abs=float(np.max(abs(hidden)))),archive=via,explicit_only=strict,device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,allow_nan=False))
