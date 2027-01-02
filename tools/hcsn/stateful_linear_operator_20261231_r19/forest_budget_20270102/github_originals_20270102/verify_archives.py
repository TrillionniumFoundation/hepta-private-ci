"""Read back saved GitHub originals without executing scientific code."""
import hashlib
import argparse
import json
import math
import re
from pathlib import Path
import statistics
import zipfile

ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--input-dir',type=Path,default=ROOT/'artifacts')
parser.add_argument('--output-dir',type=Path,default=ROOT)
args=parser.parse_args()
INPUT=args.input_dir
OUTPUT=args.output_dir
OUTPUT.mkdir(parents=True,exist_ok=True)
SPECS=[('v5',53279528160,18459346660,'a543b6bc613d00a302ebdaf8d91d63e56b502595',
        '3806b025aa2b5f541613dfceb43b6c128117d2bfd0c8fde7793aba6431b7154b',2110),
       ('v4',53278052494,18458153093,'173981a582ac9990a39440c8823e7fa51cb74355',
        'cd70c1f0b32a73a45ef542cb5d7130f2d10b36a8dd4d550616250e57f7d0b2a0',1977)]
expected=json.loads((ROOT/'EXPECTED_FREEZES.json').read_text())
reports=[]
for version,run,artifact,head,digest,assertions in SPECS:
    path=INPUT/f'HCSN_Forest_{version.upper()}_GitHub_{run}.zip'
    checks=[]
    def check(name,passed):
        checks.append(dict(name=name,passed=bool(passed)))
    data=path.read_bytes()
    check('artifact_sha256',hashlib.sha256(data).hexdigest()==digest)
    with zipfile.ZipFile(path) as archive:
        check('archive_crc',archive.testzip() is None)
        members=archive.namelist()
        check('unique_members',len(members)==len(set(members))==12)
        originals=json.loads(archive.read('GIT_ORIGINALS.json'))
        total=0
        for row in originals['files']:
            raw=archive.read(row['path']);total+=len(raw)
            check(row['path']+'/bytes',len(raw)==row['bytes'])
            check(row['path']+'/sha256',hashlib.sha256(raw).hexdigest()==row['sha256'])
            check(row['path']+'/git_blob',hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==row['git_blob'])
        check('manifest_total_bytes',total==originals['bytes'])
        check('manifest_source',originals['source_commit']==head)
        check('manifest_run',originals['run_id']==str(run))
        summary=json.loads(archive.read('SUMMARY.json'))
        env=json.loads(archive.read('CI_ENVIRONMENT.json'))
        before=json.loads(archive.read('SOURCE_BEFORE.json'))
        after=json.loads(archive.read('SOURCE_AFTER.json'))
        check('source_before_matches_frozen_commit',before==expected[version]['sha256'])
        check('source_after_unchanged',before==after==summary['source_sha256'])
        check('environment_binding',env['source_commit']==head and env['run_id']==str(run))
        science_checks=json.loads(archive.read('CHECKS.json'))
        recomputed_failures=[]
        errors=[]
        relative_errors=[]
        scaled_errors=[]
        for row in science_checks:
            actual,truth=row['actual'],row['expected']
            relative=bool(re.search(r'(?:\.rare\.(?:conditional_risk|conditional_feasible)|\.tiny_original_value|\.tiny_incremental_cost|\.tiny_control\.[0-9]+)$',row['name']))
            if isinstance(truth,(int,float)) and not isinstance(truth,bool):
                denominator=abs(truth) if relative else 1+abs(truth)
                error=(0.0 if actual==0 else math.inf) if denominator==0 else abs(actual-truth)/denominator
            else:
                error=0.0 if actual==truth else 1.0
            encoded_error=error if math.isfinite(error) else 'nonfinite'
            if encoded_error!=row['error'] or (error<=row['tolerance'])!=row['passed'] or not row['passed']:
                recomputed_failures.append(row['name'])
            errors.append(error)
            (relative_errors if relative else scaled_errors).append(error)
        check('saved_comparisons_recomputed',not recomputed_failures)
        check('assertion_count',len(science_checks)==summary['counts']['assertions']==assertions)
        check('source_run_passed',summary['status']=='passed' and summary['error'] is None)
        for name,key in [('SMALL_CASES.json','small'),('LARGE_CASES.json','large'),
                         ('GUARDS.json','guards'),('ROOT_FITS.json','root_fits'),('BENCHMARK.json','benchmarks')]:
            check('completed_'+key,len(json.loads(archive.read(name)))==summary['completed'][key])
        benchmark=json.loads(archive.read('BENCHMARK.json'))
        for name in ('candidate','old_enumerator'):
            median=statistics.median(r['seconds'][name] for r in benchmark)
            check('median_'+name,median==summary['benchmark_medians'][name])
        report=dict(run_id=run,artifact_id=artifact,source_commit=head,artifact_bytes=len(data),
            artifact_sha256=digest,passed=all(c['passed'] for c in checks),checks=checks,
            readback_check_count=len(checks),saved_scientific_comparisons_recomputed=len(science_checks),
            recomputed_failures=recomputed_failures,maximum_recorded_error_all_categories=max(errors),
            maximum_relative_error=max(relative_errors,default=0),relative_comparisons=len(relative_errors),
            maximum_scaled_or_exact_error=max(scaled_errors,default=0),
            metric_contract='Original fixed-commit check helper and explicit relative=True call-site suffixes; unchanged scientific tolerances',
            prior_readback_v1='Preserved in history/v1; used the wrong denominator for relative checks. No scientific rerun.',
            original_summary=summary,science_executions_in_this_readback=0)
        (OUTPUT/(version+'_READBACK.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        (OUTPUT/(version+'_SUMMARY.json')).write_bytes(archive.read('SUMMARY.json'))
        reports.append(report)
print(json.dumps([dict(version=s[0],run_id=r['run_id'],passed=r['passed'],readback_checks=r['readback_check_count'],
    saved_comparisons=r['saved_scientific_comparisons_recomputed'],failures=r['recomputed_failures']) for s,r in zip(SPECS,reports)]))
if not all(r['passed'] for r in reports):
    raise SystemExit(1)
