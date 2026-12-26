"""Actual hard outputs and finite Gaussian-pair algebra; never a fixed-noise hard FD."""
from fractions import Fraction
import math
import numpy as np
import natural400_core as core
import natural400_terminal as terminal
import natural400_objective as objective
from n4_fraction import encode,decode
from nobj_matrix import B_CASES
from nobj_support import words_equal,physical

SIGMAS=(.125,.5,.5,.5)
LAW=(Fraction(1,3),Fraction(2,3))

def targets(packet):
    answer=[]
    for fills in ((65,128,0,128),(90,192,8192,192)):
        row=[]
        for mode,item in enumerate(packet.memories):
            values=list(item.values)
            for index in item.missing:values[index]=fills[mode]
            row.append((True,tuple(values),{"synthetic_decoded_fixture":True,"mode":mode}))
        answer.append(tuple(row))
    return tuple(answer)

def epsilon(packet):
    out=[]
    for mode,item in enumerate(packet.memories):
        if mode==0:
            i=np.arange(len(item.missing),dtype="<f8")[:,None]
            j=np.arange(94,dtype="<f8")[None,:]
            out.append(np.array((j%7-3)/2+(i%3)/16,dtype="<f8"))
        else:
            out.append(np.array(2+np.arange(len(item.missing))%3,dtype="<f8"))
    return tuple(out)

def selected(array,indices,mode):
    return array[indices,33:127] if mode==0 else array[indices]

def pair_check(pair,packet):
    evidence=[];passed=True
    for mode,item in enumerate(packet.memories):
        indices=np.array(item.missing,dtype=np.intp)
        mean=selected(pair["means"][mode],indices,mode)
        e=pair["epsilon"][mode];sigma=float(pair["scales"][mode])
        up=np.array([float(a)+sigma*float(b) for a,b in zip(mean.flat,e.flat)],dtype="<f8").reshape(e.shape)
        down=np.array([float(a)-sigma*float(b) for a,b in zip(mean.flat,e.flat)],dtype="<f8").reshape(e.shape)
        a,b=pair["means"][mode].copy(),pair["means"][mode].copy()
        if mode==0:a[indices,33:127]=up;b[indices,33:127]=down
        else:a[indices]=np.clip(up,-1,1);b[indices]=np.clip(down,-1,1)
        ok=(words_equal(up,pair["preclip_plus"][mode]) and words_equal(down,pair["preclip_minus"][mode])
            and words_equal(a,pair["plus"][mode]) and words_equal(b,pair["minus"][mode]))
        evidence.append({"mode":mode,"independent_preclip_plus":up,"independent_preclip_minus":down,
            "full_expected_plus":a,"full_expected_minus":b,"passed":ok,
            "consumed_coordinate_count":e.size})
        passed=passed and ok
    return evidence,passed

def bar_check(pair,packet,positive,negative,bars):
    plus=bars["plus_conditional"];minus=bars["minus_conditional"]
    Gp=sum((p*s["gross_quality"] for p,s in zip(LAW,positive)),Fraction())
    Gm=sum((p*s["gross_quality"] for p,s in zip(LAW,negative)),Fraction())
    qdelta=float((Gp-Gm)/2)
    md=(plus["external_moment_f64"]-minus["external_moment_f64"])/2
    passed=(Gp==plus["gross_quality_mean_exact"] and Gm==minus["gross_quality_mean_exact"])
    evidence=[]
    for mode,item in enumerate(packet.memories):
        indices=np.array(item.missing,dtype=np.intp);e=pair["epsilon"][mode];sigma=float(pair["scales"][mode])
        score=np.array([float(x)/sigma for x in e.flat],dtype="<f8").reshape(e.shape)
        qb=np.array([qdelta*float(x) for x in score.flat],dtype="<f8").reshape(e.shape)
        mb=np.array([md*float(x) for x in score.flat],dtype="<f8").reshape(e.shape)
        quality=np.zeros_like(pair["means"][mode]);moment=np.zeros_like(quality)
        if mode==0:quality[indices,33:127]=qb;moment[indices,33:127]=mb
        else:quality[indices]=qb;moment[indices]=mb
        ok=words_equal(quality,bars["gross_quality_output_bars"][mode]) and words_equal(moment,bars["external_moment_output_bars"][mode])
        evidence.append({"mode":mode,"expected_quality_bar":quality,"expected_moment_bar":moment,"passed":ok})
        passed=passed and ok
    for row in (plus,minus):
        expected=math.fsum(float(p)*term for p,term in zip(LAW,row["exponential_terms_f64"]))
        passed=passed and expected==row["external_moment_f64"] and row["probabilities_exact"]==LAW
    return {"quality_plus_exact":Gp,"quality_minus_exact":Gm,"modes":evidence,
        "exponential_terms_are_retained_original_F64_not_independent_interval_proof":True},passed
