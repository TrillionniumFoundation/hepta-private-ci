"""Read-only source identities and existing receipt arithmetic; no numerical kernels."""
import hashlib
import json
from math import isqrt
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
IDENTITIES={}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def read(path,digest=None,size=None,as_json=True):
    path=path.resolve();name=str(path.relative_to(ROOT));raw=path.read_bytes()
    actual=hashlib.sha256(raw).hexdigest()
    require(digest is None or actual==digest,'source identity: '+name)
    require(size is None or len(raw)==size,'source size: '+name)
    IDENTITIES[name]=dict(sha256=actual,bytes=len(raw))
    return json.loads(raw) if as_json else raw


def manifest(path,expected):
    value=read(path,expected)
    for name,item in value['files'].items():
        digest=item['sha256'] if isinstance(item,dict) else item
        size=item.get('bytes') if isinstance(item,dict) else None
        read(path.parent/name,digest,size,False)
    return value


def main():
    if not __debug__:
        raise RuntimeError('review audit must not run under Python -O')
    output=HERE/'AUDIT.json'
    require(not output.exists(),'create-only review audit')
    own=read(HERE/'SOURCE_MANIFEST.json')
    for name,digest in own['files'].items():
        read(HERE/name,digest,as_json=False)
    gate=ROOT/'r18_gate';vector=ROOT/'r18_sparse/vector_v2'
    gm=manifest(gate/'FROZEN_QUALIFICATION.json','8f1237c32404e76726b672715e160d778829e38e5f3a88384ff12bd0026649c3')
    gr=manifest(gate/'RESULT_MANIFEST.json','f8c6b28d8387c23825f1a9a25b5a66e18cd2df79784d390ad02187443056147f')
    manifest(ROOT/'r17_fast/FROZEN_IMPLEMENTATION.json','aef4124d487bc436b051826ed039d9c39418b7401e8bf15a278b6e78363e1145')
    direct=read(ROOT/'r17_direct/FROZEN_DIRECT.json','ed73d142b31cbc882d639dbeabc4e4ebe7a0f18e3b6f054df92e777386298cd4')
    for name,digest in direct['files'].items():
        prefix,relative=name.split('/',1)
        require(prefix in ('fast','direct'),'Direct dependency prefix')
        read(ROOT/('r17_'+prefix)/relative,digest,as_json=False)
    vm=manifest(vector/'FROZEN_IMPLEMENTATION.json','15522cad8edb70c3029b3c99a782c1a1d3d81aed125f2dd944cda8aec6bc2aaf')
    read(ROOT/'r18_sparse/CONCURRENCY_AND_MEMORY.md','75c5784e9300bdee097e9abf4a914361911c3e72d54ac7915b1fc369bc2ce7f3',as_json=False)
    read(ROOT/'r18_sparse_review/MANIFEST.json','e7f448b79680896b250b71cfd20fc0546d0abd6eaf28f5a9145b8c8cebbd4c84')
    analysis=read(gate/'analysis.json','dfedaec69b2d44fa0fc7165a4984dca93642a0b4531fefb9ccf828799393adb7')
    execution=read(gate/'qualification_results/execution.json','8c041e105d9f3a8a0295409b450a9c4a814ca035017c1a5e1a7e5add82cf46b3')
    reports=read(gate/'qualification_results/artifacts/results.json')
    synthetic=read(gate/'qualification_results/artifacts/synthetic_results.json')
    fraction=read(gate/'qualification_results/artifacts/fraction_results.json')
    require(execution['exit_code']==0 and not execution['timed_out'],'author qualification incomplete')
    require(execution['source_manifest_sha256']==analysis['source_manifest_sha256']==gr['source_manifest_sha256']
            ==IDENTITIES['r18_gate/FROZEN_QUALIFICATION.json']['sha256'],'qualification source binding')
    require(analysis['performance_claim'] is False and reports['metadata']['performance_claim'] is False
            and reports['metadata']['sparse_state_enabled'] is False,'qualification scope')
    require(reports['complete'] is True and len(reports['runs'])==4,'four completed author streams')
    require(reports['synthetic']==synthetic and reports['fraction']==fraction,'same synthetic/Fraction report')
    for key in ('snapshots','queries','pair_implication_checks','whole_decision_mismatches','accepted','refused'):
        require(analysis['synthetic'][key]==synthetic[key],'synthetic metadata: '+key)
    require(analysis['fraction']==fraction and fraction['accepted']+fraction['refused']==fraction['compared'],
            'Fraction metadata')
    require(synthetic['whole_decision_mismatches']==0 and fraction['false_certificates']==0,'retained failures')
    stream_totals=dict(arrays=0,elements=0,shadow=0,rebuilds=0)
    for original,summary in zip(reports['runs'],analysis['streams']):
        require(original['identity']==summary['identity'],'stream ordering')
        require(sum(original['cost_ns'].values())+original['measured_other_cpu_ns']==original['cpu_ns']
                ==sum(original['phase_cpu_ns']),'saved online accounting')
        require(original['performance_claim'] is False and original['detail_cpu_is_nested_not_additive'] is True
                and original['shadow_work_inside_online_clock'] is True,'nested shadow scope')
        require(not any(original['differences_from_frozen'].values()) and summary['array_differences']==0,
                'author array discrepancy')
        require(original['gate_counts'].get('shadow_mismatches',0)==0
                ==summary['whole_decision_shadow_mismatches'],'author shadow discrepancy')
        require(original['accepted_rows']==summary['accepted'] and original['refused_rows']==summary['refused'],
                'unchanged acceptance metadata')
        stream_totals['arrays']+=len(original['arrays'])
        stream_totals['elements']+=sum(v['elements'] for v in original['arrays'].values())
        stream_totals['shadow']+=original['gate_counts']['shadow_decisions']
        stream_totals['rebuilds']+=original['rebuild_checks']
    require(stream_totals==dict(arrays=12,elements=374568,shadow=124877,rebuilds=352),'aggregate counts')
    require(stream_totals['arrays']==analysis['arrays_checked'] and stream_totals['elements']==analysis['array_elements_checked']
            and stream_totals['shadow']==analysis['full_stream_shadow_decisions'],'analysis aggregate binding')
    vq=read(vector/'qualification_v1/results.json','8c8765ca8cec79b77ad4f326027899f6e40d4e326920a8f49c4167ed950a887f')
    require(vq['complete'] is True and vq['mode']=='verify'
            and vq['implementation_manifest_sha256']==IDENTITIES['r18_sparse/vector_v2/FROZEN_IMPLEMENTATION.json']['sha256'],
            'vector author qualification binding')
    vector_counts=dict(small_systems=vq['small']['small_systems'],rejection_cases=len(vq['rejections']['cases']),
        stream_versions=sum(p['events'] for p in vq['panel']),source_boundaries=sum(len(p['boundaries']) for p in vq['panel']))
    require(vector_counts==dict(small_systems=64,rejection_cases=21,stream_versions=35945,source_boundaries=440),
            'vector author qualification counts')
    qmax=8*2**24;residual_bound=128*2_000_000*qmax+1_000_000*2**24
    require(128*qmax==2**34 and 2*128*qmax==2**35 and residual_bound<2**55,'full Q24 scalar bounds')
    arithmetic=dict(q_coefficient_cap=qmax,score_magnitude_cap=2**34,gap_magnitude_cap=2**35,
        conservative_residual_bound=residual_bound,residual_strict_bound=2**55,
        i64_max=2**63-1,isqrt_i64_max=isqrt(2**63-1),ridge_cap=1_000_000,
        vector_pair_cap=262144,min_chunk_rows_at_max_support=262144//128**2,
        pair_grid_bytes_at_w8=8*262144,pair_mask_bytes=262144,selected_pairs_bytes_at_w8=8*262144)
    result=dict(schema='r18-independent-gate-and-vector-source-review-v1',receipt_identity_checks_passed=True,
        all_file_identities=IDENTITIES,gate_frozen_sources=len(gm['files']),gate_final_files=len(gr['files']),
        vector_frozen_files=len(vm['files']),arithmetic_bounds=arithmetic,
        existing_author_gate_counts=dict(synthetic=analysis['synthetic'],fraction=analysis['fraction'],**stream_totals),
        existing_author_vector_counts=vector_counts,author_experiments_reexecuted=False,
        reviewer_gate_calls=0,reviewer_state_updates=0,reviewer_solve_calls=0,reviewer_cloud_or_native_jobs=0,
        performance_claim=False,new_data=0,
        scope='Source/receipt hashes, saved ledger arithmetic and scalar bounds only; no kernel import, replay or machine proof.')
    with output.open('x') as stream:json.dump(result,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps(dict(passed=True,files=len(IDENTITIES),stream_totals=stream_totals,
                         vector_counts=vector_counts,reviewer_kernel_calls=0),sort_keys=True))


if __name__=='__main__':
    main()
