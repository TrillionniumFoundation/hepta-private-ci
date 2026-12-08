"""Individually re-sealed semantic variants keep the same external anchor."""
import copy
import json
import numpy as np
from codec import save,sha

FAULTS=('missing_hcsn_state','missing_matched_state','missing_ordinary_state','missing_slow_total',
        'changed_clock','changed_normalizer','changed_readout','changed_source','changed_target',
        'changed_learned_recurrent','changed_prior_metric')


def make_variant(original,output,name):
    contract=json.loads((original/'CONTRACT.json').read_text());arrays=dict(np.load(original/'arrays.npz',allow_pickle=False))
    model=next(m for m in contract['models'] if m['backend']=='hcsn')
    ordinary=next(m for m in contract['models'] if m['backend']=='ordinary_linear')
    key=model['id']+'__';reason='missing_required_state_or_parameter'
    if name=='missing_hcsn_state':arrays.pop(key+'fast.real')
    elif name=='missing_matched_state':arrays.pop(key+'fast.matched')
    elif name=='missing_ordinary_state':arrays.pop(ordinary['id']+'__fast.single')
    elif name=='missing_slow_total':arrays.pop(key+'slow.total')
    elif name=='changed_clock':model['dt']=.0125;reason='qualification_identity_changed:clock'
    elif name=='changed_normalizer':arrays[key+'head.scale'][0]=np.nextafter(arrays[key+'head.scale'][0],np.inf);reason='qualification_identity_changed:normalizer'
    elif name=='changed_readout':arrays[key+'head.weights'][0,0]+=1e-6;reason='qualification_identity_changed:readout'
    elif name=='changed_source':
        first=sorted(contract['source_sha256'])[0];contract['source_sha256'][first]='0'*64;reason='qualification_identity_changed:source_sha256'
    elif name=='changed_target':contract['target_identity']['source_sha256']='0'*64;reason='qualification_identity_changed:target_identity'
    elif name=='changed_learned_recurrent':arrays[key+'params.recurrent'][0,0]+=1e-6;reason='qualification_identity_changed:parameters'
    elif name=='changed_prior_metric':arrays[key+'head.metric'][0,0]+=1e-6;reason='qualification_identity_changed:prior_metric'
    else:raise ValueError('undeclared fault')
    new_anchor=save(output,contract,arrays)
    return {'fault':name,'expected_reason':reason,'variant_manifest_sha256':sha(output/'MANIFEST.json'),
        'files_correctly_resealed':True,'new_anchor_generated_but_not_authorized':new_anchor['manifest_sha256'],
        'external_anchor_replaced':False}
