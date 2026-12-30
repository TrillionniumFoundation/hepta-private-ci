"""Byte/ZIP identity review only; no project import or scientific computation."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

BASE = Path('/workspace/library-files/hepta_private_ci_29c21622_work')
SOURCE = BASE / 'ndu_theory/continuous_output_control_limit_v1'
DELIVERY = BASE / 'ndu_theory/continuous_output_control_limit_v1_delivery'
OUTPUT = Path(__file__).parent / 'ROOT_SOURCE_PEER.json'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    mfraw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
    assert pin(mfraw) == {'bytes': 3128, 'sha256': '6885fd87b56c6ba960adac859933841774f535e0ba2b680bead718e088965857'}
    mf = json.loads(mfraw)
    rows = {}
    for name, expected in mf['files'].items():
        raw = (SOURCE / name).read_bytes()
        assert pin(raw) == expected, name
        rows[name] = expected
    assert len(rows) == 16
    raw = (DELIVERY / 'SOURCE_ORIGINALS.zip').read_bytes()
    assert pin(raw) == {'bytes': 93451, 'sha256': 'bc432b1b948bbe77e02f024bb2b26531c6fd72d1df93ab0ab95d854739c8bc18'}
    with ZipFile(DELIVERY / 'SOURCE_ORIGINALS.zip') as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == 17
        assert set(names) == set(rows) | {'SOURCE_MANIFEST.json'}
        for name in names:
            body = z.read(name)
            assert body == (SOURCE / name).read_bytes(), name
    contract = json.loads((SOURCE / 'FUTURE_EXPERIMENT_CONTRACT.json').read_bytes())
    assert contract['actual'] is None and contract['implementation'] is None
    assert contract['independent_saved_reader'] is None
    assert not contract['scientific_executed'] and not contract['root_approved']
    assert sum(f['h_records'] for f in contract['families']) == 28
    assert contract['finite_domain']['total_declared_records'] == 36
    result = {'schema': 'ndu.root.continuous-control-source-peer.v1',
              'verdict': 'ADMIT_CONDITIONAL_LOCAL_THEORY',
              'source_manifest': pin(mfraw), 'all_payloads': rows,
              'source_zip': pin(raw), 'complete_member_identity': True,
              'mathematical_review': 'REVIEW_ZH.md',
              'future_36_cases_executed': False, 'scientific_actual': None,
              'new_project_model_solver_native_H_cloud_calls': 0,
              'global_value_convergence_admitted': False,
              'runtime_dispatch_authorized': False}
    assert not OUTPUT.exists()
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'result': 'PASS', 'receipt': str(OUTPUT), **pin(OUTPUT.read_bytes())}))


if __name__ == '__main__':
    main()
