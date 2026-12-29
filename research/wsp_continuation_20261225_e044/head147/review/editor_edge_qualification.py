"""Exercise the actual edit helper on synthetic boundary cases, not E6 data."""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np


def fixture(word):
    net={'w1':np.zeros((48,85)).tolist(),'b1':np.zeros(48).tolist(),
         'w2':np.zeros((4,48)).tolist(),'b2':np.zeros(4).tolist()}
    net['w2'][0][0]=float(word)
    net['w2'][3][0]=-0.0
    net['b1'][0]=-0.0
    model={'schema':'joint-policy-v1','head_dimensions':[85,48,4],
           'network':net,'opaque_immutable_metadata':{'sentinel':'preserve','signed_zero':-0.0}}
    return gzip.compress(json.dumps(model,allow_nan=False).encode(),mtime=0)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--editor-source',type=Path,required=True)
    args=parser.parse_args()
    spec=importlib.util.spec_from_file_location('head147_editor_under_review',args.editor_source)
    editor=importlib.util.module_from_spec(spec);spec.loader.exec_module(editor)
    outcomes={}
    raw=fixture(-0.0)
    output,receipt=editor.apply(raw,np.zeros((3,49)),F(1,2))
    assert output==raw and receipt['mode']=='identity_noop'
    assert receipt['changed_saved_coordinates']==0
    outcomes['zero_edit_with_signed_zeros']={'entire_gzip_equal':True,'receipt_mode':receipt['mode']}

    raw=fixture(-2.0**-55)
    delta=np.zeros((3,49));delta[0,0]=.5
    try:
        editor.apply(raw,delta,F(1,2))
    except editor.BudgetError:
        rejected=True
    else:
        rejected=False
    assert rejected
    outcomes['rounded_subtraction_false_accept_counterexample']={'actual_editor_rejects':True}

    raw=fixture(1.0)
    delta=np.zeros((3,49));delta[0,0]=np.nextafter(np.float64(0),np.float64(1))
    output,receipt=editor.apply(raw,delta,F(1,2))
    assert output==raw and receipt['mode']=='rounded_no_parameter_change'
    assert receipt['actual_norm_squared']=='0' and F(receipt['requested_norm_squared'])>0
    outcomes['nonzero_request_absorbed_by_storage']={'entire_gzip_equal':True,'receipt_mode':receipt['mode']}

    raw=fixture(0.0)
    delta=np.zeros((3,49));delta[0,0]=.125;delta[1,48]=-.25
    output,receipt=editor.apply(raw,delta,F(1,2))
    assert receipt['mode']=='existing_parameter_edit' and receipt['changed_saved_coordinates']==2
    assert F(receipt['actual_norm_squared'])==F(5,64)
    original,edited=editor.decode(raw),editor.decode(output)
    assert editor.protected(original)==editor.protected(edited)
    assert editor.protected_words(original)==editor.protected_words(edited)
    outcomes['synthetic_nonzero_edit']={'changed_coordinates':2,'actual_norm_squared':'5/64',
        'protected_semantics_equal':True,'protected_network_words_equal':True}
    result={'schema':'hepta-head147-editor-edge-qualification-v1','passed':True,'outcomes':outcomes,
        'source_under_review':{'bytes':args.editor_source.stat().st_size,
            'sha256':hashlib.sha256(args.editor_source.read_bytes()).hexdigest()},
        'qualification_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'user_checkpoint_reads':0,'world_reads':0,'gradient_calls':0,
        'real_model_candidates':0,'production_parameter_writes':0,'used_for_selection':False,
        'scope':'in-memory synthetic checkpoint boundary behavior; original E6 Actor not exercised'}
    target=Path(__file__).parent/'EDITOR_EDGE_QUALIFICATION.json'
    with target.open('x') as stream:
        json.dump(result,stream,sort_keys=True,indent=2)
        stream.write('\n')
    print(json.dumps({'passed':True,'outcomes':outcomes,'result':str(target)}))


if __name__=='__main__':main()
