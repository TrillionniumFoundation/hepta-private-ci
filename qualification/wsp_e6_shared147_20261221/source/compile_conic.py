"""Build one fixed conservative QP/SOC; never call a solver or evaluate a head."""
import hashlib
import json
import struct
from fractions import Fraction as F
import numpy as np
import scipy.sparse as sp
import exact_domain
import target_rows


def row_vector(h, target, competitor):
    a = np.zeros(147, dtype="<f8")
    for action, sign in ((target,1),(competitor,-1)):
        if action in (1,2,3):
            a[49*(action-1):49*action] = sign*np.asarray([float(x) for x in h], dtype="<f8")
    return a


def guard(h, rho, action):
    return target_rows.dyadic_dot([abs(x) for x in h], rho[49*(action-1):49*action]) if action in (1,2,3) else F(0)


def compile_problem(compiled, records, domain, tau, save, write, budget):
    assert tau == F(1, 1 << 36)
    rho = domain["rho"]
    cache = {}
    def old_guard(origin, gid, action):
        if action not in (1,2,3): return F(0)
        key = (origin,gid)
        if key not in cache:
            raw = compiled["old_H_words"] if origin == 0 else compiled["new_H_words"]
            offset = 392*gid if origin == 0 else compiled["new_gid_offsets"][gid]
            h = [F.from_float(x) for x in struct.unpack_from("<49d",raw,offset)]
            cache[key] = {a:guard(h,rho,a) for a in (1,2,3)}
        return cache[key][action]
    old_rhs = []
    original_guard_hash = hashlib.sha256()
    for i, ((origin,row,gid,w,u),rhs) in enumerate(zip(compiled["identities"], compiled["original_active_rhs"])):
        if i % 256 == 0: budget("original_protected_rounding_safe_rows",i)
        reserve = old_guard(origin,gid,w)+old_guard(origin,gid,u)
        exact = rhs+reserve
        old_rhs.append(exact_domain.up64(exact))
        original_guard_hash.update((str(exact)+"\n").encode())
    assert len(old_rhs) == 13165
    new_a, new_rhs, mapping, constants = [], [], [], []
    raw_covered = raw_strict = unique_strict = 0
    new_guard_hash = hashlib.sha256()
    for gid, group in enumerate(records["groups"]):
        if gid % 256 == 0: budget("all_saved_target_comparison_rows",gid)
        key, target = group["key"], group["target"]
        h = target_rows.hidden_fractions(key)
        constant = target_rows.fixed_scores(key)
        reserves = {a:guard(h,rho,a) for a in (1,2,3)}
        for competitor, legal in enumerate(key[384:390]):
            if not legal or competitor == target: continue
            is_strict = competitor < target
            raw_covered += len(group["rows"])
            raw_strict += len(group["rows"])*is_strict
            unique_strict += is_strict
            if target in constant and competitor in constant:
                margin = constant[target]-constant[competitor]
                assert margin > 0 if is_strict else margin >= 0
                constants.append(dict(group=gid, target=target, competitor=competitor,
                                      strict=is_strict, margin_exact=str(margin)))
                continue
            a = row_vector(h,target,competitor)
            reserve = reserves.get(target,F(0))+reserves.get(competitor,F(0))
            rhs = constant.get(competitor,F(0))-constant.get(target,F(0))
            exact = rhs+reserve+tau
            new_a.append(a); new_rhs.append(exact_domain.up64(exact))
            mapping.append((gid,target,competitor,int(is_strict)))
            new_guard_hash.update((str(exact)+"\n").encode())
    assert (raw_covered,raw_strict) == (212182,139227)
    assert len(new_a)+len(constants) <= raw_covered
    new_dense = np.asarray(new_a,dtype="<f8").reshape(-1,147)
    new_rhs_array = np.asarray(new_rhs,dtype="<f8")
    lower = np.asarray([float(F(x["inner_lower"])) for x in domain["bounds"]],dtype="<f8")
    upper = np.asarray([float(F(x["inner_upper"])) for x in domain["bounds"]],dtype="<f8")
    linear_a = sp.vstack([-sp.csc_matrix(compiled["A"]), -sp.csc_matrix(new_dense),
                          -sp.eye(147,format="csc"), sp.eye(147,format="csc")],format="csc")
    linear_b = np.concatenate([-np.asarray(old_rhs,dtype="<f8"),-new_rhs_array,-lower,upper])
    soc_a = sp.vstack([sp.csc_matrix((1,147)),-sp.eye(147,format="csc")],format="csc")
    soc_b = np.concatenate([[domain["inner_Q_radius"]],-compiled["parent_words"][:147]])
    a = sp.vstack([linear_a,soc_a],format="csc"); a.sort_indices()
    b = np.concatenate([linear_b,soc_b]).astype("<f8")
    assert np.isfinite(a.data).all() and np.isfinite(b).all()
    write("TARGET_ACTIVE_IDENTITY.u32le",np.asarray(mapping,dtype="<u4").reshape(-1,4).tobytes())
    save("TARGET_CONSTANT_COMPARISONS.private.json.gz",constants)
    matrix_pins = {}
    for name,raw in (("A.data.f64le",a.data.astype("<f8").tobytes()),
                     ("A.indices.i32le",a.indices.astype("<i4").tobytes()),
                     ("A.indptr.i32le",a.indptr.astype("<i4").tobytes()),
                     ("b.f64le",b.tobytes())):
        matrix_pins[name] = dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    report = dict(full_raw_target_comparisons=raw_covered, full_raw_strict=raw_strict,
                  unique_active_target_rows=len(mapping), unique_constant_target_rows=len(constants),
                  unique_strict_target_rows=unique_strict, original_active_rows=13165,
                  original_rounding_guard_forms=3*len(cache), new_rounding_guard_forms=3*len(records["groups"]),
                  rounding_guard_exact_product_terms=49*3*(len(cache)+len(records["groups"])),
                  original_total_predicates_preserved=46686, outer_box_coordinates=147,
                  exact_original_RHS_plus_guard_stream_sha256=original_guard_hash.hexdigest(),
                  exact_target_RHS_plus_guard_stream_sha256=new_guard_hash.hexdigest(),
                  directed_rhs="ceil_F64_of_exact_original_rhs_plus_predeclared_reserves",
                  solver_A_shape=list(a.shape), solver_A_nnz=int(a.nnz), solver_b_size=len(b),
                  linear_cone_dimension=len(linear_b), second_order_cone_dimension=148,
                  matrix_pins=matrix_pins, all_target_and_original_semantics_kept_separate=True,
                  original_domain_infeasibility_proved=False)
    save("CONSTRAINT_COMPILE_RESULT.json",report)
    return a,b,len(linear_b),report
