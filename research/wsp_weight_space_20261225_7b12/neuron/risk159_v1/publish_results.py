"""Explicit public source/aggregate allowlist; never copy private model arrays."""
import ast
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def main():
    preparation = c.load(HERE/'PREPARATION_RESULT.json')
    aggregate = {k:v for k,v in preparation.items() if k not in ('cases','active_case','native_first_world_snapshot')}
    aggregate['full_private_preparation_record'] = c.pin(c.read(HERE/'PREPARATION_RESULT.json'))
    aggregate['all_case_evidence_manifest'] = c.pin(c.encoded(preparation['cases']))
    c.save(HERE,'PREPARATION_AGGREGATE.json',aggregate)
    fit = Path(c.load(HERE/'EVALUATION_PROTOCOL.json')['fit_root'])
    for name in ('RESULT.json','FITTED_PARAMETERS_FROZEN.json'):
        c.save(HERE,'FIT_RESULT.json' if name == 'RESULT.json' else name,c.read(fit/name),binary=True)
    names = [
        'RESULTS.zh.md','CONTRACT.zh.md','PROTOCOL.json','ANCHOR.json',
        'PREPARATION_AGGREGATE.json','QUALIFICATION.json','EVALUATION_SOURCE_FREEZE.json',
        'EVALUATION_PROTOCOL.json','EVALUATION_QUALIFICATION.json','EVALUATION_RESULT.json',
        'INDEPENDENT_VERIFICATION.json','FIT_RESULT.json','FITTED_PARAMETERS_FROZEN.json',
        'FIT_COLLECTION_RECEIPT.json',
        'prepare_anchor.py','prepare_teacher.py','risk_graph.py','risk_summary.py','policy.py',
        'fit_core.py','qualify.py','freeze_protocol.py','evaluate.py','qualify_evaluation.py',
        'collect_fit.py','verify_result.py','publish_results.py','build_fit_cloud.py','cloud_fit_template.py',
        'cloud_fit_v1/SOURCE.py','cloud_fit_v1/BUILD_RECEIPT.json',
        'cloud_fit_v1/cloud_fit_template.py','cloud_fit_v1/build_fit_cloud.py',
        'cloud_fit_v2/SOURCE.py','cloud_fit_v2/BUILD_RECEIPT.json']
    files = []
    for name in names:
        assert not any(x in name for x in ('private','.npz','.f64le'))
        raw = c.read(HERE/name)
        if name.endswith('.py'):
            tree = ast.parse(raw)
            assert not any(isinstance(node,ast.ImportFrom) and node.module == '__future__' for node in ast.walk(tree))
        files.append(dict(source=str(HERE/name),destination='neuron/risk159_v1/'+name,**c.pin(raw)))
    manifest = dict(schema='hepta-risk159-publication-allowlist-v1',
        files=files,total_bytes=sum(x['bytes'] for x in files),
        excludes=['private weights','worlds','H or Phi arrays','actions','full PMFs','Gram inputs','raw cloud archives'],
        source_of_truth='complete private evidence remains local; all listed files are source, contracts, hashes, or aggregate results',
        requested_destination='research/wsp_weight_space_20261225_7b12')
    c.save(HERE,'PUBLICATION_MANIFEST.json',manifest)
    print(json.dumps(dict(files=len(files),bytes=manifest['total_bytes'],manifest=c.pin(c.read(HERE/'PUBLICATION_MANIFEST.json')))))


if __name__ == '__main__':
    main()
