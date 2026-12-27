"""Fraction comparisons of saved values, without forward/VJP/reference evaluation."""
import io,struct
from fractions import Fraction
import numpy as np
def exact(x):return Fraction(int(x['fraction_numerator_decimal']),int(x['fraction_denominator_decimal']))
def encoded(x):return {'fraction_numerator_decimal':str(x.numerator),'fraction_denominator_decimal':str(x.denominator)}
def plain(capture):
    seen={}
    def walk(x):
        if x is None or type(x) in (str,bool,int):return x
        keys=set(x)
        if keys=={'fraction_numerator_decimal','fraction_denominator_decimal'}:return exact(x)
        if keys=={'python_float_hex','ieee754_le_hex'}:return struct.unpack('<d',bytes.fromhex(x['ieee754_le_hex']))[0]
        if keys=={'object_ref'}:return seen[x['object_ref']]
        token=x['object_id']
        if 'array' in x:
            value=np.load(io.BytesIO(capture['array_bytes'][x['array']['content']]),allow_pickle=False);seen[token]=value;return value
        if 'dict_items' in x:
            value={};seen[token]=value
            for k,v in x['dict_items']:value[walk(k)]=walk(v)
            return value
        for kind in ('tuple','list'):
            if kind in x:
                value=[];seen[token]=value;value.extend(walk(v) for v in x[kind]);return value
        value={'__class__':x['class']};seen[token]=value
        for k,v in x['fields']:value[k]=walk(v)
        return value
    return walk(capture['value'])
def compare_saved(expanded,kernel,check):
    values={k:plain(v) for k,v in expanded.items()}
    def get(s):
        xs=[v for k,v in values.items() if k.endswith('_'+s)]
        check('unique_saved:'+s,len(xs)==1);return xs[0]
    oldout=get('old_zero_returned');newout=get('new_zero_returned');oldbar=get('old_zero_vjp_returned');newbar=get('new_zero_vjp_returned')
    check('R01_output_words',oldout[0].tobytes()==newout[0].tobytes())
    check('R01_state_bar_words',all(v.tobytes()==newbar['state'][k].tobytes() for k,v in oldbar.items()))
    check('R01_potential_zero',all(float(x)==0 for x in newbar['weights']['potentials'].flat))
    check('R01_mix_nonzero',any(float(x)!=0 for x in newbar['weights']['mix'].flat))
    oldnull=get('old_null_returned')[0];newnull=get('learned_null_returned')[0]
    check('R02_old_difference',max(abs(Fraction.from_float(float(a))-Fraction.from_float(float(b))) for a,b in zip(oldnull[0],oldnull[1]))<=Fraction(1,2**38))
    check('R02_new_difference',Fraction.from_float(float(newnull[1,8]))-Fraction.from_float(float(newnull[0,8]))==Fraction(1,256))
    mixed=get('mixed_forward_returned');bar=get('mixed_vjp_returned');reference=get('fraction_reference_returned')
    def flat(x):
        if type(x) in (list,tuple):return [z for v in x for z in flat(v)]
        return [x]
    mass=[]
    for n in range(2):
        for j in range(8):
            mass.extend(float(v) for v in bar['state']['active'][n,j]);mass.extend(float(v) for v in bar['state']['age'][n,j]);mass.append(float(bar['state']['escape'][n,j]))
    actuals={'output':list(mixed[0].flat),'learned':list(mixed[1]['learned'].flat),'boundary_bar':list(bar['state']['boundary'].flat),'mass_bar':mass,'potentials_bar':list(bar['weights']['potentials'].flat),'mix_bar':list(bar['weights']['mix'].flat)}
    comparisons=[]
    for name,actual in actuals.items():
        ref=flat(reference[name]);check('R03_shape:'+name,len(actual)==len(ref))
        errs=[abs(Fraction.from_float(float(a))-b) for a,b in zip(actual,ref)];limits=[Fraction(1,2**38)*(1+abs(b)) for b in ref]
        row={'coordinates':len(ref),'maximum_error':encoded(max(errs,default=Fraction())),'maximum_allowed':encoded(max(limits,default=Fraction())),'passed':all(e<=q for e,q in zip(errs,limits))}
        check('R03_fraction_comparison:'+name,row==kernel['cases'][2]['details'][name] and row['passed']);comparisons.append({'name':name,**row})
    signed=get('signed_forward_returned')[1]
    check('R04_negative_mass',float(signed['masses'][0,0,0])==-2.0**-48)
    check('R04_negative_zero',struct.pack('<d',float(signed['masses'][0,0,1]))==bytes.fromhex('0000000000000080'))
    for label in ('reject_mix','reject_phi','reject_l1','reject_tape'):
        error=get(label+'_exception');check('original_exception:'+label,error['type'] in ('ValueError','TypeError'))
    return {'R03_comparisons':comparisons,'R03_coordinates':sum(r['coordinates'] for r in comparisons),'scope':'Saved F64 and saved exact Fraction returns only; reference.evaluate and model/forward/pullback were not called.'}
