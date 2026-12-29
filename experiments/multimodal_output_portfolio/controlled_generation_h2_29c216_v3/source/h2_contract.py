"""Explicit new finite H2 contract; no numerical work at import."""
from fractions import Fraction as F
import hashlib,json
PROFILE='ndu.mm4.current-physical-raw.H2.v1'
MAX_DEPTH=2
ALPHA=F(1,2)
TICKS=16
MODES=(0,1,2,3)
SIGNS=(-1,1)
LAW_TEMPLATE=(1,1,2,2)
PRICE=F(1,2000)
ETA=4.0
COMMON_BOX=(F(-9,16),F(1))
SHAPES=((64,257),(3072,),(16000,),(12288,))
PAIRED_SOURCE_SHA256='aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe'
QVI_SOURCE_SHA256='437cfd85e627dd706be961b5f666ab2090c4b171d989745ca1f3908227c545e9'
PREFERENCE_MODE='declared_fixed_state_map'
CE_REFERENCE='normalized-retained-logword-real-expression'


def sha(value,label):
    if type(value) is not str or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):
        raise ValueError(label+': full SHA256')
    return value


def path(value,*,terminal=True):
    if (type(value) is not tuple or len(value)>(2 if terminal else 1)
        or any(type(e) is not tuple or len(e)!=2 or type(e[0]) is not int or e[0] not in MODES
               or type(e[1]) is not int or e[1] not in SIGNS for e in value)):
        raise ValueError('Exact finite H2 modal/sign path')
    return value


def all_paths():
    first=tuple(((m,s),) for m in MODES for s in SIGNS)
    return ((),)+first+tuple(p+((m,s),) for p in first for m in MODES for s in SIGNS)


def key(value):
    path(value)
    return 'root' if not value else '_'.join('m%d%s'%(m,'n' if s<0 else 'p') for m,s in value)


def plain(value):
    if type(value) is F:return {'numerator':str(value.numerator),'denominator':str(value.denominator)}
    if type(value) is tuple:return {'tuple':[plain(x) for x in value]}
    if type(value) is dict and all(type(k) is str for k in value):return {k:plain(v) for k,v in value.items()}
    if value is None or type(value) in (str,int,bool):return value
    raise TypeError('Exact contract JSON, no implicit float/repr')


def digest(value):
    return hashlib.sha256(json.dumps(plain(value),sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')).hexdigest()


def fees_from_original(old):
    import modal_finite_objective as original
    fid=original.fee_identity(old)
    if len(set(old['terminal']))!=1 or len(set(old['current']))!=1 or old['critic']!=PRICE:
        raise ValueError('Uniform original modal/critic prices')
    emit=old['terminal'][0]-PRICE;refine=old['current'][0];prep=old['static_total'][15]-emit
    if not 0<=emit<=F(1,100) or not 0<=refine<=F(1,50) or prep<0 or old['dynamic_root']!=prep+PRICE:
        raise ValueError('Exact original-price correspondence; no nominal rounding')
    for mask in range(16):
        if old['static_total'][mask]!=old['static_total'][15]-(4-mask.bit_count())*PRICE:
            raise ValueError('Original16 menu price words')
    result={'profile':PROFILE,'emit':emit,'refine':refine,'modal_child':PRICE,'critic':PRICE,
        'first_entry':PRICE,'root_preparation':prep,'old_fee_identity':fid,
        'resource_policy_sha256':old['resource_policy_sha256'],'old_fee_record_sha256':old['old_fee_record_sha256'],
        'new_placement':'child_W-minus_P;C0-minus_R-entry0;CE-minus_critic;root-minus_prep',
        'max_depth':2,'reference':CE_REFERENCE,'preference':PREFERENCE_MODE,'hardware_time_calibrated':False}
    result['identity']=digest(result)
    return result


def validate_fees(value):
    if type(value) is not dict or value.get('profile')!=PROFILE:raise ValueError('Explicit new tariff placement')
    if value.get('identity')!=digest({k:v for k,v in value.items() if k!='identity'}):
        raise ValueError('Frozen fee/placement words changed')
    for name in ('emit','refine','modal_child','critic','first_entry','root_preparation'):
        if type(value[name]) is not F or value[name]<0:raise ValueError('Exact nonnegative fee')
    if (value['modal_child']!=PRICE or value['critic']!=PRICE or value['first_entry']!=PRICE
        or value['max_depth']!=2 or value['reference']!=CE_REFERENCE or value['preference']!=PREFERENCE_MODE
        or value['emit']>F(1,100) or value['refine']>F(1,50)
        or value['new_placement']!='child_W-minus_P;C0-minus_R-entry0;CE-minus_critic;root-minus_prep'
        or value['hardware_time_calibrated'] is not False):
        raise ValueError('Fixed H2 fee/normalization/preference semantics')
    for name in ('old_fee_identity','resource_policy_sha256','old_fee_record_sha256'):
        sha(value[name],name)
    lower=-value['emit']-2*(F(1,4)+PRICE+value['refine']+2*PRICE)
    if lower-PRICE<COMMON_BOX[0]:raise ValueError('Conservative common child box not proved')
    return value
