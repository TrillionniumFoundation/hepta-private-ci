"""Offline selected-coordinate edits; canonical QPs are rebuilt from the owner.

The first qualification uses declared synthetic fixed feature words. This
module does not authenticate a full400 feature provenance merely from a string.
Real-data admission and complete CE/C0 deployment acceptance remain separate.
"""
from fractions import Fraction as Q
import math
import struct
import numpy as np
import natural400_heads as heads
import natural400_media as media
from head_edit_contracts import FeatureRow, AUGMENTED
from head_constraint_builder import numeric_qp, text_qp
from head_edit_certificates import Budget, verify_solution


def row_words(owner, mode, offset):
    return (owner.weights[mode][offset].tobytes(order="C")
            + owner.biases[mode][offset:offset+1].tobytes(order="C"))


def active_text_words(owner, position):
    return b"".join(row_words(owner, 0, position*257+c) for c in range(33,127))


def _convert(qp, solution, original):
    chunks, deltas, preserved = [], [], 0
    for j,(old,value) in enumerate(zip(qp.anchor,solution.words)):
        word = original[8*j:8*j+8] if value==old else struct.pack("<d",float(value))
        actual = struct.unpack("<d",word)[0]
        if not math.isfinite(actual) or abs(actual)>4:
            raise ValueError("Materialized F64 word leaves the original head box")
        chunks.append(word)
        deltas.append(Q.from_float(actual)-value)
        preserved += int(value==old)
    rounded=tuple(Q.from_float(struct.unpack("<d",x)[0]) for x in chunks)
    slacks=tuple(r.rhs-sum((c*rounded[j] for j,c in r.terms),Q(0))
                 for r in qp.constraints)
    return b"".join(chunks),{"rounding_errors":tuple(deltas),
        "rounded_real_inner_feasible":all(v>=0 for v in slacks),
        "rounded_constraint_slacks":slacks,"unchanged_words_preserved_exactly":preserved}


def apply_single_feature_edits(owner,row,packet,numeric,text,budget):
    heads.validate_owner(owner)
    media.validate_packet(packet)
    if type(row) is not FeatureRow or type(budget) is not Budget:
        raise TypeError("Explicit fixed feature row and verification budget required")
    row.exact()
    if type(numeric) is not tuple or type(text) is not tuple or len(numeric)+len(text)>8:
        raise ValueError("At most eight explicitly selected edit blocks")
    w=[np.array(x,copy=True) for x in owner.weights]
    b=[np.array(x,copy=True) for x in owner.biases]
    touched,records,checks=set(),[],[]
    for spec in numeric:
        if type(spec) is not dict or set(spec)!={"mode","offset","target","guard","diagonal","solution"}:
            raise ValueError("Complete numeric edit request required")
        m,offset=spec["mode"],spec["offset"]
        if type(m) is not int or m not in (1,2,3) or type(offset) is not int:
            raise ValueError("Numeric edit mode/offset")
        if offset not in packet.memories[m].missing or (m,offset) in touched:
            raise ValueError("Unique observation-admitted missing coordinate required")
        old=row_words(owner,m,offset)
        qp=numeric_qp(m,offset,(row,),(spec["target"],),old,spec["diagonal"],
                      kind="inner",guard=spec["guard"])
        check=verify_solution(qp,spec["solution"],budget)
        raw,record=_convert(qp,spec["solution"],old)
        values=np.frombuffer(raw,dtype="<f8")
        w[m][offset],b[m][offset]=values[:16],values[16]
        touched.add((m,offset))
        records.append({"mode":m,"offset":offset,"original_words":old,"new_words":raw,
                        "canonical_problem":qp,"conversion":record})
        checks.append(check)
    for spec in text:
        if type(spec) is not dict or set(spec)!={"position","target","margin","diagonal","solution"}:
            raise ValueError("Complete text edit request required")
        position=spec["position"]
        if type(position) is not int or position not in packet.memories[0].missing:
            raise ValueError("Text position must come from the observed missing mask")
        if any((0,position*257+c) in touched for c in range(33,127)):
            raise ValueError("Duplicate selected text position")
        old=active_text_words(owner,position)
        qp=text_qp(position,(row,),(spec["target"],),old,spec["diagonal"],
                   kind="inner",margin=spec["margin"])
        check=verify_solution(qp,spec["solution"],budget)
        raw,record=_convert(qp,spec["solution"],old)
        values=np.frombuffer(raw,dtype="<f8").reshape(94,17)
        for k,c in enumerate(range(33,127)):
            offset=position*257+c
            w[0][offset],b[0][offset]=values[k,:16],values[k,16]
            touched.add((0,offset))
        records.append({"mode":0,"position":position,"original_words":old,"new_words":raw,
                        "canonical_problem":qp,"conversion":record})
        checks.append(check)
    new=heads.make_owner(tuple(w),tuple(b))
    unchanged=changed=0
    for m,d in enumerate(heads.DIMENSIONS):
        for offset in range(d):
            old=row_words(owner,m,offset);now=row_words(new,m,offset)
            if (m,offset) not in touched and old!=now:
                raise AssertionError("Unselected head word changed")
            for j in range(AUGMENTED):
                changed+=int(old[j*8:j*8+8]!=now[j*8:j*8+8])
                unchanged+=int(old[j*8:j*8+8]==now[j*8:j*8+8])
    return {"owner":new,"previous_owner_identity":owner.identity,"feature":row.binding(),
            "observation_identity":packet.identity,"edits":tuple(records),
            "certificate_checks":tuple(checks),"changed_words":changed,
            "unchanged_words":unchanged,"total_words":heads.HEAD_PARAMETERS,
            "numeric_qp_reconstructions":len(numeric),"text_qp_reconstructions":len(text),
            "budget":budget.record(),"real_feature_provenance_certified":False}
