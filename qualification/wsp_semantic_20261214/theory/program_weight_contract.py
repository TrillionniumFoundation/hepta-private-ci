"""Pinned PAW/Tracr source audit and bounded HIA arithmetic admission probe.

Only seven explicitly whitelisted, non-neural PAW functions are executed.
No compiler checkpoint is loaded; no GPU inference or FuzzyBench claim follows.
The HIA part independently validates existing synthetic integer DAGs and rejects
malformed proposals. It is an offline research checker, not a Runtime route.
"""
from pathlib import Path
from hashlib import sha1, sha256
from datetime import datetime, timezone
import argparse
import ast
import copy
import hashlib
import json
import tempfile
import zipfile

PAW_COMMIT='13f144537fde0a58e6d9161ec876dc6470280960'
PAW_BLOB='bb4c1189311acb59833395a98da7ed45c6e475cf'
TRACR_COMMIT='9ce2b8c82b6ba10e62e86cf6f390e7536d4fd2cd'
TRACR_BLOB='ae8a5720cc1e1d7b22da957db848d2055cf92f40'
ORACLE_SHA='6305cc6fece7ac2cf7e5197cb97b21e3031c4249979471a406853426b3cc15b8'
I64_MAX=2**63-1


def pinned(path,blob=None,sha=None):
    raw=path.read_bytes()
    if blob:assert sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==blob
    if sha:assert sha256(raw).hexdigest()==sha
    return raw


def check_int(x,positive=False):
    if type(x) is not int or not -I64_MAX<=x<=I64_MAX or (positive and x<=0):
        raise ValueError('Expected an exact bounded integer')
    return x


def check_interval(lo,hi):
    if not -I64_MAX<=lo<=hi<=I64_MAX:raise ValueError('Signed i64 intermediate overflow')


def arithmetic_contract(network):
    """Sound rectangular input bounds; triangular ordering only narrows this set.

    Each multiply and each left-to-right partial sum is bounded independently.
    Passing proves this DAG's arithmetic on its declared input lattice, not its
    NDU semantics or predictive correctness. Those require separately pinned
    finite law and oracle evidence.
    """
    if network['input_order']!=['alpha','beta'] or network['input_constraint']!='alpha_int <= beta_int':
        raise ValueError('Threshold ABI mismatch')
    scale=check_int(network['input_scale'],True)
    bound=check_int(network['input_abs_bound'],True)
    nodes=network['nodes'];ranges=[];scales=[];seen=[];maximum=bound;operations=0
    for index,node in enumerate(nodes):
        q=check_int(node['scale'],True)
        declared=check_int(node['absolute_bound'])
        if declared<0:raise ValueError('Negative declared magnitude')
        op=node['op']
        if op=='input':
            source=check_int(node['input'])
            if source not in [0,1] or source in seen or index!=source or q!=scale:
                raise ValueError('Input index or scale mismatch')
            seen.append(source);lo,hi=-bound,bound
        elif op=='constant':
            lo=hi=check_int(node['value'])
        elif op=='relu':
            source=check_int(node['source'])
            if not 0<=source<index or q!=scales[source]:raise ValueError('ReLU parent or scale mismatch')
            lo,hi=(max(0,v) for v in ranges[source])
        elif op=='affine':
            lo=hi=check_int(node['bias'])
            check_interval(lo,hi)
            for source,coefficient in node['terms']:
                check_int(source);check_int(coefficient)
                if not 0<=source<index:raise ValueError('Non-topological affine parent')
                ends=[coefficient*v for v in ranges[source]]
                product_lo,product_hi=min(ends),max(ends)
                check_interval(product_lo,product_hi)
                lo,hi=lo+product_lo,hi+product_hi
                check_interval(lo,hi)
                maximum=max(maximum,abs(product_lo),abs(product_hi),abs(lo),abs(hi))
                operations+=2
        else:
            raise ValueError('Unsupported operator')
        check_interval(lo,hi)
        if max(abs(lo),abs(hi))>declared:raise ValueError('Claimed bound is too small')
        maximum=max(maximum,abs(lo),abs(hi))
        ranges.append((lo,hi));scales.append(q)
    if seen!=[0,1]:raise ValueError('Two threshold inputs required')
    out=network['outputs'];indices=[out['value']]+[i for _,i in out['scores']]
    if any(type(i)is not int or not 0<=i<len(nodes) for i in indices):raise ValueError('Output index')
    actions=[a for a,_ in out['scores']]
    if not actions or any(type(a)is not int for a in actions) or actions!=[a for a in [0,1,-1] if a in actions]:
        raise ValueError('Unsupported action or wait-first tie order')
    return dict(nodes=len(nodes),outputs=len(indices),relu=sum(n['op']=='relu' for n in nodes),
        multiply_and_add_checks=operations,largest_magnitude=maximum,
        magnitude_bits=maximum.bit_length(),input_scale=scale,input_integer_range=[-bound,bound],
        claim='Exact integer operations on the declared lattice; no semantic or market guarantee')