def run(m,shared,adapter):
    m.phase="B";tree=shared["static"];packet=tree.packets[0];ret=m.c0_retainer()
    emitted=core.emit_all(tree);m.keep("synthetic_static_emissions",emitted)
    target_law=m.call("synthetic_target_build",targets,packet)
    scored=terminal.score_tree(tree,emitted,(target_law[0],target_law[0]))
    actual=objective.evaluate_actual(tree,scored,adapter,retain_c0=ret)
    actual_bars={w:objective.cotangents(tree,actual,which=w,retain_c0=ret)
                 for w in ("recursive_ndu","external_ce")}
    m.keep("synthetic_actual_objective",actual)
    same=abs(actual.recursive_ndu-actual.external_ce)<=2e-12
    zero=all(np.all(a==0) for v in actual_bars.values() for a in v["head_bars"][()])
    forced=all(np.all(v["actor_logit_bars"][()]==0) and v["signal_probability_bars"][()]=={} for v in actual_bars.values())
    fees=tuple(row["fees"] for row in scored["exact_hard_scores"][()])
    m.finish_case("B",B_CASES[0],{"actual":actual,"fee_rows":fees,
        "equality_absolute_error":abs(actual.recursive_ndu-actual.external_ce),"tolerance":2e-12,
        "hard_head_bars_zero":zero,"forced_emit_zero":forced},
        same and zero and forced and actual.metrics["base_init_units"]==6
        and all(x["abstract_path_units"]==15 for x in fees))
    noise=m.call("fixed_epsilon_fixture",epsilon,packet);m.keep("fixed_epsilon",noise)
    pairs=[];score_bars=[];score_pairs=[];algebra=[]
    for row in range(2):
        m.case=B_CASES[1+row]
        means=tuple(a[row] for a in tree.nodes[()].head_tape.outputs)
        pair=terminal.make_proposal_pair(packet,means,noise,SIGMAS)
        m.keep("pair_row%d"%row,pair)
        plus=terminal.compose_proposal(packet,pair,1);m.keep("proposal_row%d_plus"%row,plus)
        minus=terminal.compose_proposal(packet,pair,-1);m.keep("proposal_row%d_minus"%row,minus)
        positive=tuple(terminal.score_leaf(packet,plus,t,mode="static") for t in target_law)
        negative=tuple(terminal.score_leaf(packet,minus,t,mode="static") for t in target_law)
        bar=terminal.proposal_output_bars(packet,pair,positive,negative,LAW)
        m.keep("score_bars_row%d"%row,bar)
        evidence,ok=pair_check(pair,packet)
        m.finish_case("B",B_CASES[1+row],{"mode_reference_returns":evidence},ok)
        report,ok=bar_check(pair,packet,positive,negative,bar)
        algebra.append((report,ok))
        pairs.append(pair);score_bars.append(bar);score_pairs.append((positive,negative))
    m.finish_case("B",B_CASES[3],{"rows":[r for r,_ in algebra],
        "fixed_noise_algebra_only":True,"Gaussian_rng_calls":0},
        all(ok for _,ok in algebra))
    samples={():tuple(({"pair":p,"bars":b},) for p,b in zip(pairs,score_bars))}
    proposal=objective.evaluate_proposal(tree,samples,adapter,retain_c0=ret)
    proposal_bars={w:objective.cotangents(tree,proposal,which=w,retain_c0=ret)
                   for w in ("recursive_ndu","external_ce")}
    checks=[]
    for which in ("recursive_ndu","external_ce"):
        for mode in range(4):
            expected=[]
            for row,bar in enumerate(score_bars):
                qb=bar["gross_quality_output_bars"][mode]
                mb=bar["external_moment_output_bars"][mode]
                expected.append(proposal_bars[which]["terminal_quality_bars"][()][row]*qb+
                    proposal_bars[which]["terminal_external_moment_bars"][()][row]*mb)
            value=np.stack(expected)
            checks.append(words_equal(value,proposal_bars[which]["head_bars"][()][mode]))
    m.keep("synthetic_proposal_objective",proposal)
    m.finish_case("B",B_CASES[4],{"head_block_identity_checks":checks,"proposal":proposal,
        "not_the_actual_hard_objective":True},all(checks))
    gradient=physical(tree,proposal_bars["external_ce"])
    m.keep("static_proposal_vjp",gradient)
    m.finish_case("B",B_CASES[5],{"reverse_ledger":gradient[2],
        "head_bar_norms":tuple(float(np.linalg.norm(a)) for a in proposal_bars["external_ce"]["head_bars"][()]),
        "fixed_noise_hard_FD_performed":False},
        gradient[2]["complete_edge_reverse_sweeps"]==0 and gradient[2]["initial_reverse_sweeps"]==1)
    exact=(fees[0]["external_total_fee"],scored["exact_hard_scores"][()][0]["gross_quality"],
        *LAW,score_bars[0]["pair_gross_quality_mean_exact"])
    words=tuple(encode(x) for x in exact);m.keep("exact_terminal_rationals",exact)
    m.finish_case("B",B_CASES[6],{"exact_words":words},
        all(decode(x)==y for x,y in zip(words,exact)))
    means=tuple(a[0] for a in tree.nodes[()].head_tape.outputs)
    bad_noise=list(noise);bad_noise[1]=noise[1][:-1].copy()
    m.refuse("B",B_CASES[7],lambda:terminal.make_proposal_pair(packet,means,tuple(bad_noise),SIGMAS),
        phrase="explicit missing-coordinate noise")
    m.refuse("B",B_CASES[8],lambda:terminal.make_proposal_pair(packet,means,noise,(0.,.5,.5,.5)),
        phrase="strictly positive")
    altered=dict(pairs[0]);arr=list(altered["epsilon"]);arr[1]=arr[1].copy();arr[1][0]+=.125
    altered["epsilon"]=tuple(arr)
    m.refuse("B",B_CASES[9],lambda:terminal.compose_proposal(packet,altered,1),phrase="Proposal words changed")
    m.refuse("B",B_CASES[10],lambda:terminal.compose_proposal(packet,pairs[0],0),phrase="antithetic sign")
    positive,negative=score_pairs[0]
    m.refuse("B",B_CASES[11],lambda:terminal.proposal_output_bars(packet,pairs[0],positive,negative,
        (Fraction(1,3),Fraction(1,3))),phrase="sum to one exactly")
    m.refuse("B",B_CASES[12],lambda:terminal.proposal_output_bars(packet,pairs[0],positive,
        tuple(reversed(negative)),LAW),phrase="target order or fees")
    changed=dict(positive[0]);changed["fees"]=dict(changed["fees"])
    changed["fees"]["setup_fee"]+=Fraction(1,1024)
    m.refuse("B",B_CASES[13],lambda:terminal.proposal_output_bars(packet,pairs[0],
        (changed,positive[1]),negative,LAW),phrase="target order or fees")
    wrong_means=list(means);wrong_means[0]=wrong_means[0].copy();wrong_means[0][0,0]+=.0625
    other_mean=terminal.make_proposal_pair(packet,tuple(wrong_means),noise,SIGMAS)
    bad={():(({"pair":other_mean,"bars":score_bars[0]},),samples[()][1])}
    m.refuse("B",B_CASES[14],lambda:objective.evaluate_proposal(tree,bad,adapter,retain_c0=ret),
        phrase="Proposal mean")
    duplicate={(): (samples[()][0],samples[()][1]+samples[()][1])}
    m.refuse("B",B_CASES[15],lambda:objective.evaluate_proposal(tree,duplicate,adapter,retain_c0=ret),
        phrase="predeclared sample count")
    mean1=tuple(a[1] for a in tree.nodes[()].head_tape.outputs)
    other_scale=terminal.make_proposal_pair(packet,mean1,noise,(.25,.5,.5,.5))
    different={(): (samples[()][0],({"pair":other_scale,"bars":score_bars[1]},))}
    m.refuse("B",B_CASES[16],lambda:objective.evaluate_proposal(tree,different,adapter,retain_c0=ret),
        phrase="fixed Gaussian scale")
    def change_score(row):
        value=dict(scored);scores=dict(scored["exact_hard_scores"])
        scores[()]=(row,scored["exact_hard_scores"][()][1]);value["exact_hard_scores"]=scores
        return value
    prop=dict(scored["exact_hard_scores"][()][0]);prop.update(proposal_identity=pairs[0]["identity"],proposal_sign=1)
    m.refuse("B",B_CASES[17],lambda:objective.evaluate_actual(tree,change_score(prop),adapter,retain_c0=ret),
        phrase="unperturbed actual hard scores")
    bad_binding=dict(scored);bad_binding["tree_binding"]=dict(scored["tree_binding"])
    bad_binding["tree_binding"]["core_tree_identity"]="0"*64
    m.refuse("B",B_CASES[18],lambda:objective.evaluate_actual(tree,bad_binding,adapter,retain_c0=ret),
        phrase="Hard terminal scores belong")
    bad_fee=dict(scored["exact_hard_scores"][()][0]);bad_fee["fees"]=dict(bad_fee["fees"])
    bad_fee["fees"]["external_total_fee"]+=Fraction(1,2000)
    m.refuse("B",B_CASES[19],lambda:objective.evaluate_actual(tree,change_score(bad_fee),adapter,retain_c0=ret),
        phrase="Actual exact quality/fee")
    return {"actual":actual,"proposal":proposal,"proposal_bars":proposal_bars,
        "static_proposal_vjp":gradient,"actual_scores":scored,
        "pair_algebra_active_coordinates_per_pair":15288,"normal_pairs":2,
        "additional_negative_pair_constructions":2,
        "fixed_noise_hard_FD_performed":False,"Gaussian_random_draws":0}
