"""Static AST/schema analysis only. No import or execution of ML libraries."""
import ast
import hashlib
import json
import math
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent
OFF = ROOT / 'official_source'
SCI = Path('/workspace/scratch/9712401570d1/greedy_model_compatibility_v1/review_bundle_v1/source')
ACT = Path('/dev/shm/pft971240-pythia-greedy-public-v1/received')
PINS = {
 'new_model': ('transformers/v5.24.1/src/transformers/models/gpt_neox/modeling_gpt_neox.py', '9368cb5bdcbc5703193a1e7c5ac0aa22ea6d167878ad8e09c31f185e668fe6ae'),
 'new_config': ('transformers/v5.24.1/src/transformers/models/gpt_neox/configuration_gpt_neox.py', '96d4f38cdbf4ecfcde2efe4b9268fac045cf47172e5f9166db55e99cef064ba2'),
 'new_loading': ('transformers/v5.24.1/src/transformers/modeling_utils.py', '13cfe87b11350fd7f7397130ab72246513ed95615db04086dc2ae9807636e9e4'),
 'conversion': ('transformers/v5.24.1/src/transformers/conversion_mapping.py', '6e4085f1c941c55b4d12cdddcbb6134a683fe3639af853988bcb1c026ac2d88c'),
 'conversion_core': ('transformers/v5.24.1/src/transformers/core_model_loading.py', 'bc6889c76ac9826f8f509a4b896312e1fa1774876636cc6d2eba4aa87811f209'),
 'torch_module': ('pytorch/v2.14.1/torch/nn/modules/module.py', 'd139fc1dc9adb172c208b8b470fc405d8037612c0f08768d275c5bbcc284b9c9'),
 'old_model': ('transformers/v4.40.0/src/transformers/models/gpt_neox/modeling_gpt_neox.py', 'fc61c702968b0a72bb13d091dbd185cfc834904be802da12daa0bdbee37a3742'),
 'old_config': ('transformers/v4.40.0/src/transformers/models/gpt_neox/configuration_gpt_neox.py', 'e3ea66370cc75993093581ec6606099967d75583902df72c3bbed4a7d06c5976'),
}
READS = {}

def rec(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def read(p, label, sha):
    b=p.read_bytes()
    if rec(b)['sha256'] != sha:
        raise ValueError('identity:' + label)
    READS[label]={'path':p,'identity':rec(b)}
    return b

def cls(tree, name):
    return next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name==name)

def method(c, name):
    return next(x for x in c.body if isinstance(x,ast.FunctionDef) and x.name==name)

def assignment(t, cn, attr):
    xs=[n for n in ast.walk(method(cls(t,cn),'__init__')) if isinstance(n,ast.Assign) and any(
        isinstance(k,ast.Attribute) and isinstance(k.value,ast.Name) and k.value.id=='self' and k.attr==attr for k in n.targets)]
    assert len(xs)==1
    return xs[0]

