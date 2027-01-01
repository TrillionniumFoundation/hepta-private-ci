"""One absolute RN-even serialization, with exact adjacent-word checks."""
from fractions import Fraction as F
import math
import struct
from body_geometry import serialize, exact_beta, check, MUTABLE
from exact_active_repair import check_all, need


def serialize_once(parent, repair, system, work, budget, ledger=None):
    need(repair['one_serialization_eligible'] is True, 'exact guarded point and original sphere before RN')
    point=repair['exact_point'];rounding=repair['rounding']
    need(len(point)==len(rounding['coordinate_error_bounds'])==49, 'whole one-candidate49 axis')
    if ledger is None:ledger={}
    need(type(ledger) is dict,'shared explicit serialization progress ledger')
    ledger.update(RN_coordinates_intended=0,RN_coordinates_returned=0,RN_word_checks_completed=0)
    words=[];checks=[]
    for j,value in enumerate(point):
        budget();work.value(value)
        ledger['RN_coordinates_intended']+=1
        rounded=float(value)
        ledger['RN_coordinates_returned']+=1
        need(math.isfinite(rounded), 'one finite correctly rounded absolute parameter')
        below=math.nextafter(rounded,-math.inf);above=math.nextafter(rounded,math.inf)
        need(math.isfinite(below) and math.isfinite(above), 'finite adjacent-word proof domain')
        exact=work.value(F.from_float(rounded))
        lower=work.div(work.add(work.value(F.from_float(below)),exact),F(2))
        upper=work.div(work.add(exact,work.value(F.from_float(above))),F(2))
        even=(struct.unpack('<Q',struct.pack('<d',rounded))[0]&1)==0
        need((lower<=value<=upper) if even else (lower<value<upper), 'independent exact RN-even midpoint interval')
        if rounded==0:
            negative=bool(struct.unpack('<Q',struct.pack('<d',rounded))[0]>>63)
            need(negative==(value<0), 'RN zero sign follows exact sign; exact zero is positive')
        error=abs(work.sub(exact,value))
        need(error<=rounding['coordinate_error_bounds'][j], 'derived coordinate storage error bound')
        word=rounded.hex();words.append(word)
        ledger['RN_word_checks_completed']+=1
        checks.append(dict(coordinate=j,serialized=word,error=str(error),
                           bound=str(rounding['coordinate_error_bounds'][j]),even_significand=even))
    candidate=serialize(parent,words)
    need(all(candidate[8*j:8*j+8]==struct.pack('<d',float.fromhex(word)) for j,word in zip(MUTABLE,words)),
         'complete actual stored words including signed zero')
    beta=exact_beta(candidate,work)
    need(all(value==work.value(F.from_float(float.fromhex(word))) for value,word in zip(beta,words)),
         'actual serialized bytes equal the unique RN proposal')
    geometry=check(parent,candidate,work)
    rows=check_all(system['inequalities'],system['features'],beta,F(0),work,budget)
    minimum=work.value(F(rows['original_minimum']))
    proved_floor=work.sub(rounding['uniform_generation_guard'],rounding['total_error'])
    proof_check=minimum>=proved_floor
    need(proof_check, 'all serialized original-row margins honor the proved storage bound')
    eligible=geometry['actual_word_gate'] and rows['all_original_rows_pass'] and proof_check
    return candidate,dict(schema='hepta.b49.exact-active-serialization.v1',
        one_absolute_serialization=True,complete_word_RN_even_checked=True,
        RN_progress={k:ledger[k] for k in ('RN_coordinates_intended','RN_coordinates_returned','RN_word_checks_completed')},
        coordinate_checks=checks,geometry=geometry,
        original_rows=rows,proved_minimum_original_slack=str(proved_floor),
        independent_storage_bound_check=proof_check,producer_eligible=eligible,
        protected147_exact=geometry['protected147_exact'],
        original_sphere_pass=geometry['exact_radius_pass'],
        geometry_no_repair_field_describes_checker_only=True,
        actual_producer_pass_claimed=False,fallbacks=0,rescaling=0,ULP_searches=0)
