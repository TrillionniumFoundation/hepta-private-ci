"""HeptaRuntime scientific task: sealed sources, separate phase processes."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import time
import traceback
import urllib.request

CONFIG = {'task': 'hcsn37ba_norm_local_cpu_v1', 'artifact': 'hcsn37ba_norm_local_cpu_v1.tar.gz', 'commit': 'a08686e0fe104df0f1007c0802e4932c4e32eca1', 'files': {'qualification/hcsn_continuation_20261205/dynamic_network/PROTOCOL.md': 'fc18bbed0e34a48c265d9347828f4b29185c22b49b77f8038c03f458b6f4406c', 'qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py': '23e754e7b9acde706d7e347c8399a6ecd4e4462c5852a889766a34b669fe1d8c', 'qualification/hcsn_continuation_20261205/dynamic_network/experiment.py': 'c726e783b84ff700d33dc17e68ce4c4ef360cf34040bb193849e46fd86eb44bb', 'qualification/hcsn_continuation_20261205/dynamic_network/generic_readout_controls/run.py': '8f1c7243224f2c6e890be3a041b2bb8ba8fdd2c30e3f816c3fda971adab6d734', 'qualification/hcsn_continuation_20261205/dynamic_network/model.py': 'c837854323b28ebf584b882601d025f13b77f9f015b674c9a11f32509fe25cfb', 'qualification/hcsn_continuation_20261205/dynamic_network/standardized_fp32_readout/run.py': '5c45dd913e4de38f2a7409819fa0723cfa758d3737313b43987f7744798d1d10', 'qualification/hcsn_continuation_20261207/EVALUATION_PROTOCOL.md': '42a055b78a8ca0d849ee9a02d76d3165676105020bfa005082b146ecf1c2eb05', 'qualification/hcsn_continuation_20261207/TABLES.json': '1fc15ae5f12a4b8f3afcb9451e4bd238752d9fa102528702ed6479fc1e3b1e72', 'qualification/hcsn_continuation_20261207/evaluate_raw_norm.py': 'c5aa894bd75bd2bf16931a0c7d2b1c99c5352e67db8d3712cc74ba7fda7cbca8', 'qualification/hcsn_continuation_20261207/frozen_tables.npz': 'a02aee9e586168de9303ad0a0116d9af3f8be029542713f5676942c36d317820', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/CANDIDATES_SEAL.json': '4c663ddce70cdd41a1a211dbb00ae235ff464ad44deb8fecf4673ea3e23dff31', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/FIT.json': '5a9796d6dd2f99b1825c20c3cb7d7f8093f503b139d9e571b3b32e732c898425', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/PROTOCOL.json': 'dd9fb930679a6fda3bc0fcb4f2775d04ef4442a1340c855c8b231e88d1cf5d75', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/PROTOCOL_SEAL.json': '7fb4915f28cd9b497743f72bba67490d86f5b5456458a85ccd439560fd06ed3b', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/QUALIFICATION.json': '0212374bad2a3da0400508d520a4c302d70a4319045c411999060e345e18279f', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/SELECTION.json': 'd99076b21f508c36cbf4593ce63c772fc1b0854f8a40ca890cc44a3f4d41a0e4', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/all_caps.npz': 'cd021b6bbc5079dc1e685b24f2151436ca494c6b557fac0be1e63d97dc2280bd', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/candidates.npz': 'a7c928ca4a160f981a00dbedf3de6ac0d5626a14ac8fb95f742a8aa2a6b3057a', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/candidates_cap_10.npz': 'd0c30b8128564cf78e261f822065d3c8085f715374762d3c92e988764405fa83', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/candidates_cap_100.npz': '47a9b11399c2807fca7be4365c48dc34dba084e7bca7586af5041def9e25e9f1', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/candidates_cap_1000.npz': 'a7c928ca4a160f981a00dbedf3de6ac0d5626a14ac8fb95f742a8aa2a6b3057a', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/candidates_cap_10000.npz': '60a0ace4e1ced10acf8d8d244de400420e30454d42cc15320390f6b03716103a', 'qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/candidates_cap_unconstrained.npz': '18f4a6748b0dccfa4a2873fdb956522f2b18fee1d0d8f53587d1e1d0d5310e61', 'qualification/hcsn_continuation_20261207/raw_norm_repair/fit_raw_norm.py': '2ad35770a9f0a7a22a5f02321908714c1b12dd0740ae430b50e165374c42f7a9', 'qualification/hcsn_continuation_20261207/renewal_accelerator/PROTOCOL.md': 'b937a05bbff90ec43ee63b1e2b99a06a64ecc343ddd3baba81b71570ad53614c', 'qualification/hcsn_continuation_20261207/renewal_accelerator/qualify.py': '63eed4e86c941e36e2793b59cf441381b64751844c01329e2b849d6a9d19fe57', 'qualification/hcsn_continuation_20261207/renewal_accelerator/torch_renewal.py': '3c97543ed37fb0664ca5cf19e428d650d0c859ea6cb8d3549d65bee7532cbd53', 'qualification/hcsn_reset_identification_20261204/dynamic_flux_qualification/study.py': 'ce775c20ae2ab9255dc6ac3ca155e997da3fef447869d714d543525a7b40a36b', 'qualification/hcsn_reset_identification_20261204/hx_reset_bridge/native_source/contract-edit/contract_edit.py': 'fda19ff93a6821b80c401336aec8e6fc2034f5bcd1faec799f79285a2493b7c4', 'qualification/hcsn_reset_identification_20261204/hx_reset_bridge/native_source/theory/he_xiong_reference.py': '590f64bd6d40109f9a33721cd57759ae6b3ef9722d2784f092a27bc8c8662ab7', 'qualification/hcsn_reset_identification_20261204/hx_reset_bridge/study.py': 'ec7ea498ad842281c4a232e139a8bcb5e57efdebbc7576df5ce37bdd2edac65a', 'qualification/hcsn_rollover_audit_20261206/PROTOCOL.md': 'c9bdbb975c2256c650b3591c723429db34ff06f77566d09fd95c41b990b30268', 'qualification/hcsn_rollover_audit_20261206/ROBUSTNESS_PROTOCOL.md': '31c551dd4beafe69f404712b52c2b0f2e0dfb07589b3deb24b657fdb508098af', 'qualification/hcsn_rollover_audit_20261206/clock_adapter.py': 'cb4f6d6dd20f44cb70d34e7c5969855a06643f1b7694cd3a1d238c146673a670', 'qualification/hcsn_rollover_audit_20261206/operators.py': '7bab4b55a682bf7748cf566108879d050143bf634ca01d20eb2e03aced6b651f', 'qualification/hcsn_rollover_audit_20261206/robust_head.py': '4892704fae45a0bdbc85119ebd9142d7c40dc64d59c10d5017a950ff49a7ba94', 'qualification/hcsn_rollover_audit_20261206/robustness_results/candidates.npz': 'f366f4afbdd3c780a3c094b75e916a4aaa5f20a6dc8fe709246882552d367906', 'qualification/hcsn_rollover_audit_20261206/run_attribution.py': '68d0f60cb913cfbab75624f4e189d1b10b2d95bcb0eeff4ea8c266ccd378998e', 'qualification/hcsn_rollover_audit_20261206/run_robustness.py': '7cb4b45b7f1fe68b8ff44a7726e35ad9f707fb56e0aab09287fed2430cb17126', 'qualification/hcsn_rollover_audit_20261206/theory/finite_flow_grad.py': '6df05b9d0b3973476716295b107808e5f1c22b25d1ca8f8de96afa0d4bb03eb5', 'qualification/hcsn_rollover_audit_20261206/theory/finite_renewal.py': 'a68cb040935ef8d77661a7892bb1f8eb56c4a134a4ccdd957cf3dcc6a114185e', 'qualification/hcsn_rollover_audit_20261206/theory/reset_operator.py': 'ed5418a5e83d336fc74581d3931af3867a1b42f92702e79116a8165e07b25187'}, 'phases': [{'label': 'raw_norm_evaluation', 'args': ['source:qualification/hcsn_continuation_20261207/evaluate_raw_norm.py', 'evaluate', '--output', 'result:raw_norm_evaluation']}], 'execution_reason': 'GPU SaveKernel rejected maximum2GPUbatchsessions; separate CPU Kaggle plan blockedACCOUNT_OR_REQUEST_BUSY with no submission. Originalcloudrequests unchanged. Frozen NumPy-only evaluation on currentexecutor CPU.'}
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
BASE = Path('/kaggle/working') if Path('/kaggle/working').exists() else Path.cwd()
ROOT = BASE / CONFIG['task']
SOURCE = ROOT / 'source'
RESULTS = ROOT / 'results'
RESULTS.mkdir(parents=True, exist_ok=False)
started = time.perf_counter()
report = {'commit': CONFIG['commit'], 'task': CONFIG['task'], 'source_files': CONFIG['files'],
          'python': sys.version, 'platform': platform.platform(), 'phases': [],
          'cloud_provider_requested': 'kaggle', 'actual_execution_surface': 'current_executor_cpu', 'phases_change_source_or_select_test': False}

def write_report():
    (RESULTS/'RUN_MANIFEST.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')

def download(item):
    name, expected = item
    url = ('https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/'
           +CONFIG['commit']+'/'+name)
    req = urllib.request.Request(url, headers={'User-Agent': 'HeptaRuntime-frozen-research/1'})
    with urllib.request.urlopen(req, timeout=90) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ArithmeticError('download hash mismatch: '+name)
    path = SOURCE/name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return len(data)

def phase(label, args):
    began = time.perf_counter()
    command = [sys.executable]+[str(SOURCE/a[7:]) if a.startswith('source:') else
                              str(RESULTS/a[7:]) if a.startswith('result:') else a for a in args]
    print(json.dumps({'phase_start':label, 'command':command}), flush=True)
    with (RESULTS/(label+'.log')).open('w') as log:
        proc = subprocess.Popen(command, cwd=SOURCE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in proc.stdout:
            log.write(line)
            log.flush()
            print(line, end='', flush=True)
        code = proc.wait()
    record = {'label':label, 'command':command, 'exit_code':code,
              'seconds_including_process_start':time.perf_counter()-began}
    report['phases'].append(record)
    write_report()
    return code == 0

try:
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        report['downloaded_bytes'] = sum(pool.map(download, CONFIG['files'].items()))
    write_report()
    for item in CONFIG['phases']:
        needed = item.get('requires')
        if needed and not any(p['label']==needed and p['exit_code']==0 for p in report['phases']):
            report['phases'].append({'label':item['label'], 'skipped':True,
                                     'reason':'required phase failed: '+needed})
            write_report()
            continue
        phase(item['label'], item['args'])
except Exception:
    report['exception'] = traceback.format_exc()
    print(report['exception'], flush=True)
finally:
    report['wall_seconds'] = time.perf_counter()-started
    report['completed_all_phases'] = len(report['phases'])==len(CONFIG['phases']) and all(
        p.get('exit_code')==0 for p in report['phases'])
    report['result_files'] = {str(p.relative_to(RESULTS)):hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in sorted(RESULTS.rglob('*'))
                              if p.is_file() and p.name!='RUN_MANIFEST.json'}
    write_report()
    artifact = BASE/CONFIG['artifact']
    with tarfile.open(artifact, 'w:gz') as archive:
        archive.add(RESULTS, arcname='results')
    print(json.dumps({'artifact':str(artifact), 'bytes':artifact.stat().st_size,
                      'sha256':hashlib.sha256(artifact.read_bytes()).hexdigest(),
                      'completed_all_phases':report['completed_all_phases']}), flush=True)
if not report['completed_all_phases']:
    raise SystemExit(1)