def pure_paw_probe(raw):
    source=ast.parse(raw)
    constants={}
    for node in source.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            constants[node.targets[0].id]=ast.literal_eval(node.value)
    whitelist={'compiler_prompt_examples','render_chat','pseudo_token_budget','build_compiler_input',
               'render_interpreter_prompt','runtime_manifest','bundle_program'}
    nodes=[n for n in source.body if isinstance(n,ast.FunctionDef) and n.name in whitelist]
    assert {n.name for n in nodes}==whitelist and all(not n.decorator_list for n in nodes)
    future=ast.ImportFrom(module='__future__',names=[ast.alias(name='annotations')],level=0)
    module=ast.fix_missing_locations(ast.Module(body=[future]+nodes,type_ignores=[]))
    env=dict(constants,Path=Path,json=json,hashlib=hashlib,zipfile=zipfile,datetime=datetime,timezone=timezone)
    exec(compile(module,'pinned_paw_pure_subset','exec'),env)
    checks=[]
    def record(name):checks.append(name)
    def rejects(name,action):
        try:action()
        except ValueError:record(name);return
        raise AssertionError(name)
    assert env['pseudo_token_budget'](100)==1024;record('short_spec_budget')
    assert env['pseudo_token_budget'](5056)==64;record('last_valid_spec_budget')
    rejects('long_spec_rejected',lambda:env['pseudo_token_budget'](5057))
    class PrefixTokenizer:
        eos_token='<eos>'
        def convert_tokens_to_ids(self,tokens):
            return list(range(constants['PREFIX_TOKEN_START'],constants['PREFIX_TOKEN_START']+len(tokens)))
        def apply_chat_template(self,messages,**kwargs):
            assert kwargs==dict(add_generation_prompt=True,tokenize=False,enable_thinking=False)
            return 'CHAT:'+messages[0]['content']
        def encode(self,text,**kwargs):
            assert text=='CHAT:[SPEC]\nMy spec\n[END_SPEC]\n\n[PSEUDO_PROGRAM]My pseudo<eos><prefix_1><prefix_2>'
            assert kwargs==dict(add_special_tokens=False)
            return [10,11,constants['PREFIX_TOKEN_START'],constants['PREFIX_TOKEN_START']+1]
    ids=env['build_compiler_input'](PrefixTokenizer(),'My spec','My pseudo',2)
    assert ids==[10,11,151669,151670];record('trained_prefix_prompt_exact')
    wrong=PrefixTokenizer();wrong.convert_tokens_to_ids=lambda x:[0]*len(x)
    rejects('wrong_prefix_vocabulary_rejected',lambda:env['build_compiler_input'](wrong,'My spec','My pseudo',2))
    configs=constants['COMPILERS']
    assert env['render_interpreter_prompt'](' Pseudo-program.\n',configs['compact'])=='Pseudo-program.\n\n[INPUT]\n{INPUT_PLACEHOLDER}\n[END_INPUT]'
    record('compact_prompt_exact')
    for kind,cfg in configs.items():
        rejects(kind+'_reserved_marker_rejected',lambda cfg=cfg:env['render_interpreter_prompt']('Read {INPUT_PLACEHOLDER}.',cfg))
        manifest=env['runtime_manifest'](cfg)
        assert manifest['runtime_id']==cfg['runtime_id']
        assert manifest['interpreter']==cfg['interpreter']
        assert manifest['local_sdk']['base_model']['sha256']==cfg['base_sha256']
        assert manifest['program_assets']['prefix_cache_required']==(kind=='compact')
        record(kind+'_runtime_bound_to_interpreter')
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary);adapter=directory/'synthetic.gguf';output=directory/'synthetic.paw'
            adapter.write_bytes(b'SYNTHETIC-NOT-A-MODEL')
            metadata=dict(lora_rank=64,lora_alpha=16,prefix_steps=64,
                          compiler_model='/private/training/checkpoint',opt_step=123)
            env['bundle_program'](output,adapter,cfg,'A function.','Pseudo-program.',
                                 'Instructions\n{INPUT_PLACEHOLDER}',metadata,'synthetic-test')
            with zipfile.ZipFile(output) as bundle:
                assert set(bundle.namelist())=={'adapter.gguf','meta.json','pseudo_program.txt','prompt_template.txt'}
                payload=bundle.read('meta.json').decode();m=json.loads(payload)
                assert '/private' not in payload and 'opt_step' not in payload
                assert m['runtime_id']==cfg['runtime_id'] and m['runtime']==manifest
                assert bundle.read('adapter.gguf')==b'SYNTHETIC-NOT-A-MODEL'
            record(kind+'_synthetic_bundle_manifest_exact')
    # This is an ABI fact, not a claim that a future trained or proved translator
    # could not be developed. The released artifacts directly target LM blocks.
    for cfg in configs.values():
        assert all('scorer.' not in path for _,path in cfg['modules'].values())
    return dict(executed_whitelisted_functions=sorted(whitelist),checks=checks,
        compiler_configs={k:dict(checkpoint=v['checkpoint'],revision=v['revision'],
            interpreter=v['interpreter'],layers=v['layers'],runtime_id=v['runtime_id'],
            modules=sorted(v['modules'])) for k,v in configs.items()},
        neural_mapper_executed=False,compiler_checkpoint_loaded=False,
        standard_tokenizer_downloaded=False,full_author_test_suite_run=False,
        directly_compatible_with_Hepta_price_adapter_ABI=False)


