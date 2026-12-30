"""Twenty predeclared pure-rational cases. SOURCE_ONLY until a separate approval."""
from dataclasses import replace
from fractions import Fraction
import json
from shared_capture_conditional_selector_v1.conditional_law import CellLaw
from shared_capture_three_setup_compute_v1.three_contract import all_plans
from shared_capture_copy_catalog_v1.copy_graph import terminal_ticks
from shared_capture_three_setup_compute_v1.prefix_bounds import prefix_bounds,copy_replacements
from shared_capture_three_setup_compute_v1.three_contract import Unsupported,SCALE

def fixture(videos, image=Fraction(1,3)):
    videos = tuple(tuple(row) for row in videos)
    names = tuple("fixture-"+str(i) for i in range(len(videos)))
    return CellLaw("a"*64,"excluded-query",0,names,image,videos,(image,)*len(videos))

def f(record):
    return Fraction(int(record["numerator"]),int(record["denominator"]))

def run(evidence):
    plans = all_plans()
    z,o,h = Fraction(0),Fraction(1),Fraction(1,2)
    def check(name,passed,details):
        evidence.check("pure:"+name,passed,details)
        if not passed: raise AssertionError(name)
    def positive(name,law,keys):
        value = prefix_bounds(law,plans)
        check(name,value["retained_keys"]==keys and len(value["coverage"])==15,value)
        return value
    positive("all-loss-one-no-gain",fixture([(o,o,o,o)]),["copy_video0"])
    positive("all-loss-zero-benefit",fixture([(z,z,z,z)]),["copy_video4"])
    mixed = positive("paired-contrasts-keep-all",fixture([(z,z,z,z),(o,o,o,o)]),
                     ["copy_video"+str(k) for k in range(5)])
    positive("good-first-two-only",fixture([(z,z,o,o)]),["copy_video2"])
    positive("maximum-twenty-one-support",fixture([(h,h,h,h)]*21),["copy_video4"])
    permuted = prefix_bounds(fixture([(o,o,o,o),(z,z,z,z)]),plans)
    check("uniform-atom-permutation",permuted["pairwise_bounds"]==mixed["pairwise_bounds"]
          and permuted["retained_keys"]==mixed["retained_keys"],
          {"left":mixed["paired_terminal_ticks_sha256"],"right":permuted["paired_terminal_ticks_sha256"]})
    thirds = fixture([(Fraction(1,3),Fraction(2,3),Fraction(1,7),Fraction(6,7))])
    differences = []
    for k in range(5):
        a,l,c = (terminal_ticks(thirds,mode,k)[0] for mode in ("absent","learned","copy"))
        differences.append({"k":k,"copy_minus_absent":c-a,"copy_minus_learned":c-l})
    check("floor-exact-half-and-monotone",all(x["copy_minus_absent"]==SCALE//2
          and x["copy_minus_learned"]>=0 for x in differences),differences)
    replacements = copy_replacements(plans)
    check("all-ten-same-slot-copy-replacements",len(replacements)==10 and all(
        f(x["generation_advantage_lower"])>0 for x in replacements),replacements)
    good = fixture([(h,h,h,h)])
    wrong_fee = json.loads(json.dumps(plans))
    wrong_fee[0]["steps"][0]["fee_rate_ticks"] += 1
    cases = (
        ("wrong-law-type",{},plans),
        ("duplicate-capture",replace(fixture([(h,h,h,h)]*2),capture_ids=("same","same")),plans),
        ("query-in-support",replace(good,capture_ids=("excluded-query",)),plans),
        ("empty-support",fixture([]),plans),
        ("too-many-support",fixture([(h,h,h,h)]*22),plans),
        ("wrong-vector-shape",replace(good,video_losses=((h,h,h),)),plans),
        ("negative-loss",replace(good,video_losses=((Fraction(-1),h,h,h),)),plans),
        ("loss-above-one",replace(good,video_losses=((Fraction(2),h,h,h),)),plans),
        ("float-not-exact-fraction",replace(good,video_losses=((0.5,h,h,h),)),plans),
        ("image-mean-changed",replace(good,image_point=Fraction(3,4)),plans),
        ("slot-fee-changed",good,wrong_fee),
        ("incomplete-catalog",good,plans[10:]),
    )
    if len(cases)!=12: raise AssertionError("fixed twelve rejection cases")
    for name,law,catalog in cases:
        evidence.reject("pure-rejection:"+name,
            lambda law=law,catalog=catalog:prefix_bounds(law,catalog),(Unsupported,))
