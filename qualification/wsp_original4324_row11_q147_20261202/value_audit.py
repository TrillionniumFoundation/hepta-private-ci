"""Independent exact-rational normalized value audit of complete native bodies."""
from fractions import Fraction as F
from pathlib import Path
import io
import math
import struct
import numpy as np
import inputs as inp
import plan_math as pm


def intersect(a,b):
    result=max(a[0],b[0]),min(a[1],b[1])
    assert result[0]<=result[1],"independent exact interval intersection empty"
    return result


def floats(band):
    return pm.directed(band[0],False),pm.directed(band[1],True)


def encoded(band):
    return [str(x) for x in band]


def statistic():
    return {"words_compared":0,"word_mismatches":0,"numeric_mismatches":0,"signed_zero_mismatches":0,
            "rows_with_mismatch":0,"maximum_absolute_difference":0.0,"maximum_ULP_distance":0,"examples":[]}


def ordered(raw):
    return ((~raw)&((1<<64)-1)) if raw>>63 else (raw^(1<<63))


def compare_words(stat,expected,actual,key):
    expected=np.asarray(expected,dtype="<f8");actual=np.asarray(actual,dtype="<f8")
    assert expected.shape==actual.shape and np.isfinite(expected).all() and np.isfinite(actual).all()
    eb=expected.view("<u8");ab=actual.view("<u8");different=eb!=ab
    stat["words_compared"]+=expected.size
    stat["word_mismatches"]+=int(np.count_nonzero(different))
    stat["numeric_mismatches"]+=int(np.count_nonzero(expected!=actual))
    stat["signed_zero_mismatches"]+=int(np.count_nonzero(different&(expected==0)&(actual==0)))
    stat["rows_with_mismatch"]+=int(np.any(different))
    for i in np.flatnonzero(different):
        stat["maximum_absolute_difference"]=max(stat["maximum_absolute_difference"],abs(float(expected[i])-float(actual[i])))
        stat["maximum_ULP_distance"]=max(stat["maximum_ULP_distance"],abs(ordered(int(eb[i]))-ordered(int(ab[i]))))
        if len(stat["examples"])<8:
            stat["examples"].append({"state":key,"word_index":int(i),"expected":expected[i].tobytes().hex(),"actual":actual[i].tobytes().hex()})


def full_values(rows,posterior,branches,budget):
    n=len(rows);zero=(F(0),F(0))
    old=[zero]*n;new=[zero]*n;delta=[zero]*n
    old_visits=[zero]*n;new_visits=[zero]*n
    old_paths=[(0,0)]*n;new_paths=[(0,0)]*n
    exact_advantage_rows=0
    order=sorted(range(n),key=lambda i:(-rows[i]["state"]["tick"],i))
    for s in order:
        if s%64==0:budget()
        before,after=rows[s]["baseline_action"],rows[s]["candidate_action"]
        old[s]=inp.action_value(before,posterior[s],branches[s],old)
        new[s]=inp.action_value(after,posterior[s],branches[s],new)
        if before==after:
            advantage=zero
        elif before in (0,4,5) and after in (0,4,5):
            # Each reward is coefficient*(2p-1); preserve shared p dependence.
            coefficient={0:0,4:-1,5:1}[after]-{0:0,4:-1,5:1}[before]
            p=posterior[s];reward=(2*p[0]-1,2*p[1]-1)
            advantage=inp.multiply((F(coefficient),F(coefficient)),reward)
        else:
            advantage=inp.sub(inp.action_value(after,posterior[s],branches[s],old),old[s])
            exact_advantage_rows+=1
        coupled=advantage
        if after in (1,2,3):
            for child,probability,_ in branches[s][after-1]:
                coupled=inp.add(coupled,inp.multiply(probability,delta[child]))
        delta[s]=intersect(coupled,inp.sub(new[s],old[s]))
        for action,visits,paths in ((before,old_visits,old_paths),(after,new_visits,new_paths)):
            band=(F(1),F(1));extrema=(1,1)
            if action in (1,2,3):
                edge=branches[s][action-1]
                for child,p,_ in edge:band=inp.add(band,inp.multiply(p,visits[child]))
                extrema=(1+min(paths[c][0] for c,_,_ in edge),1+max(paths[c][1] for c,_,_ in edge))
            assert 1<=extrema[0]<=extrema[1]<=7
            visits[s]=intersect(band,(F(extrema[0]),F(extrema[1])))
            paths[s]=extrema
    return old,new,delta,old_visits,new_visits,{"complete_baseline_value_states":n,
        "complete_candidate_value_states":n,"coupled_delta_states":n,"independent_delta_intersections":n,
        "nonidentity_one_step_advantage_rows":exact_advantage_rows,"two_expected_visit_DP_states":2*n}


