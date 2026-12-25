"""Freeze the approved geometry query and self-contained CPU600 entry."""
import ast
import base64
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def main():
    source_names = ('build_inputs.py','qp_core.py','qualify.py','cloud_template.py','freeze.py','CONTRACT.zh.md')
    sources = {}
    for name in source_names:
        raw = c.read(HERE/name)
        if name.endswith('.py'):
            tree = ast.parse(raw)
            assert not any(isinstance(n,ast.ImportFrom) and n.module == '__future__' for n in ast.walk(tree))
        sources[name] = c.pin(raw)
    qualified = c.load(HERE/'QUALIFICATION.json')
    assert qualified['core'] == sources['qp_core.py'] and qualified['source'] == sources['qualify.py']
    inputs = c.load(HERE/'INPUT_BUILD_RECEIPT.json')
    assert inputs['source'] == sources['build_inputs.py']
    raw_input = c.read(Path(inputs['output'])/inputs['package']['file'],inputs['package'])
    risk_path = HERE.parent/'risk159_v1'/'PROTOCOL.json'
    risk = c.load(risk_path,inputs['inherited_risk_protocol'])
    policy_source = c.read(HERE.parent/'risk159_v1'/'policy.py',risk['source_files']['policy.py'])
    p = dict(schema='hepta-policy159-minimum-norm-query-contract-v1',sources=sources,
        request_id='wsp25-7b12-policy159-teacher-qp-v1',account='qiqian',provider='colab',
        prior_risk_protocol=inputs['inherited_risk_protocol'],prior_audit=inputs['inherited_audit'],
        inputs=inputs['package'],input_build=c.pin(c.read(HERE/'INPUT_BUILD_RECEIPT.json')),
        qualification=c.pin(c.read(HERE/'QUALIFICATION.json')),radius=risk['fit']['radius'],
        eta=risk['risk']['eta'],problems=[dict(name='closure',strict_margin='0'),
            dict(name='strict_margin',strict_margin='1/4294967296')],
        skip_second_iff='exact closure combination certificate excludes original radius',
        optimizer=dict(method='L-BFGS-B',dual_initialization='zero',maxiter=4096,maxfun=8192,
            maxls=50,maxcor=20,ftol=1e-15,gtol=1e-10,gradient='explicit dual gradient; no model backpropagation'),
        acceptance='exact original ball and strict constraints, then all1052 actual frozen F64 actions equal teacher',
        post_acceptance='evaluate every eligible arm on original177 full PMFs, no candidate reselection',
        compiled_linear_problem='exact saved F64 Phi and exact difference of base score words',
        independent_law_use='only previously revealed positive-support union; labels from learned teacher',
        new_worlds=0,new_full_Actor_calls=0,actual_Hepta_QP_queries_at_freeze=0,
        actual_model_parameters_constructed_at_freeze=0,new256_used=False,production_applied=False,
        resource_profile='private-ml-cpu600-as16g-art96m-v1',dependency_installations=False,
        predeclared_numpy=['2.3.5','2.4.6'],predeclared_scipy='1.x with minor>=10 and fixed synthetic qualification')
    c.save(HERE,'PROTOCOL.json',p)
    contract = dict(scientific_protocol=c.pin(c.read(HERE/'PROTOCOL.json')),radius=p['radius'],eta=p['eta'],
        input=c.pin(raw_input),arrays=inputs['arrays'],metadata=inputs['metadata'],
        qp_core=sources['qp_core.py'],policy=risk['source_files']['policy.py'])
    prefix = ('CONTRACT = '+repr(contract)+'\nQP_CORE_B64 = '+repr(base64.b64encode(c.read(HERE/'qp_core.py')).decode())+
              '\nPOLICY_B64 = '+repr(base64.b64encode(policy_source).decode())+'\n').encode()
    raw = prefix+c.read(HERE/'cloud_template.py')
    assert len(raw) <= 262144
    ast.parse(raw)
    c.save(HERE,'SOURCE.py',raw,binary=True)
    receipt = dict(schema='hepta-policy159-cloud-build-v1',source=c.pin(raw),scientific_protocol=contract['scientific_protocol'],
        input=contract['input'],input_local_path=str(Path(inputs['output'])/inputs['package']['file']),
        requested_artifacts=['QP_EVIDENCE.private.zip','SUMMARY.json'],
        automatically_added_artifacts=['hepta-input-attestation.json','hepta-process-resources.json'],
        actual_Hepta_QP_queries=0,actual_model_parameters=0,actual_new_worlds=0)
    c.save(HERE,'BUILD_RECEIPT.json',receipt)
    print(c.encoded(receipt).decode())


if __name__ == '__main__':
    main()
