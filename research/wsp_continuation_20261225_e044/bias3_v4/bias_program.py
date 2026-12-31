"""Five fixed semantic programs; only three existing continuation biases change."""
import copy
from fractions import Fraction as F
import numpy as np
import checkpoint_edit as edit

GAMMAS=(F(1,1024),F(1,256),F(1,64),F(1,16),F(1,4))
SCHEMA='hepta-original-bias3-fixed-program-v1'

def program(gamma):
    gamma=F(gamma);assert gamma in GAMMAS
    return {'schema':SCHEMA,'gamma':str(gamma),'operation':'lower_all_three_continuation_biases'}

def protected(model):
    clone=copy.deepcopy(model)
    for i in range(3):clone['network']['b2'][i]='<editable-bias>'
    return edit.canonical(clone)

def protected_words(model):
    words=[]
    for key in sorted(model['network']):
        array=np.asarray(model['network'][key],dtype='<f8').reshape(-1)
        if key=='b2':array=array[3:]
        words.extend(array.view('u8').tolist())
    assert len(words)==4321
    return tuple(words)

def bias_words(raw):
    return np.asarray(edit.decode(raw)['network']['b2'][:3],dtype='<f8').tobytes()

def apply(raw,recipe,radius):
    assert recipe==program(F(recipe['gamma']))
    gamma=F(recipe['gamma']);before=edit.decode(raw)
    delta=np.zeros((3,49));delta[:,48]=-float(gamma)
    saved,receipt=edit.apply(raw,delta,F(radius));after=edit.decode(saved)
    assert protected(before)==protected(after)
    assert protected_words(before)==protected_words(after)
    old=np.asarray(before['network']['b2'][:3],dtype=np.float64)
    new=np.asarray(after['network']['b2'][:3],dtype=np.float64)
    assert np.all(new<=old)
    actual=[F(float(b))-F(float(a)) for a,b in zip(old,new)]
    assert sum((x*x for x in actual),F(0))==F(receipt['actual_norm_squared'])
    assert receipt['changed_saved_coordinates']<=3
    receipt.update(program=recipe,ideal_norm_squared=str(3*gamma*gamma),
        actual_bias_differences=list(map(str,actual)),common_actual_translation=len(set(actual))==1,
        before_bias_words_le=bias_words(raw).hex(),after_bias_words_le=bias_words(saved).hex(),
        protected_nonbias_network_word_count=4321,
        protected_nonbias_words=edit.pin(np.asarray(protected_words(before),dtype='<u8').tobytes()),
        all_nonbias_fields_unchanged=True,
        parameter_fit_calls=0,gradient_calls=0)
    return saved,receipt
