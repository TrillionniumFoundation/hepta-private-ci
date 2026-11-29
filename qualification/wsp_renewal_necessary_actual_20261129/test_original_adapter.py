"""Manufactured archive/source-binding controls only; no private data or optimizer."""
import copy
import io
import json
import unittest
import zipfile
import numpy as np
import necessary_dual
import safe_q
from test_necessary_dual import fixture, merge
from bound_audit import encode_proof
import original_adapter as A

METHOD = "1"*64


def encoded(value):
    return A.canonical(value)+b"\n"


def npz(**values):
    stream=io.BytesIO();np.savez_compressed(stream,**values);return stream.getvalue()


def prepared():
    worlds,q,lam,ids=fixture(merge())
    index=next(i for i,r in enumerate(ids) if r["node"]==3 and r["rival"]==5)
    lam[index]=1.
    data=necessary_dual.reconstruct(worlds,q,lam,{})
    _,matrix,outer,identities,_,_,binding=data
    proof=encode_proof(safe_q.exact_dual(matrix,outer,lam,q,{},lambda:None))
    parent=np.vstack([np.asarray(q),np.zeros((1,49))])
    rawvectors=npz(point=np.zeros(147),multipliers=lam)
    rawrhs=npz(inner=outer.copy(),outer=outer)
    system=dict(fit=37,rows=len(outer),dimensions=147,method_sha256=METHOD,
        parent_head_sha256=A.audit.array_digest(parent),rhs_archive=A.pin(rawrhs),
        matrix_sha256=binding["matrix_sha256"],inner_rhs_sha256=A.audit.array_digest(outer),
        outer_rhs_sha256=binding["outer_rhs_sha256"],identities=identities)
    result=dict(status="EXACT_OUTER_CELL_EXCLUDED",candidate_created=False,certificate=proof,
        work=dict(solvers=dict(inner=dict(returned_vectors_artifact=A.pin(rawvectors),outer_bound=proof))))
    names={key:"37/"+name for key,name in dict(system="SYSTEM.json",rhs="RECORDED_RHS.npz",
        vectors="INNER_RETURNED_VECTORS.npz",bound="INNER_MULTIPLIER_OUTER_BOUND.json",result="RESULT.json").items()}
    members={names["system"]:encoded(system),names["rhs"]:rawrhs,names["vectors"]:rawvectors,
        names["bound"]:encoded(proof),names["result"]:encoded(result)}
    expected=dict(result=A.pin(members[names["result"]]),vectors=A.pin(rawvectors),original=proof)
    receipt=dict(raw_result_sha256=expected["result"]["sha256"],raw_result=result,phase_qualified=True)
    return worlds,parent,names,members,expected,receipt,binding["source_sha256"]


def invoke(case, work=None, positive=True):
    worlds,parent,names,members,expected,receipt,sources=case
    return A.audit_parent(37,parent,worlds,members,names,expected,receipt,sources,METHOD,
                          {} if work is None else work,positive_control=positive)


def archive(members):
    rows=[dict(path=k,**A.pin(v)) for k,v in members.items()]
    raw=io.BytesIO()
    with zipfile.ZipFile(raw,"w",zipfile.ZIP_DEFLATED) as z:
        for k,v in members.items():z.writestr(k,v)
        z.writestr("ARTIFACT_MEMBERS.json",encoded(dict(members=rows)))
    return raw.getvalue()


class BindingTests(unittest.TestCase):
    def test_complete_archive_and_original_fraction_positive_control(self):
        case=list(prepared());raw=archive(case[3]);work={}
        members,manifest=A.archive_members(raw,A.pin(raw),work)
        self.assertEqual(members,case[3]);self.assertEqual(work["original_members_verified"],5)
        case[3]=members;result=invoke(case,work)
        self.assertTrue(result["positive_control_passed"])
        self.assertTrue(result["original_full_fraction_identity_verified"])
        self.assertEqual(work["original_fraction_identity_checks_completed"],1)
        self.assertEqual(result["original"],result["filtered"])
        self.assertFalse(result["source_owned_authority"])
        self.assertFalse(result["original_point_used_as_candidate"])

    def test_wrong_original_fraction_rejected_before_any_filter(self):
        case=list(prepared());names,members,expected,receipt=case[2:6]
        wrong=copy.deepcopy(expected["original"])
        wrong["lower_bound"]["numerator"]=str(int(wrong["lower_bound"]["numerator"])+1)
        result=copy.deepcopy(receipt["raw_result"]);result["certificate"]=wrong
        result["work"]["solvers"]["inner"]["outer_bound"]=wrong
        members[names["result"]]=encoded(result);members[names["bound"]]=encoded(wrong)
        expected.update(original=wrong,result=A.pin(members[names["result"]]))
        receipt.update(raw_result=result,raw_result_sha256=expected["result"]["sha256"])
        work={}
        with self.assertRaisesRegex(ValueError,"before filtering"):invoke(case,work)
        self.assertEqual(work["original_fraction_identity_checks_attempted"],1)
        self.assertNotIn("original_fraction_identity_checks_completed",work)
        self.assertNotIn("minimum_hit_DPs_attempted",work)
        self.assertNotIn("original_nonzero_rows_classified",work)

    def test_whole_npz_and_original_row_identity_cannot_be_substituted(self):
        case=list(prepared());case[3][case[2]["vectors"]]+=b"x"
        with self.assertRaises(ValueError):invoke(case)
        case=list(prepared());system=json.loads(case[3][case[2]["system"]])
        system["identities"][0]["node"]+=1
        case[3][case[2]["system"]]=encoded(system)
        with self.assertRaisesRegex(ValueError,"binding differs"):invoke(case)

    def test_whole_archive_mismatch_and_source_origin_refuse(self):
        case=list(prepared());raw=archive(case[3]);pin=A.pin(raw)
        with self.assertRaises(ValueError):A.archive_members(raw+b"x",pin,{})
        case[-1]=dict(case[-1],audit="0"*64)
        with self.assertRaisesRegex(ValueError,"binding differs"):invoke(case)

    def test_interrupted_adapter_preserves_attempt_without_certificate(self):
        case=prepared();worlds,parent,names,members,expected,receipt,sources=case;work={}
        def stop():raise TimeoutError("fixed manufactured bound")
        with self.assertRaises(TimeoutError):
            A.audit_parent(37,parent,worlds,members,names,expected,receipt,sources,METHOD,work,stop)
        self.assertEqual(work,dict(original_parent_adapters_attempted=1))


if __name__=="__main__":
    unittest.main()