def main():
    wall,cpu=time.monotonic(),time.process_time()
    own=rec(Path(__file__).read_bytes())
    trees={k:ast.parse(read(OFF/rel,'official_source/'+rel,sha)) for k,(rel,sha) in PINS.items()}
    cfg=json.loads(read(SCI/'config.json','config.json','f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17'))
    runner=read(SCI/'science/run_greedy_replay.py','run_greedy_replay.py','52b33b7a24457f4db3f1a5dae95797ffa17f2a815fdbf1426dac0bf8f8faf6de').decode()
    actual=json.loads(read(ACT/'unpacked/science/science/RESULTS.json','actual/RESULTS.json','6f205b740b030562db13b3a6e57a1b510031cbdffc585cd92ed03975b49c3d70'))
    anchors=[]
    for cn,attr in [('GPTNeoXMLP','dense_h_to_4h'),('GPTNeoXMLP','dense_4h_to_h'),
                    ('GPTNeoXAttention','query_key_value'),('GPTNeoXAttention','dense'),
                    ('GPTNeoXLayer','input_layernorm'),('GPTNeoXLayer','post_attention_layernorm'),
                    ('GPTNeoXModel','embed_in'),('GPTNeoXModel','final_layer_norm')]:
        old,new=assignment(trees['old_model'],cn,attr),assignment(trees['new_model'],cn,attr)
        assert ast.dump(old.value)==ast.dump(new.value)
        anchors.append({'class':cn,'attribute':attr,'old_line':old.lineno,'new_line':new.lineno,'constructor':ast.unparse(new.value)})
    old,new=assignment(trees['old_model'],'GPTNeoXForCausalLM','embed_out'),assignment(trees['new_model'],'GPTNeoXForCausalLM','lm_head')
    assert ast.dump(old.value)==ast.dump(new.value)
    for which,attr in [('old_model','embed_out'),('new_model','lm_head')]:
        fn=method(cls(trees[which],'GPTNeoXForCausalLM'),'get_output_embeddings')
        assert len(fn.body)==1 and ast.unparse(fn.body[0])=='return self.'+attr
    mappings=[v for n in ast.walk(trees['conversion']) if isinstance(n,ast.Dict) for k,v in zip(n.keys,n.values)
              if isinstance(k,ast.Constant) and k.value=='GPTNeoXForCausalLM']
    assert len(mappings)==1 and isinstance(mappings[0],ast.List) and len(mappings[0].elts)==1
    mapping=mappings[0].elts[0]
    assert ast.unparse(mapping.func)=='WeightRenaming'
    kw={k.arg:ast.literal_eval(k.value) for k in mapping.keywords}
    assert kw=={'source_patterns':r'^embed_out\.','target_patterns':'lm_head.'}
    pt=cls(trees['new_loading'],'PreTrainedModel')
    assert ast.unparse(pt.bases[0])=='nn.Module'
    for c in [pt,cls(trees['new_model'],'GPTNeoXPreTrainedModel'),cls(trees['new_model'],'GPTNeoXForCausalLM')]:
        assert not any(isinstance(n,ast.FunctionDef) and n.name in ('load_state_dict','_load_from_state_dict') for n in c.body)
    h,v,m,layers=[cfg[k] for k in ['hidden_size','vocab_size','intermediate_size','num_hidden_layers']]
    assert (h,v,m,layers,cfg['attention_bias'],cfg['tie_word_embeddings'])==(128,50304,512,6,True,False)
    predicted={'gpt_neox.embed_in.weight':[v,h],'lm_head.weight':[v,h],
               'gpt_neox.final_layer_norm.weight':[h],'gpt_neox.final_layer_norm.bias':[h]}
    one={'input_layernorm.weight':[h],'input_layernorm.bias':[h],
         'post_attention_layernorm.weight':[h],'post_attention_layernorm.bias':[h],
         'attention.query_key_value.weight':[3*h,h],'attention.query_key_value.bias':[3*h],
         'attention.dense.weight':[h,h],'attention.dense.bias':[h],
         'mlp.dense_h_to_4h.weight':[m,h],'mlp.dense_h_to_4h.bias':[m],
         'mlp.dense_4h_to_h.weight':[h,m],'mlp.dense_4h_to_h.bias':[h]}
    for i in range(layers):
        predicted.update({'gpt_neox.layers.'+str(i)+'.'+k:s for k,s in one.items()})
    assert len(predicted)==76 and sum(math.prod(s) for s in predicted.values())==14067712
    assert 'head is not model.embed_out' in runner and 'expected_state["embed_out.weight"]' in runner
    assert actual['software']['official_class_source_sha256']['transformers.models.gpt_neox.modeling_gpt_neox.GPTNeoXForCausalLM']==PINS['new_model'][1]
    assert actual['software']['official_class_source_sha256']['transformers.models.gpt_neox.configuration_gpt_neox.GPTNeoXConfig']==PINS['new_config'][1]
    assert all(rec(r['path'].read_bytes())==r['identity'] for r in READS.values()) and rec(Path(__file__).read_bytes())==own
    result={'status':'completed_source_only_analysis','input_identities':{k:v['identity'] for k,v in READS.items()},
        'review_source_identity':own,'all_before_after_sha_equal':True,
        'source_only_expected_key_count':76,'source_only_expected_numel':14067712,'expected_keys_and_shapes':predicted,
        'constructor_ast_anchors':anchors,'head_constructor_identical':True,'head_lines':{'old':old.lineno,'new':new.lineno},
        'official_class_mapping':kw,'official_class_mapping_line':mapping.lineno,
        'actual_checkpoint_roster_observed':False,'actual_checkpoint_dtype_roster':None,
        'actual_checkpoint_only_this_difference_proved':False,'cross_version_forward_equivalence_proved':False,
        'new_model_instances':0,'new_checkpoint_reads':0,'new_forwards':0,'new_tests_or_scientific_runs':0,
        'scope':'Predicted standard-module parameter schema from pinned source/config, not live-model/checkpoint discovery.',
        'analysis_prefix_cost':{'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall}}
    (ROOT/'STATIC_SCHEMA_ANALYSIS_V1.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:result[k] for k in ['status','source_only_expected_key_count','source_only_expected_numel','actual_checkpoint_roster_observed','new_forwards']}))

if __name__=='__main__':
    main()