def canonical_branches(row,rows):
    answer=[]
    for edge in row["branches"]:
        child=edge["next_native_state_index"]
        assert 0<=child<len(rows)
        answer.append((edge["action"],rows[child]["state_sha256"],
                       edge["normalized_probability_f64_le_hex"],edge["fee_f64_le_hex"]))
    return answer


def audit_world(out,ordinal,result,old_native,world,planned,budget):
    rows=result["rows"];old_rows=old_native["rows"]
    assert len(rows)==len(old_rows)==world["states"]
    assert rows[0]["state_sha256"]==old_rows[0]["state_sha256"],"root identity must be preserved"
    old_by_key={row["state_sha256"]:i for i,row in enumerate(old_rows)}
    assert len(old_by_key)==len(old_rows)
    names=("baseline_hidden49","baseline_head4","baseline_scores6","candidate_hidden49","candidate_B_head1","candidate_B_scores2","candidate_Q_head_score3","candidate_STOP_score1","bank9","posterior_band2")
    stats={name:statistic() for name in names}
    old_action_mismatch=0;candidate_action_mismatch=0;graph_mismatch=0
    physical_examples=[];seen=set();alignments=[]
    baseline_map={"baseline_hidden49":("hidden_f64_le_hex","baseline_hidden_f64_le_hex",49),
                  "baseline_head4":("base_head_f64_le_hex","baseline_head_f64_le_hex",4),
                  "baseline_scores6":("baseline_scores_f64_le_hex","baseline_scores_f64_le_hex",6),
                  "bank9":("bank_f64_le_hex","bank_f64_le_hex",9),
                  "posterior_band2":("verifier_endpoint_f64_le_hex","verifier_endpoint_f64_le_hex",2)}
    for s,row in enumerate(rows):
        if s%64==0:budget()
        assert row["native_state_index"]==s and row["state_sha256"] not in seen
        seen.add(row["state_sha256"])
        assert row["state_sha256"] in old_by_key
        oi=old_by_key[row["state_sha256"]];expected=old_rows[oi];index=world["offset"]+oi
        alignments.append(oi)
        assert inp.state_key(row["state"])==inp.state_key(expected["state"])
        assert row["state_key_hex"]==expected["state_key_hex"]
        assert row["legal"]==expected["legal"]
        assert row["external_hidden_or_scores_accepted"] is False
        assert row["native_baseline_body_calls"]==row["native_candidate_body_calls"]==1
        assert row["native_baseline_head_folds"]==row["native_candidate_head_folds"]==4
        key={"world":ordinal,"state_sha256":row["state_sha256"]}
        for name,(old_field,new_field,count) in baseline_map.items():
            compare_words(stats[name],inp.values(expected[old_field],count),inp.values(row[new_field],count),key)
        expected_hidden=planned["candidate_hidden"][index]
        compare_words(stats["candidate_hidden49"],expected_hidden,inp.values(row["candidate_hidden_f64_le_hex"],49),key)
        candidate_heads=inp.values(row["candidate_head_f64_le_hex"],4)
        candidate_scores=inp.values(row["candidate_scores_f64_le_hex"],6)
        compare_words(stats["candidate_B_head1"],[planned["candidate_belief_head"][index]],candidate_heads[3:],key)
        compare_words(stats["candidate_B_scores2"],planned["candidate_belief_scores"][index],candidate_scores[4:],key)
        compare_words(stats["candidate_Q_head_score3"],candidate_heads[:3],candidate_scores[1:4],key)
        compare_words(stats["candidate_STOP_score1"],[0.0],candidate_scores[:1],key)
        assert row["native_endpoint_f64_le_hex"]==inp.values(row["bank_f64_le_hex"],9)[7].tobytes().hex()
        for json_field,hex_field in (("verifier_endpoint","verifier_endpoint_f64_le_hex"),):
            numeric=row[json_field];assert len(numeric)==2
            assert pm.words(numeric)==row[hex_field]
        for edge in row["branches"]:
            assert len(edge["normalized_probability"])==2
            assert pm.words(edge["normalized_probability"])==edge["normalized_probability_f64_le_hex"]
        old_action_mismatch+=int(row["baseline_action"]!=expected["baseline_action"])
        actual_after=pm.choose(inp.values(row["candidate_scores_f64_le_hex"],6),row["legal"])
        assert actual_after==row["candidate_action"]
        assert planned["state_sha256"][index].decode()==row["state_sha256"]
        assert planned["public_sha256"][index].decode()==world["expected_public_sha256"]
        candidate_action_mismatch+=int(row["candidate_action"]!=int(planned["targets"][index]))
        if canonical_branches(row,rows)!=canonical_branches(expected,old_rows):
            graph_mismatch+=1
            if len(physical_examples)<8:physical_examples.append(key)
    assert len(seen)==len(old_rows)
    terminal_strict = continuation_weak_ties = 0
    for row in rows:
        scores = inp.values(row["candidate_scores_f64_le_hex"],6)
        action = row["candidate_action"]
        if action in (4,5):
            assert all(scores[action] > scores[a] for a in range(action) if row["legal"][a])
            terminal_strict += 1
        elif action in (1,2,3):
            continuation_weak_ties += int(any(scores[action] == scores[a] for a in (4,5)))
    posterior,branches=inp.graph_from_trace(rows)
    old,new,delta,old_visits,new_visits,arithmetic=full_values(rows,posterior,branches,budget)
    fixed_body_B = all(stats[name]["word_mismatches"] == 0 for name in ("candidate_hidden49","candidate_B_head1","candidate_B_scores2"))
    Q_identity = stats["candidate_Q_head_score3"]["word_mismatches"] == 0 and stats["candidate_STOP_score1"]["word_mismatches"] == 0
    negative=[i for i,b in enumerate(delta) if b[1]<0]
    unresolved=[i for i,b in enumerate(delta) if b[0]<0<=b[1]]
    first=[]
    for i in (negative+unresolved)[:8]:
        first.append({"state_sha256":rows[i]["state_sha256"],"baseline_action":rows[i]["baseline_action"],
            "candidate_action":rows[i]["candidate_action"],"delta_exact":encoded(delta[i])})
    path=out/f"world_{ordinal:03}.BOUNDS.private.npz"
    with path.open("xb") as f:
        np.savez_compressed(f,baseline=np.asarray([floats(x) for x in old]),
            candidate=np.asarray([floats(x) for x in new]),delta=np.asarray([floats(x) for x in delta]),
            baseline_visits=np.asarray([floats(x) for x in old_visits]),candidate_visits=np.asarray([floats(x) for x in new_visits]),
            old_indices=np.asarray(alignments,dtype="<i8"))
        f.flush()
        import os
        os.fsync(f.fileno())
    root={"baseline":encoded(old[0]),"candidate":encoded(new[0]),"gross_delta":encoded(delta[0]),
        "baseline_visits":encoded(old_visits[0]),"candidate_visits":encoded(new_visits[0]),
        "candidate_minus_baseline_visit_count":encoded(inp.sub(new_visits[0],old_visits[0]))}
    inp.write_json(out/f"world_{ordinal:03}.ROOT_EXACT.private.json",root)
    report={"world":ordinal,"states":len(rows),"state_coverage_complete":True,
        "word_statistics":stats,"strict_all_word_parity":all(v["word_mismatches"]==0 for v in stats.values()),
        "baseline_action_mismatches":old_action_mismatch,"candidate_action_mismatches":candidate_action_mismatch,
        "terminal_strict_winners":terminal_strict,"continuation_terminal_equal_score_rows":continuation_weak_ties,
        "normalized_physical_graph_word_mismatches":graph_mismatch,"physical_examples":physical_examples,
        "cached_body_and_B_words_match":fixed_body_B,"candidate_Q_head_score_identity":Q_identity,
        "noninferior_states":sum(b[0]>=0 for b in delta),"positive_states":sum(b[0]>0 for b in delta),
        "exact_zero_states":sum(b==(F(0),F(0)) for b in delta),"negative_states":len(negative),
        "unresolved_states":len(unresolved),"all_state_gross_noninferiority":not negative and not unresolved,
        "failure_examples":first,"root_exact":root,"root_outward":{name:list(floats(tuple(F(v) for v in band))) for name,band in root.items()},
        "actual_native_baseline_body_calls":len(rows),"actual_native_candidate_body_calls":len(rows),
        "actual_native_head_folds":8*len(rows),"exact_arithmetic_ledger":arithmetic,
        "new_worlds":0,"inference_prices_calibrated":False}
    inp.write_json(out/f"world_{ordinal:03}.COMPARISON.private.json",report)
    return report
