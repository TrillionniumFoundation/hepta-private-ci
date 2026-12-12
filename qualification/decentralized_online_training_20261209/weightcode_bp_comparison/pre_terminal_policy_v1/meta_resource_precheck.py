#!/usr/bin/env python3
"""Shape-only memory-path decision; no numerical model forward or training.

The pinned official Transformer executes on device='meta'. No parent weights,
SCAN labels, check results, or test results are loaded. Stored autograd tensor
shapes give logical storage volume, not a measured physical RAM upper bound.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import types

sys.dont_write_bytecode=True
HELPER_SHA='05a1f0e88ed701ea322b05c5bd7ef6d71b62a56817baf671bd918869f1314478'
PINS_SHA='24f736cc2d135ec89bb12a358abd4f10e52e2f3c508397a4799e43c824d777f5'
SPEC_SHA='817c54f5c87ad2fa362c900eb9c8dc4b578e73fd3997ee0655858e478b72b559'
POLICY={'name':'saved-storage-headroom-v1','maximum_cgroup_bytes':8<<30,
        'decision_limit_bytes':6<<30,'fixed_extra_reserve_bytes':1<<30,
        'largest_saved_storage_multiplier':2,'parameter_bytes_multiplier':4,
        'fallback_microbatch_rows':256,'physical_ram_upper_bound_claimed':False,
        'numerical_oracle_result_used_for_choice':False}
METHODS=('seq_grad_emb_head','rulegen_mixed_grad_full','rulegen_mixed_sparse19_sal')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def need(ok,why):
    if not ok:raise ValueError(why)


def model_config(spec):
    layers={r['name']:r for r in spec['layers']}
    count=len([n for n in layers if n.endswith('.attn')])
    value={'vocab_size':layers['tok_emb']['shape_w'][0],
        'seq_len':layers['pos_emb']['shape_w'][0],'n_out':len(spec['classes']),
        'pad_id':spec['input']['pad_id'],'d_model':layers['tok_emb']['shape_w'][1],
        'n_layers':count,'n_heads':layers['b1.attn']['n_heads'],
        'd_mlp':layers['b1.mlp']['shapes']['fc1.weight'][0]}
    need(value=={'vocab_size':17,'seq_len':59,'n_out':7,'pad_id':0,
                 'd_model':128,'n_layers':4,'n_heads':4,'d_mlp':512},'Exact original shape contract')
    need(spec['n_parameters']==803975,'Exact original parameter count')
    return value


def profile(torch,T,config,batch,scope):
    with torch.device('meta'):
        model=T.build_seq_model(T.TfmConfig(**config)).eval()
        x=torch.empty((batch,config['seq_len']),dtype=torch.int64,device='meta')
        y=torch.empty_like(x)
    for name,p in model.named_parameters():
        p.requires_grad_(scope=='all' or name in ('tok_emb.weight','head.weight','head.bias'))
    parameter_bytes=sum(p.numel()*p.element_size() for p in model.parameters())
    need(parameter_bytes==803975*4,'Exact meta parameter storage')
    saved=[];storages={};keep_alive=[]
    def pack(tensor):
        need(tensor.device.type=='meta','Only meta tensors accepted')
        storage=tensor.untyped_storage();key=str(storage._cdata)
        row={'shape':list(tensor.shape),'dtype':str(tensor.dtype),'storage_key':key,
             'logical_tensor_bytes':tensor.numel()*tensor.element_size(),
             'storage_bytes':storage.nbytes(),'requires_grad':tensor.requires_grad}
        saved.append(row);keep_alive.append(tensor);storages[key]=storage.nbytes()
        return tensor
    with torch.autograd.graph.saved_tensors_hooks(pack,lambda t:t):
        logits=model(x)
        loss=torch.nn.functional.cross_entropy(logits.reshape(-1,config['n_out']),y.reshape(-1),ignore_index=-1)
    need(loss.device.type=='meta' and loss.ndim==0,'Only scalar meta loss graph constructed')
    # Never call loss.backward(), optimizer.step(), item() or a numerical device.
    total=sum(storages.values());largest=max(storages.values(),default=0)
    estimate=total+2*largest+4*parameter_bytes+(1<<30)
    # Process-local pointer identities are not persisted as a cross-run identity.
    canonical={key:i for i,key in enumerate(storages)}
    for row in saved:row['storage_group']=canonical[row.pop('storage_key')]
    return {'batch_rows':batch,'trainable_scope':scope,'model_parameter_bytes':parameter_bytes,
        'saved_tensor_count':len(saved),'saved_unique_storage_count':len(storages),
        'saved_unique_storage_bytes':total,'largest_saved_storage_bytes':largest,
        'engineering_envelope_bytes':estimate,'headroom_rule_passed':estimate<=POLICY['decision_limit_bytes'],
        'saved_tensors':saved,'meta_graph_builds':1,'numerical_forward_calls':0,
        'backward_calls':0,'optimizer_steps':0,'measured_physical_ram_claimed':False}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-root',required=True,type=Path)
    p.add_argument('--launcher-helper',required=True,type=Path)
    p.add_argument('--pins',required=True,type=Path)
    p.add_argument('--model-spec',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    a=p.parse_args(argv)
    for name in ('source_root','launcher_helper','pins','model_spec','out'):
        setattr(a,name,getattr(a,name).absolute())
    helper_raw=a.launcher_helper.read_bytes();need(sha(helper_raw)==HELPER_SHA,'Exact reviewed file/source guard helper')
    helper=types.ModuleType('frozen_weightcode_guard');helper.__file__=str(a.launcher_helper)
    exec(compile(helper_raw,str(a.launcher_helper),'exec'),helper.__dict__)
    pins_raw=helper.raw_read(a.pins);need(sha(pins_raw)==PINS_SHA,'Exact fixed source pins')
    pins=helper.decode(pins_raw)
    spec_raw=helper.raw_read(a.model_spec);need(sha(spec_raw)==SPEC_SHA,'Exact original shape-only model specification')
    config=model_config(helper.decode(spec_raw))
    a.out.mkdir(parents=True,exist_ok=False)
    source=a.out/'verified_source';identity=helper.verify_source(a.source_root,pins,source)
    need(not any(n=='weightcode' or n.startswith('weightcode.') for n in sys.modules),'Fresh source import namespace')
    sys.path.insert(0,str(source))
    import numpy as np
    import torch
    from weightcode.models import transformer as T
    need(np.__version__=='2.3.5' and str(torch.__version__)=='2.15.0+cpu','Prepared exact CPU numeric environment')
    need(torch.version.cuda is None and torch.version.hip is None,'CPU-only Torch build')
    torch.set_num_threads(4)
    profiles={'experience65_emb_head':profile(torch,T,config,65,'embedding_and_head'),
              'rulegen4065_all':profile(torch,T,config,4065,'all'),
              'fallback256_all':profile(torch,T,config,256,'all')}
    decisions={}
    for method in METHODS:
        original=profiles['experience65_emb_head' if method=='seq_grad_emb_head' else 'rulegen4065_all']
        if original['headroom_rule_passed']:choice='official-fullbatch'
        elif profiles['fallback256_all']['headroom_rule_passed']:choice='global-token-mean-accum256-v1'
        else:choice='resource-unqualified'
        decisions[method]={'implementation':choice,'choice_before_any_numeric_training_or_check':True}
    need(helper.verify_source(a.source_root,pins)==identity and helper.verify_source(source,pins)==identity,
         'Original and copied official source unchanged')
    need(helper.raw_read(a.launcher_helper)==helper_raw and helper.raw_read(a.pins)==pins_raw
         and helper.raw_read(a.model_spec)==spec_raw,'Precheck inputs unchanged')
    result={'schema':'weightcode-scan-bp-meta-resource-precheck-v1','policy':POLICY,'model_config':config,
        'source_commit':pins['source_commit'],'source_tree':pins['source_tree'],'source_guard_helper_sha256':HELPER_SHA,
        'source_pins_sha256':PINS_SHA,'spec_sha256':SPEC_SHA,'python':sys.version,
        'numpy':np.__version__,'torch':str(torch.__version__),'torch_threads':torch.get_num_threads(),
        'profiles':profiles,'decisions':decisions,'meta_graph_builds':3,
        'parent_weights_loaded':False,'scan_labels_loaded':False,'numerical_forward_calls':0,
        'backward_calls':0,'optimizer_steps':0,'training_authorized':False,
        'test_outputs_accessed':False,'peak_ram_measured':False}
    helper.write_json(a.out/'META_RESOURCE_RESULT.json',result)
    print(json.dumps({'schema':result['schema'],'decisions':decisions,
        'resource_bytes':{k:v['engineering_envelope_bytes'] for k,v in profiles.items()},
        'numeric_forward':0,'backward':0,'optimizer_steps':0,'training_authorized':False},indent=2))


if __name__=='__main__':main()
