"""Compare all four tensors only after the new candidate seal; no inference."""
import json
import time
import numpy as np
from io_utils import dump,sha


def compare(protocol,reference_root,result_root,fits,seal_sha):
    start=time.process_time();wall=time.perf_counter();seal=result_root/'CANDIDATE_SEAL.json'
    assert sha(seal.read_bytes())==seal_sha
    assert json.loads(seal.read_text())['all_six_final_candidates_sealed']
    reference=protocol['postseal_references'];gates={}
    for fit in fits:
        case=fit['case'];gates[case]={}
        for domain in ['full','row']:
            item=fit['candidates'][domain+'_adaptive_PGD']
            old=reference_root/case/(domain+'_NumPy_PGD_full_state.npz')
            assert sha(old.read_bytes())==reference['full_state_SHA256'][case][domain]
            new=result_root/case/item['full_state_artifact']
            assert sha(new.read_bytes())==item['full_state_artifact_SHA256']
            with np.load(old,allow_pickle=False) as a,np.load(new,allow_pickle=False) as b:
                assert set(a.files)==set(b.files)=={'features.1.weight','features.1.bias','classifier.weight','classifier.bias'}
                checks={k:{'equal':a[k].shape==b[k].shape and a[k].dtype==b[k].dtype and a[k].tobytes()==b[k].tobytes(),
                           'reference_SHA256':sha(a[k].tobytes()),'candidate_SHA256':sha(b[k].tobytes())} for k in a.files}
            gates[case][domain]={'all_four_tensor_bytes_equal':all(v['equal'] for v in checks.values()),'tensor_checks':checks}
    cache_path=reference_root/'CACHED_QUALITY.json'
    assert sha(cache_path.read_bytes())==reference['quality_cache_SHA256']
    cache=json.loads(cache_path.read_text());reused={}
    for case,by_domain in gates.items():
        reused[case]={}
        for domain,gate in by_domain.items():
            if not gate['all_four_tensor_bytes_equal']:
                reused[case][domain]={'quality':'unknown','reason':'FULL_MODEL_BYTES_DIFFER','new_forward_calls':0}
                continue
            old_name=domain+'_NumPy_PGD'
            reused[case][domain]={'measurement':'Original retained F32 predictions; reused only after all-four-tensor byte identity',
                'repair':cache['evaluation'][case]['repair']['metrics'][old_name],
                'validation':cache['evaluation'][case]['validation']['metrics'][old_name],
                'exposed_test_repeat':cache['evaluation'][case]['exposed_test_repeat']['metrics'][old_name],
                'original_validation_choice':cache['choices'][case][old_name],
                'new_validation_selection_or_label_scan':False,'new_forward_calls':0}
    result={'candidate_seal_SHA256':seal_sha,'full_model_byte_gates':gates,
            'prior_quality_cache_SHA256':sha(cache_path.read_bytes()),'reused_quality':reused,
            'all_reference_reads_after_candidate_seal':True,'test_is_new_holdout':False,
            'cached_aggregate_reads':1,'new_test_array_reads':0,'new_model_calls':0,
            'original_validation_menu_or_choice_changed':False,
            'CPU_seconds':time.process_time()-start,'wall_seconds':time.perf_counter()-wall}
    dump(result_root/'POSTSEAL_IDENTITY_AND_CACHED_QUALITY.json',result)
    return result