def tracr_probe(raw):
    source=ast.parse(raw)
    fn=next(n for n in source.body if isinstance(n,ast.FunctionDef) and n.name=='compile_rasp_to_model')
    documentation=ast.get_docstring(fn)
    for phrase in ['silent errors','approximation','numerical issues']:
        assert phrase in documentation
    arguments=[x.arg for x in fn.args.args]
    assert arguments[:3]==['program','vocab','max_seq_len']
    defaults={name:ast.literal_eval(value) for name,value in zip(arguments[-len(fn.args.defaults):],fn.args.defaults)
              if isinstance(value,ast.Constant)}
    assert defaults['mlp_exactness']==100
    calls=[ast.unparse(n.func) for n in ast.walk(fn) if isinstance(n,ast.Call)]
    assert 'validating.static_validate' in calls and 'basis_inference.infer_bases' in calls
    assert 'expr_to_craft_graph.add_craft_components_to_rasp_graph' in calls
    return dict(required_domain_inputs=arguments[:3],mlp_exactness_default=100,
                warns_unsupported_silent_errors=True,warns_approximation_and_numerical_issues=True,
                actual_Tracr_compile_executed=False)


def main(args):
    paw=pinned(args.paw_source,blob=PAW_BLOB)
    tracr=pinned(args.tracr_source,blob=TRACR_BLOB)
    oracle=json.loads(pinned(args.oracle,sha=ORACLE_SHA))
    checks={name:arithmetic_contract(n) for name,n in oracle['networks'].items()}
    rejected=[]
    base=oracle['networks']['global_root']
    for name,mutate in [
        ('input_order',lambda n:n.update(input_order=['beta','alpha'])),
        ('negative_scale',lambda n:n['nodes'][3].update(scale=-1)),
        ('forward_parent',lambda n:n['nodes'][3].update(terms=[[4,1]])),
        ('boolean_coefficient',lambda n:n['nodes'][3].update(terms=[[0,True]])),
        ('float_coefficient',lambda n:n['nodes'][3].update(terms=[[0,1.0]])),
        ('overflow_product',lambda n:n['nodes'][3].update(terms=[[0,I64_MAX]])),
        ('relu_scale',lambda n:n['nodes'][4].update(scale=1)),
        ('understated_bound',lambda n:n['nodes'][0].update(absolute_bound=0)),
        ('GELU_without_contract',lambda n:n['nodes'][4].update(op='gelu')),
        ('negative_output',lambda n:n['outputs'].update(value=-1)),
        ('duplicate_action',lambda n:n['outputs'].update(scores=[[0,80],[0,207]])),
        ('unknown_action',lambda n:n['outputs'].update(scores=[[2,80]]))]:
        proposal=copy.deepcopy(base);mutate(proposal)
        try:arithmetic_contract(proposal)
        except ValueError:rejected.append(name);continue
        raise AssertionError('Malformed proposal accepted: '+name)
    result=dict(schema='hepta.wsp.program-weight-contract-probe.v1',
        source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        sources=dict(PAW=dict(repository='programasweights/compiler',commit=PAW_COMMIT,
            file='compile.py',git_blob=PAW_BLOB,sha256=sha256(paw).hexdigest()),
            Tracr=dict(repository='google-deepmind/tracr',commit=TRACR_COMMIT,
            file='tracr/compiler/compiling.py',git_blob=TRACR_BLOB,sha256=sha256(tracr).hexdigest()),
            HIA_oracle_sha256=ORACLE_SHA),
        PAW=pure_paw_probe(paw),Tracr=tracr_probe(tracr),
        HIA=dict(validated_synthetic_graphs=checks,rejected_malformed_proposals=rejected,
                 runtime_integration=False,new_native_machine_execution=False),
        limits=['No pretrained PAW model or FuzzyBench benchmark was executed.',
                'Pure author functions and synthetic archive assets do not establish neural semantic correctness.',
                'HIA arithmetic admission is necessary but not sufficient: a finite-law semantic proof and artifact identity are still required.',
                'No natural-language contract is treated as an executable proof of NDU or cash performance.',
                'The existing HIA oracle is synthetic and finite-horizon; no actual cross-reset market law was fitted.'])
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(args.output),author_pure_checks=len(result['PAW']['checks']),
                         HIA_graphs=len(checks),malformed_rejected=len(rejected))))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--paw-source',type=Path,required=True)
    p.add_argument('--tracr-source',type=Path,required=True)
    p.add_argument('--oracle',type=Path,default=Path(__file__).with_name('global_reset_native.json'))
    p.add_argument('--output',type=Path,default=Path(__file__).with_suffix('.json'))
    main(p.parse_args())
