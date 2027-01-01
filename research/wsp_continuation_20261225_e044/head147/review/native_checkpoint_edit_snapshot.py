"""Edit 147 existing E6 parameters; preserve all other semantic fields and words."""
import copy
from fractions import Fraction as F
import gzip
import hashlib
import json
import numpy as np


class BudgetError(ValueError):
    pass


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def decode(raw):
    model=json.loads(gzip.decompress(raw))
    assert model['schema']=='joint-policy-v1' and model['head_dimensions']==[85,48,4]
    for name,shape in [('w1',(48,85)),('b1',(48,)),('w2',(4,48)),('b2',(4,))]:
        a=np.asarray(model['network'][name],dtype=np.float64)
        assert a.shape==shape and np.isfinite(a).all()
    return model


def protected(model):
    result=copy.deepcopy(model)
    result['network']['w2'][:3]=['EDITABLE_ROW']*3
    result['network']['b2'][:3]=['EDITABLE_BIAS']*3
    return canonical(result)


def protected_words(model):
    net=model['network']
    values=np.concatenate([np.asarray(net['w1']).ravel(),np.asarray(net['b1']).ravel(),
                           np.asarray(net['w2'])[3].ravel(),np.asarray(net['b2'])[3:].ravel()])
    assert len(values)==4177
    return np.asarray(values,dtype='<f8').tobytes()


def apply(raw,delta,radius):
    radius=F(radius);assert radius>0
    delta=np.asarray(delta,dtype=np.float64)
    if delta.shape!=(3,49) or not np.isfinite(delta).all():
        raise ValueError('expected finite binary64 delta of shape (3,49)')
    base=decode(raw);updated=copy.deepcopy(base)
    old=np.concatenate([np.asarray(base['network']['w2'],dtype=np.float64)[:3],
                        np.asarray(base['network']['b2'],dtype=np.float64)[:3,None]],axis=1)
    saved=old.copy();nonzero=delta!=0
    saved[nonzero]=np.add(old[nonzero],delta[nonzero],dtype=np.float64)
    if not np.isfinite(saved).all():raise ValueError('nonfinite saved parameter')
    actual=[F(float(b))-F(float(a)) for a,b in zip(old.flat,saved.flat)]
    squared=sum((x*x for x in actual),F(0))
    requested_squared=sum((F(float(v))**2 for v in delta.flat),F(0))
    if squared>radius**2:raise BudgetError('actual saved-parameter edit exceeds exact radius')
    updated['network']['w2'][:3]=saved[:,:48].tolist()
    updated['network']['b2'][:3]=saved[:,48].tolist()
    assert protected(base)==protected(updated)
    assert protected_words(base)==protected_words(updated)
    if squared==0:
        output=raw;mode='identity_noop' if np.all(delta==0) else 'rounded_no_parameter_change'
    else:
        output=gzip.compress(canonical(updated),mtime=0);mode='existing_parameter_edit'
        assert protected(base)==protected(decode(output))
        assert protected_words(base)==protected_words(decode(output))
    receipt={'mode':mode,'base':pin(raw),'edited':pin(output),'editable_coordinates':147,
             'changed_saved_coordinates':int(np.count_nonzero(old.view('u8')!=saved.view('u8'))),'actual_norm_squared':str(squared),
             'requested_norm_squared':str(requested_squared),'radius_squared':str(radius**2),
             'protected_semantics':pin(protected(base)),'protected_network_words':pin(protected_words(base)),
             'parameter_arithmetic':'componentwise binary64 add for nonzero requests; zero requests preserve words; exact saved-word budget',
             'evaluation_required':'original Actor on saved checkpoint; residual output shortcut is not the evaluation contract'}
    return output,receipt


def restore(current,before,receipt):
    if pin(current)!=receipt['edited']:raise ValueError('stale or different edited checkpoint')
    if pin(before)!=receipt['base']:raise ValueError('before snapshot does not match edit receipt')
    return before
