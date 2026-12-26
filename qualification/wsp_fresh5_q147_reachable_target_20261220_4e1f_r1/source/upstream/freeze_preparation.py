"""Pure metadata freeze for review. No scientific entry point is called."""
from pathlib import Path
import ast, json, os, sys
P = Path('/workspace/scratch/4e1fca64878e/fresh5_q147_quantized_lp_preparation_20261220_r1')
R = Path(__file__).resolve().parent
sys.path.insert(0, str(P/'source'))
from bound_io import identity, read_pin, save, bind_manifests


def main():
    sources = {}
    for f in sorted((P/'source').glob('*.py')):
        ast.parse(f.read_text(), filename=str(f))
        sources[f.name] = identity(f)
    for name in ('prepare_inputs.py', 'observe_runtime.py'):
        f = P/'preparation'/name
        ast.parse(f.read_text(), filename=str(f))
        sources['preparation/'+name] = identity(f)
    sources['preparation/freeze_preparation.py'] = identity(Path(__file__).resolve())
    cat = json.loads((P/'preparation/INPUT_CATALOG.private.json').read_text())
    for f in sorted(Path(cat['old_public_root']).glob('*.py')):
        sources['upstream/'+f.name] = identity(f)
    tests = json.loads((P/'preparation/ARTIFICIAL_EXTENSION_QUALIFICATION_R3.json').read_text())
    assert tests['status'] == 'PASSED' and tests['artificial_cases'] == 16 and tests['scientific_calls'] == 0
    assert all(sources[k]['sha256'] == v for k, v in tests['sources'].items())
    srcpin = save(R/'SOURCE_MANIFEST_R1.json', {'schema':'wsp.fresh5-q147-lp.source-manifest.v1','files':sources})
    runtime_pin = identity(P/'preparation/OBSERVED_RUNTIME_PROFILE_R1.json')
    profile = json.loads(read_pin(runtime_pin))
    for pin in profile['files'].values():
        read_pin(pin)
    claim = P/'claim'
    claim.mkdir(exist_ok=False)
    event = Path('/home/agent/wsp_literature_deliveries_20261220/fresh5_q147_quantized_lp_execution_r1')
    event.mkdir(exist_ok=False)
    st = os.statvfs(event)
    assert st.f_bavail*st.f_frsize >= 512*1024**2
    proto = json.loads((R/'PROTOCOL_SPEC.json').read_text())
    proto.update(source_manifest_pin=srcpin,
        input_manifest_pin=identity(P/'preparation/INPUT_MANIFEST.private.json'),
        catalog_pin=identity(P/'preparation/INPUT_CATALOG.private.json'),
        runtime_profile_pin=runtime_pin,
        artificial_test_pin=identity(P/'preparation/ARTIFICIAL_EXTENSION_QUALIFICATION_R3.json'),
        mathematical_contract_pin=identity(P/'MATHEMATICAL_CONTRACT_R2_ZH.md'),
        acceptance_amendment_pin=identity(P/'PRECONSTRUCTION_ACCEPTANCE_AMENDMENT_R2.json'),
        implementation_method_pin=identity(R/'IMPLEMENTATION_AND_BUDGET_ZH.md'),
        python_entry=profile['python_executable'], persistent_claim_root=str(claim), output_root=str(event/'run'),
        preparation_storage_observation={'path':str(event),'free_bytes':st.f_bavail*st.f_frsize,
                                         'block_bytes':st.f_frsize,'observation_is_not_reservation':True})
    checked = bind_manifests(proto)
    pp = save(R/'PROTOCOL_DRAFT_R1.json', proto)
    receipt = {'status':'READY_FOR_ROOT_REVIEW_NOT_RELEASED','protocol':pp,
        'source_manifest':srcpin,'input_manifest':proto['input_manifest_pin'],
        'catalog':proto['catalog_pin'],'runtime':runtime_pin,'qualification':proto['artificial_test_pin'],
        'full_identity_check':checked,'real_compilations':0,'solver_calls':0,'candidates':0,'Actor_calls':0,'DP_calls':0,
        'markers_absent':not any(claim.iterdir()) and not (event/'run').exists()}
    save(R/'PREPARATION_FREEZE_R1.json', receipt)
    print(json.dumps(receipt,sort_keys=True))


if __name__ == '__main__':
    main()
