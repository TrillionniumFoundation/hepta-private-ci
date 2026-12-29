"""Bind the public manifests and replay the exact variance checks in both interpreter modes."""
from pathlib import Path
from fractions import Fraction as F
import json,sys,subprocess
from ..main_delta11_20261229.check import check,blob
from ..main_delta13_20261229.check import read,identity
from ..main_delta16_20261229.check import inventory
from ..main_delta22_20261229.check import HEAD as RESTORED
from ..main_delta24_20261229.check import HEAD as BASE
HEAD="19887a661693df01cf77f1c837b45d49f044e58d"
DOC=Path(__file__).resolve().parents[3]/'research/hcsn_main_delta25_20261229'
A='research/cell_system_review_20261229'

def bridge(path):
    f=read(path/'SOURCE_FREEZE_V2.json')['files']
    for k,p in f.items():
        check(identity(path/k)==p['sha256'] and (path/k).stat().st_size==p['bytes'],k)
    s=path/'check_variance_bound_v2.py'
    check(s.name in f,'source')
    for mode,lab in enumerate(('normal','optimized')):
        p=subprocess.run([sys.executable,'-I','-B',*(['-O'] if mode else []),str(s)],
                         cwd=path,timeout=90,capture_output=True,check=True)
        check(not p.stderr,'stderr')
        r=json.loads(p.stdout)
        record=read(path/f'RESULT_V2_{lab}.json')
        for x in (r,record):
            check(x.pop('elapsed_seconds')>0 and x.pop('python'),'metadata')
        check(r==record and r['checks_executed']==49961 and r['all_passed'] and
              r['ordered_law_profile_comparisons']==24843 and r['zero_distance_comparisons']==273 and
              r['python_optimization_level']==mode and r['python_debug']==(mode==0) and
              not r['uses_assert_for_qualification'] and r['invalid_quarter_constant_rejected'],'grid')
    return dict(grid=24843,checks_per_mode=49961,modes=2,variance_peak=r['largest_variance_bound_ratio'])

def images(root,path):
    spec=read(path/'SOURCE_MANIFEST.json')
    check(len(spec['entries'])==18 and identity(path/'SOURCE_FREEZE.json')==spec['source_freeze_sha256'],'image')
    for r in spec['entries']:
        b=blob(root,r['path'],r['git_blob_sha'])
        check(len(b)==r['bytes'] and identity(root/r['path'])==r['sha256'],r['path'])
    units=read(path/'run1/UNIT_RESULTS.json')
    rec=read(path/'run1/COMPACTION_RECEIPT.json')
    check(units['all_passed'] and units['methods']==8 and units['skipped']==0 and
        units['training_steps']==units['model_forward_calls']==rec['model_forward_calls']==0,'image scope')
    check(rec['cap_passed'] and rec['original_inputs_unchanged'] and not rec['original_records_rewritten']
        and rec['compact_archive']['sha256']==spec['artifact_result']['compact_zip_sha256']
        and len(rec['arms'])==2,'pack')
    for v in rec['arms']:
        check(v['all_four_tensors_bitwise_equal'] and len(v['compact_storage_bytes'])==4 and
              set(v['compact_storage_bytes'].values())=={8*28*28*4} and v['compact']['bytes']==102557,'storage')
    before,after=rec['original_archive']['bytes'],rec['compact_archive']['bytes']
    check(before==4935850 and after==1813990 and after<4194304<before,'cap')
    return dict(entries=18,old=before,compact=after,save=before-after,reopened_private_archive=False)

def matrix(a,b):
    return [[sum(x*y for x,y in zip(row,col,strict=True)) for col in zip(*b,strict=True)] for row in a]

def graph(path):
    item=read(path/'IDENTITY_V2.json')
    check(identity(path/item['file'])==item['sha256'],'graph text')
    a=[[0,2],[0,0]]
    b=[[0,0],[2,0]]
    check(matrix(a,a)==matrix(b,b)==[[0,0],[0,0]] and matrix(b,a)==[[0,0],[0,4]],'alternation')
    # Apply the sufficient condition to the fixed terminal field, including rounding.
    speech=DOC.with_name('hcsn_speech_field_20261229')
    obs=read(speech/'ISSUE.json')
    source=DOC.parents[1]/'tools/hcsn/speech_field_20261229/state.hepta'
    check(identity(source)==obs['hia']['assembly']=='5ffd4582f5c6942a55b0e8d65f931e4d2c6aaf652ab6a9f7bf7cc4ddeccf4d90','speech')
    T=[[F(255,256),F(1,256)],[F(0),F(31,32)]]
    w=[[2],[1]]
    q=max(x[0]/y[0] for x,y in zip(matrix(T,w),w))
    check(q==F(511,512),'q')
    # Starting from zero, each step adds at most one Q30 unit (drive and transition).
    e=[[F(0)],[F(0)]]
    for _ in range(64):e=[[z+1] for z, in matrix(T,e)]
    bound=max(v[0] for v in e)/2**30
    check(obs['terminal_max']<=float(bound)<=64/2**30,'measurement')
    return dict(alternating_gain=4,field_weight=[2,1],q=str(q),sixty_four_step_max=float(bound),
                actual=obs['terminal_max'],additional_row_norm_budget_exclusive=str(1-q),full_network=False)

def run(root):
    n=inventory(root,read(DOC/'SOURCES.json'),BASE,HEAD,8,44)
    a=root/A
    val=a/'validation'
    ctl=read(val/'CONDITIONAL_SOURCE_PUBLISHED.json')
    sp=read(val/'NATURAL_SPEECH_INCREMENT_IDENTITY.json')
    rust=read(val/'RUST_MOMENT_INCREMENT_IDENTITY.json')
    check(ctl['recovery_commit']==RESTORED and ctl['matched_sources']==ctl['declared_sources']==19,'recovery')
    check(sp['published_files_checked']==47 and sp['source_metadata_records_checked']==384 and
          sp['frozen_source_inputs_checked']==14 and sp['all_identity_checks_passed'],'speech')
    check(rust['source_and_dependency_entries_checked']==10 and rust['rust_rows']==832,'rust')
    check(read(val/'HIA_CAPABILITY_RECHECK.json')['new_native_workload_cases']==0,'no new HIA')
    return dict(commit=HEAD,changes=44,bytes=n,images=images(root,a/'image_artifact_v2'),
                stability=graph(a/'graph_composition_v2'),memory=bridge(a/'memory_utility_bridge'))

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2,allow_nan=False))
