"""Four small independent checks; only run in the separately authorized job."""
from fractions import Fraction as F
from missing_text_proposal import aligned_text_proposal, exact_separator_certificate, text_head_patch

def _lev(a,b):
    # Independent full grid reference, not the variable-alphabet DP.
    d = [[0]*(len(b)+1) for _ in range(len(a)+1)]
    for i in range(len(a)+1): d[i][0] = i
    for j in range(len(b)+1): d[0][j] = j
    for i in range(1,len(a)+1):
        for j in range(1,len(b)+1):
            d[i][j] = min(d[i-1][j]+1,d[i][j-1]+1,d[i-1][j-1]+(a[i-1]!=b[j-1]))
    return d[-1][-1]

def _alignment_case(meter,target,expected_distance):
    returned = meter.call("pure_alignment",lambda a,b,c,d:
        aligned_text_proposal(a,b,c,d,retain=meter.callback("pure_DP_stage")),
        b"A_",(1,),b"AZ",target)
    table = tuple((c,_lev(bytes((65,c)),target)) for c in range(33,127))
    reference = {"enumerated94":table,"exact_min":min(d for _,d in table),
        "actual_proposed_distance":_lev(returned["proposed_text_bytes"],target),
        "returned":returned,"expected_distance":expected_distance}
    meter.keep("pure_independent_alignment_reference",reference)
    if not (reference["exact_min"]==expected_distance==reference["actual_proposed_distance"]
            ==returned["minimum_byte_edit_distance"]):
        raise AssertionError("94 independent fixed-output Levenshtein oracle")
    return reference

def _separator_case(meter,identical):
    features = ((.5,)+(0.,)*15,(-.5,)+(0.,)*15) if not identical else ((0.,)*16,)*2
    v = (1.,)+(0.,)*16
    cert = exact_separator_certificate(features,(0,1),v)
    patch = text_head_patch(((1,),(1,)),(b"AA",b"AB"),v)
    predictions,margins,all_logits = [],[],[]
    for i,x in enumerate(features):
        logits = tuple((row["flat_text_output_index"]%257,
            sum((F.from_float(a)*F.from_float(b) for a,b in zip(x,row["weights"])),F())
            +F.from_float(row["bias"])) for row in patch["rows"])
        winner = max(logits,key=lambda cd:(cd[1],-cd[0]))[0]
        target = (65,66)[i]
        gap = dict(logits)[target]-max(v0 for c,v0 in logits if c!=target)
        predictions.append(winner); margins.append(gap); all_logits.append(logits)
    r = {"identical_features":identical,"certificate":cert,"predictions":tuple(predictions),
         "independent94class_margins":tuple(margins),"all_logits":tuple(all_logits),"patch":patch}
    meter.keep("pure_independent_separator_reference",r)
    if identical:
        if cert["strictly_separates_stored_features"] or min(margins)>0:
            raise AssertionError("Identical features cannot support conflicting strict labels")
    elif tuple(predictions)!=(65,66) or min(margins)!=F(1,2) or cert["minimum_margin"]!=F(1,2):
        raise AssertionError("Known complete94-class shared margin")
    return r

def qualify(meter):
    cases=("P01_ASCII94","P02_UTF8_target_length","P03_shared94","P04_identical_refusal")
    results=[]
    for label in cases:
        def case(name):
            if name==cases[0]: return _alignment_case(meter,b"AB",0)
            if name==cases[1]: return _alignment_case(meter,"Aé".encode("utf-8"),2)
            return _separator_case(meter,name==cases[3])
        results.append(meter.call("pure_case",case,label))
    return {"cases":cases,"all_passed":True,"results":tuple(results),
            "new_LP_or_model_or_codec_calls":0,"not_a_full_space_proof":True}
