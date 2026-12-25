"""Finite mathematical fixtures: explicit supplied bases; no rank search, LP or model."""
from fractions import Fraction as F
import hashlib
import json
import struct
import time
from e96_sparse_budget import Book
from check_saved import check
from margin_certificate import ProofArithmetic,certificate,verify_saved
from strict_slots import form as old_form,verify as old_verify


def encode(value):
    return [value.numerator,value.denominator]


def fixed_sparse(kind,observation):
    work=Book("fixed_basis_fixture_"+kind)
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    observation.update(complete=False,checker=None,checker_started=False,checker_returned=False)
    try:
        zero,one=work.read([0,1]),work.read([1,1])
        B=[[zero]*32 for _ in range(3)];b=[zero]*32
        if kind=="zero":
            I,J=[],[];b[0]=one
        elif kind=="quality_cancellation":
            I,J=[0],[0];B[0][0]=work.read([2,1]);B[0][1]=work.read([-2,1]);b[1]=one
        elif kind=="underflow":
            I,J=[0],[2];B[2][0]=one;B[2][1]=work.read([1,1<<1074]);b[1]=one
        else:raise ValueError("finite_fixed_basis_kind")
        r=len(I)
        inv=[] if not r else [[work.div(one,B[J[0]][0])]]
        rc=[[] for _ in range(3)] if not r else [[work.div(row[0],B[J[0]][0])] for row in B]
        lam=[zero]*3
        if r:lam[J[0]]=work.mul(b[0],inv[0][0])
        columns=[];selected=None;best=zero
        for j in range(32):
            c=[] if not r else [work.mul(inv[0][0],B[J[0]][j])]
            tau=work.sub(b[j],work.dot([b[k] for k in I],c,zero))
            M=one
            for value in c:
                absolute=work.absolute(value)
                if work.greater(absolute,M):M=absolute
            gamma=work.div(work.absolute(tau),M)
            columns.append(dict(j=j,c=c,tau=tau,M=M,gamma=gamma))
            if work.greater(gamma,best):selected,best=j,gamma
        chosen=columns[selected]
        scale=work.div(one if chosen["tau"]>0 else work.neg(one),chosen["M"])
        z=[zero]*32;z[selected]=scale
        for i,c in zip(I,chosen["c"]):z[i]=work.neg(work.mul(scale,c))
        Bz=[work.dot(row,z,zero) for row in B];root=work.dot(b,z,zero)
        support=[j for j,v in enumerate(z) if v];norm=max(abs(v) for v in z)
        cert=dict(rank=r,I=I,J=J,basis_rule="ascending_independent_columns_then_ascending_independent_rows",
            inverse=[[encode(v) for v in row] for row in inv],
            row_coordinates=[[encode(v) for v in row] for row in rc],row_span_lambda=list(map(encode,lam)),
            columns=[dict(j=v["j"],c=list(map(encode,v["c"])),tau=encode(v["tau"]),M=encode(v["M"]),
                          gamma=encode(v["gamma"])) for v in columns],
            selection_rule="largest_gamma_then_smallest_j",selected_j=selected,z=list(map(encode,z)),
            verification=dict(Bz=list(map(encode,Bz)),root=encode(root),norm_inf=encode(norm),
                              support=support,gamma=encode(best)),Gamma_determined=False,
            real_model_or_endpoint_evaluated=False)
        document=dict(schema="hepta.sparse-nullspace.input.v1",B=[list(map(encode,row)) for row in B],
                      b0=list(map(encode,b)))
        work.time_check()
        saved=dict(schema="hepta.sparse-nullspace.result.v1",complete=True,status="positive",
                   certificate=cert,failure=None,cost=work.report(),
                   fixture_scope="explicit supplied rank-zero/rank-one basis; no solver or rank search")
        observation["checker_started"]=True
        checked=check(document,saved)
        observation["checker_returned"]=True
        observation["checker"]=checked
        if checked["complete"] is not True or checked["passed"] is not True:
            raise ValueError("fixed_basis_fixture_independent_checker")
        observation["complete"]=True
        return dict(document=document,saved=saved,checked=checked)

    except BaseException as error:
        observation["failure"]=dict(type=type(error).__name__,message=str(error))
        raise
    finally:
        observation.update(cost=work.report(),wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)

def old_slot(k,observation):
    unit=(F(1),)+(F(0),)*63;negative=tuple(-v for v in unit)
    work=ProofArithmetic()
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    observation.update(complete=False,proof_construction_started=False,proof_construction_returned=False)
    try:
        observation["proof_construction_started"]=True
        proof=certificate((unit,)*4,unit,F(1),(F(1),F(0),F(0),F(0)),work)
        observation["proof_construction_returned"]=True
        proof_check={};observation["proof_check"]=proof_check
        if verify_saved(unit,unit,unit,negative,proof,proof_check)!="positive_reference_margin":
            raise ValueError("fixture_strict_proof")
        formed={};observation["old_form"]=formed
        old=old_form(["0x0.0p+0"]*64,proof,(unit,unit,unit,negative),k,formed)
        verified={};observation["old_verify"]=verified
        if old_verify(["0x0.0p+0"]*64,proof,(unit,unit,unit,negative),k,old,verified) is not True:
            raise ValueError("fixture_old_word_verifier")
        raw=json.dumps(proof,sort_keys=True,separators=(",",":")).encode()
        wrapper=dict(schema="hepta.strict-margin.stored-slot.v1",seed=7103,k=k,status="formed",
            qualified=True,endpoint_evaluated=False,new_gradient_calls=0,slot=old,
            proof_file=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),
            reference_input=dict(scope="synthetic four equal positive rows; no external provenance claim"))
        observation["complete"]=True
        return dict(wrapper=wrapper,proof=proof,proof_construction_cost=work.report(),
                    proof_check=proof_check,old_form=formed,old_verify=verified)

    except BaseException as error:
        observation["failure"]=dict(type=type(error).__name__,message=str(error))
        raise
    finally:
        observation.update(proof_construction_cost=work.report(),wall_ns=time.perf_counter_ns()-wall,
                           cpu_ns=time.process_time_ns()-cpu)

def new_role(words):
    return dict(shape=[32],dtype="torch.float64",
                sha256=hashlib.sha256(struct.pack("<32d",*[float.fromhex(v) for v in words])).hexdigest())
