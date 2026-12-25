"""One small artificial-word preparation qualification; no model/data access."""
import hashlib,json,time
from pathlib import Path
from exact_f32_round import round_f64_word_to_f32,verify_nearest_even,lift_f32_word_to_f64,f64_magnitude,f32_magnitude

def main():
    start=time.perf_counter();cpu=time.process_time();root=Path(__file__).resolve().parent
    destination=root.parent/'private/preparation/ROUNDING_PREPARATION_QUALIFICATION.private.json'
    if destination.exists():raise FileExistsError('Preparation test receipt already exists; no repeat')
    tie_one=(1023<<52)+(1<<28)
    normal_edge=(897<<52)-(1<<29)
    overflow_edge=(1151<<52)-(1<<28)
    cases=[
      ('positive-zero',0,0,None),
      ('negative-zero',1<<63,1<<31,None),
      ('below-even-midpoint',tie_one-1,0x3f800000,None),
      ('even-midpoint',tie_one,0x3f800000,None),
      ('above-even-midpoint',tie_one+1,0x3f800001,None),
      ('odd-midpoint',(1023<<52)+(3<<28),0x3f800002,None),
      ('negative-even-midpoint',(1<<63)|tie_one,0xbf800000,None),
      ('minimum-F32-subnormal',874<<52,1,None),
      ('half-minimum-subnormal',873<<52,0,None),
      ('above-half-minimum-subnormal',(873<<52)+1,1,None),
      ('minimum-F32-normal',897<<52,0x00800000,None),
      ('normal-subnormal-midpoint',normal_edge,0x00800000,None),
      ('below-normal-subnormal-midpoint',normal_edge-1,0x007fffff,None),
      ('binade-carry-midpoint',(1024<<52)-(1<<28),0x40000000,None),
      ('below-overflow-midpoint',overflow_edge-1,0x7f7fffff,None),
      ('overflow-midpoint',overflow_edge,None,'OverflowError'),
      ('infinite',0x7ff0000000000000,None,'ValueError'),
      ('NaN',0x7ff8000000000001,None,'ValueError'),
    ]
    results=[];quantizer_calls=neighbour_checks=lifts=0
    for name,word,expected,rejection in cases:
        row={'name':name,'input64_hex':format(word,'016x'),'expected32_hex':None if expected is None else format(expected,'08x'),'expected_rejection':rejection}
        try:
            quantizer_calls+=1;got=round_f64_word_to_f32(word)
            if rejection is not None:raise AssertionError('Expected rejection not returned')
            assert got==expected,(name,hex(got),hex(expected))
            neighbour_checks+=1;assert verify_nearest_even(word,got)
            lifts+=1;lift=lift_f32_word_to_f64(got)
            assert f64_magnitude(lift)==f32_magnitude(got)
            assert lift>>63==got>>31
            row.update(result32_hex=format(got,'08x'),lifted64_hex=format(lift,'016x'),passed=True)
        except (ValueError,OverflowError) as error:
            assert type(error).__name__==rejection,(name,repr(error))
            row.update(rejection=type(error).__name__,passed=True)
        results.append(row)
    result={'schema':'hepta.f32-rounding.artificial-boundary-qualification.v1','passed':True,'cases':results,
      'counts':{'artificial_quantizer_calls':quantizer_calls,'independent_neighbour_checks':neighbour_checks,'exact_lifts':lifts,'model_Q_word_conversions':0,'Actor_DP_optimizer_training_calls':0},
      'source':{n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in ('exact_f32_round.py','qualify_exact_rounding.py')},
      'preparation_only':True,'wall_seconds':time.perf_counter()-start,'CPU_seconds':time.process_time()-cpu}
    with destination.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k!='cases'}))

if __name__=='__main__':main()
