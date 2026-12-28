"""Independent interventions on the public WeightCode SCAN reproduction.

Run from the pinned WeightCode checkout after `weightcode reproduce scan`.
Requires only NumPy.  The original publication's test commands have already
been evaluated, so these are retrospective mechanistic checks.
"""
import hashlib
import importlib.util
import json
import os
import sys
import time
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2')
import numpy as np
from weightcode.baselines.instance_io import load_instance
from weightcode.common.identity import params_sha256
from weightcode.examples.scan import test_rows,PROGRAM_SHA256,CHILD_SHA256
from weightcode.evalkit import scanskill as K
from weightcode.harness.seqskill import scan_experience


def add(base,delta):
    return {k:(v.astype(np.float64)+delta.get(k,0)).astype(np.float32)for k,v in base.items()}


def permute(base,p):
    """An exact real reparameterization, leaving attention head coordinates fixed."""
    out={}
    for name,v in base.items():
        if name in ('tok_emb.weight','pos_emb.weight','head.weight'):
            a=v[:,p]
        elif name.startswith('ln_f.')or'.ln1.'in name or'.ln2.'in name:
            a=v[p]
        elif any('.attn.'+q+'.weight'in name for q in 'qkv')or'.mlp.fc1.weight'in name:
            a=v[:,p]
        elif name.endswith('.attn.o.weight')or name.endswith('.mlp.fc2.weight'):
            a=v[p,:]
        elif name.endswith('.attn.o.bias')or name.endswith('.mlp.fc2.bias'):
            a=v[p]
        else:
            assert name=='head.bias'or any(name.endswith('.attn.'+q+'.bias')for q in 'qkv')or name.endswith('.mlp.fc1.bias')
            a=v
        out[name]=a.copy()
    return out


def main(out):
    inst=load_instance(out/'downloads/hf/weights/instances/ncc5c260f')
    base=inst.params
    new,old=test_rows(out/'downloads/scan',inst.private)
    rec=sorted((out/'runs').glob('*/result.json'))[-1]
    root=rec.parent/'replay'
    with np.load(root/'run/out/deltas.npz',allow_pickle=False)as a:
        delta={k:a[k]for k in a.files}
    child=add(base,delta)
    assert params_sha256(child)==CHILD_SHA256
    files={k:hashlib.sha256((out/'downloads/hf/records/sessions/s9be29c2c302e4daa/final'/k).read_bytes()).hexdigest()
           for k in ('centroid_meanrow_floor.py',)}
    assert files['centroid_meanrow_floor.py']==PROGRAM_SHA256
    result=dict(schema='hepta.wsp.weightcode-interventions.v1',source_commit='297c24db4b63c09a78d3552ac5f90865eaf95c9a',
        base_sha256=inst.params_sha256,child_sha256=CHILD_SHA256,program_sha256=PROGRAM_SHA256,
        test='published 2568 new and 1000 old commands, retrospective intervention',arms={},permutations=[])
    xp={name:np.asarray(data['x'])for name,data in [('new',new),('old',old)]}
    baseline={k:K.predict(inst.forward,base,v,64)for k,v in xp.items()}
    save=lambda:(out/'interventions18.json').write_text(json.dumps(result,indent=2)+'\n')
    def evaluate(name,params):
        tic=time.monotonic()
        r=K.scan_readout_arrays(new,old,inst.forward,base,params,64,base_pred=baseline)
        r['seconds']=time.monotonic()-tic
        r['changed']=sum(int((base[k]!=params[k]).sum())for k in base)
        r['params_sha256']=params_sha256(params)
        result['arms'][name]=r;save();print(name,r['new']['em_child'],r['old']['em_child'],flush=True)
        return r
    evaluate('published',child)
    evaluate('embedding_only',add(base,{k:v for k,v in delta.items()if k=='tok_emb.weight'}))
    evaluate('output_only',add(base,{k:v for k,v in delta.items()if k.startswith('head.')}))
    evaluate('no_new_bias',add(base,{k:v for k,v in delta.items()if k!='head.bias'}))
    evaluate('reverse',add(base,{k:-v for k,v in delta.items()}))
    evaluate('half',add(base,{k:.5*v for k,v in delta.items()}))
    evaluate('restored',{k:v.copy()for k,v in base.items()})
    assert result['arms']['restored']['params_sha256']==inst.params_sha256
    code=out/'downloads/hf/records/sessions/s9be29c2c302e4daa/final/centroid_meanrow_floor.py'
    spec=importlib.util.spec_from_file_location('published_weight_program',code)
    program=importlib.util.module_from_spec(spec);spec.loader.exec_module(program)
    layout=json.loads((inst.instance_dir/'model_spec.json').read_text())
    experience,_=scan_experience(inst)
    # The three seeds were fixed before these interventions.  They are changes
    # of coordinates of one network, not independently trained networks.
    probe=np.concatenate([xp['new'][:32],xp['old'][:32]])
    original_logits=inst.forward(base,probe)
    for seed in (121414,121415,121416):
        p=np.random.default_rng(seed).permutation(128)
        parent=permute(base,p)
        probe_logits=inst.forward(parent,probe)
        error=float(np.abs(probe_logits-original_logits).max())
        assert np.array_equal(probe_logits.argmax(-1),original_logits.argmax(-1))and error<1.e-4
        copied=add(parent,delta)
        tic=time.monotonic()
        rebuilt_delta=program.update(dict(params=parent,forward=inst.forward,layout=layout),experience)
        rebuilt=add(parent,rebuilt_delta);seconds=time.monotonic()-tic
        expected=permute(child,p)
        params_error=max(float(np.abs(rebuilt[k].astype(float)-expected[k]).max())for k in base)
        # Base correctness is independently checked on the full test set.
        current={k:K.predict(inst.forward,parent,v,64)for k,v in xp.items()}
        assert all(np.array_equal(current[k],baseline[k])for k in current)
        measures={}
        for label,model in [('copied_delta',copied),('rerun_program',rebuilt)]:
            measures[label]=K.scan_readout_arrays(new,old,inst.forward,parent,model,64,base_pred=current)
        result['permutations'].append(dict(seed=seed,base_probe_max_logit_difference=error,
            full_base_predictions_identical=True,rerun_seconds=seconds,
            rerun_equals_aligned_child=params_sha256(rebuilt)==params_sha256(expected),
            rerun_aligned_max_parameter_difference=params_error,measurements=measures))
        save();print('permutation',seed,params_error,measures['copied_delta']['new']['em_child'],measures['rerun_program']['new']['em_child'],flush=True)
    assert params_sha256(inst.params)==inst.params_sha256
    result['original_unchanged']=True;result['complete']=True;save()
    print('RESULT',json.dumps(result),flush=True)


if __name__=='__main__':main(Path(sys.argv[1]))
