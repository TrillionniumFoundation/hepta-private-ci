"""Independent public BabyAI original101 reference; native HeptaRuntime Colab CPU."""
import base64
import concurrent.futures
import datetime
import gzip
import hashlib
import importlib.util
import json
import os
import pathlib
import platform
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.dont_write_bytecode = True
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '4'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
os.environ['SDL_VIDEODRIVER'] = 'dummy'
REQUEST_ID = 'wsp3fa-babyai-original-lwf-independent-20261202-v2'
ARM_METHOD = 'ft_full_lwf'
EXPECTED_STEPS = 1200
ARM_INDEX = 1
ARTIFACT_NAME = 'ORIGINAL101_LWF_ENVIRONMENT_V2_EVIDENCE.zip'
RUNTIME_ANCHOR = '/content/hepta_wsp3fa_original_repl_20261202_v1__runtime_identity.json'
RUNTIME_INVENTORY_SOURCE = "import hashlib,importlib,json,os,platform,sys\nfrom pathlib import Path\nimport numpy as np\nimport torch\nimport gymnasium,minigrid,threadpoolctl\nprint(json.dumps({'phase':'pre_assert_import_metadata','numpy':np.__version__,'torch':torch.__version__,'gymnasium':gymnasium.__version__,'minigrid':minigrid.__version__,'numpy_origin':np.__file__,'gymnasium_origin':gymnasium.__file__,'minigrid_origin':minigrid.__file__,'new_model_forward_calls':0,'new_optimizer_steps':0},sort_keys=True),flush=True)\nthreadpoolctl.threadpool_limits(4)\ntorch.set_num_threads(1);torch.set_num_interop_threads(1)\ntorch.use_deterministic_algorithms(True);torch.backends.mkldnn.enabled=False\nassert np.__version__=='2.4.6' and gymnasium.__version__=='1.4.0' and minigrid.__version__=='3.2.0'\nassert torch.get_num_threads()==torch.get_num_interop_threads()==1\npools=threadpoolctl.threadpool_info()\nassert all(p['num_threads']==4 for p in pools if p['user_api']=='blas')\ndef file_hash(p):\n h=hashlib.sha256()\n with open(p,'rb') as f:\n  for b in iter(lambda:f.read(1048576),b''):h.update(b)\n return {'bytes':Path(p).stat().st_size,'sha256':h.hexdigest()}\nfiles={}\nfor label,path in [('python',sys.executable),('torch_C',torch._C.__file__),('libtorch_cpu',Path(torch.__file__).parent/'lib/libtorch_cpu.so'),('numpy_core',importlib.import_module('numpy._core._multiarray_umath').__file__)]:\n files[label]=file_hash(path)\nfiles['numpy_module']=file_hash(np.__file__)\nassert files['numpy_module']=={'bytes':26277,'sha256':'92a46f791e453926d3292af2582b89995a289475f0eaaea71a949823200b838a'}\nassert files['numpy_core']=={'bytes':10452641,'sha256':'d527de761a83209d571d666d215696d9c9540acc5c4e96753b1dca59694516fa'}\nfor i,p in enumerate(pools):files['pool_'+str(i)+'_'+p['prefix']]=file_hash(p['filepath'])\ncpu={}\nfor line in Path('/proc/cpuinfo').read_text().splitlines():\n if ':' in line:\n  k,v=line.split(':',1)\n  if k.strip() in ('model name','flags','vendor_id') and k.strip() not in cpu:cpu[k.strip()]=v.strip()\nobj={'schema':'hepta.babyai.colab.runtime-identity.v1','python':sys.version,'python_major_minor':list(sys.version_info[:2]),'numpy':np.__version__,'torch':torch.__version__,'gymnasium':gymnasium.__version__,'minigrid':minigrid.__version__,'threadpoolctl':threadpoolctl.__version__,'torch_threads':1,'torch_interop_threads':1,'blas_threads':4,'mkldnn':False,'deterministic_algorithms':True,'platform_system':platform.system(),'machine':platform.machine(),'cpu':cpu,'torch_config':torch.__config__.show(),'threadpools':[{k:v for k,v in p.items() if k!='filepath'} for p in pools],'native_files':files,'new_model_forward_calls':0,'new_optimizer_steps':0}\nb=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\\n').encode()\np=Path(sys.argv[1])\nwith p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())\nprint(json.dumps({'runtime_identity_bytes':len(b),'runtime_identity_sha256':hashlib.sha256(b).hexdigest(),'new_model_forward_calls':0,'new_optimizer_steps':0}))\n"
SOURCE_INPUT = '/content/hepta_wsp3fa_original_repl_20261202_v1__sources_lwf.json.gz'
SOURCE_INPUT_BYTES = 294596
SOURCE_INPUT_SHA = '43aafc700db7ac11c92ad7eaf7a9e15482227b05a1d2d126db734f3466416628'
BUNDLE = None
BUNDLE_SHA = '4e65b7d8ff93d77d58697f1f0518d8394fdb389314840a936be9aad063a989b2'
ASSETS = [{'path': 'weights/instances/p6ce8ad67/model.npz', 'bytes': 4612300, 'sha256': '0962af1cef27ac32b119f8a858a7e9fc6061d45a01ca7e4c1f97a71e0ea719e6', 'url': 'https://huggingface.co/datasets/Boom5426/WeightCode/resolve/4c27541829737b8a4c438634d12792043409706d/weights/instances/p6ce8ad67/model.npz'}, {'path': 'weights/instances/p6ce8ad67/evidence.npz', 'bytes': 171168, 'sha256': 'd2f35c78ca8d14202f1e81a8ffc660abfb2b78807dad6d6e6d2cf211d306dd96', 'url': 'https://huggingface.co/datasets/Boom5426/WeightCode/resolve/4c27541829737b8a4c438634d12792043409706d/weights/instances/p6ce8ad67/evidence.npz'}, {'path': 'weights/instances/p6ce8ad67/forward.py', 'bytes': 7253, 'sha256': '985e5df1a931c3329612be73c7616bb8c4b613bdf8227d6d810822efd34ff6cf', 'url': 'https://huggingface.co/datasets/Boom5426/WeightCode/resolve/4c27541829737b8a4c438634d12792043409706d/weights/instances/p6ce8ad67/forward.py'}, {'path': 'records/sessions/s2502912e3f1b2c04/trial/model_spec.json', 'bytes': 8606, 'sha256': '20bde59dbe26fcc55bc958fdfaf756ff1af34d5f61b201d7c54ff06af2a6d017', 'url': 'https://huggingface.co/datasets/Boom5426/WeightCode/resolve/4c27541829737b8a4c438634d12792043409706d/records/sessions/s2502912e3f1b2c04/trial/model_spec.json'}, {'path': 'weights/session_finals/s2502912e3f1b2c04/model.npz', 'bytes': 4612300, 'sha256': 'ff813b2d2e245706129f855970dcb7317a2a2d2476a9efd32f8be99aa9348bf8', 'url': 'https://huggingface.co/datasets/Boom5426/WeightCode/resolve/4c27541829737b8a4c438634d12792043409706d/weights/session_finals/s2502912e3f1b2c04/model.npz'}, {'path': 'records/sessions/s2502912e3f1b2c04/final/pickup_blockfwd_v2.py', 'bytes': 24919, 'sha256': 'aab4dc7a8fc45aab6fdd2a78077315d6f5e5204368ae001688e48f84d2acfbcd', 'url': 'https://huggingface.co/datasets/Boom5426/WeightCode/resolve/4c27541829737b8a4c438634d12792043409706d/records/sessions/s2502912e3f1b2c04/final/pickup_blockfwd_v2.py'}]
WHEELS = [{'filename': 'cloudpickle-3.1.2-py3-none-any.whl', 'sha256': '9acb47f6afd73f60dc1df93bb801b472f05ff42fa6c84167d25cb206be1fbf4a', 'url': 'https://files.pythonhosted.org/packages/88/39/799be3f2f0f38cc727ee3b4f1445fe6d5e4133064ec2e4115069418a5bb6/cloudpickle-3.1.2-py3-none-any.whl', 'size': 22228}, {'filename': 'farama_notifications-0.0.6-py3-none-any.whl', 'sha256': 'f84839188efa1ce5bb361c2a84881b2dc2c0d0d7fb661ff00421820170930935', 'url': 'https://files.pythonhosted.org/packages/7c/f0/21f81892e4ed10f4ec3ef2e7cf8635fb76e7c0907c55d0da66be50094760/farama_notifications-0.0.6-py3-none-any.whl', 'size': 2897}, {'filename': 'gymnasium-1.4.0-py3-none-any.whl', 'sha256': '1cb947c59e7c72d8eabb2c2274c00cd20948e69f8452a9ef4092223be24fdf0e', 'url': 'https://files.pythonhosted.org/packages/38/4e/6a51be94ae8e9dc8eaddd6ea74a6dde754448c4c746b51a232681f81e41c/gymnasium-1.4.0-py3-none-any.whl', 'size': 476306}, {'filename': 'minigrid-3.2.0-py3-none-any.whl', 'sha256': '9de2d46320357543e5f665ba0e8590f4d6ca3f4aa8c56562e7f1e506973a73f3', 'url': 'https://files.pythonhosted.org/packages/23/6a/be00070b8e155262cb01df2f42bf1b99016da53641b5a3ded79b976d778d/minigrid-3.2.0-py3-none-any.whl', 'size': 141349}, {'filename': 'pygame_ce-2.5.8-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl', 'sha256': '5bb966b610e161a8f6d908b4c62ef3a1f3e922bc7bed73bd70a3e15dc780b90e', 'url': 'https://files.pythonhosted.org/packages/27/4d/03fd52c7f958b8e929757a118cada9aee16ae9d4fd84f2682ee0cbd3941d/pygame_ce-2.5.8-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl', 'size': 12145623}, {'filename': 'typing_extensions-4.16.0-py3-none-any.whl', 'sha256': '481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8', 'url': 'https://files.pythonhosted.org/packages/49/d3/b8441a820a491ddfc024b0b0cf0393375b75ea13866d9c66727e54c2fc80/typing_extensions-4.16.0-py3-none-any.whl', 'size': 45571}]
OUTPUT = pathlib.Path.cwd()


def dump(path, obj):
    with pathlib.Path(path).open('x') as f:
        f.write(json.dumps(obj, indent=2, allow_nan=False)+'\n'); f.flush(); os.fsync(f.fileno())


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def get(url, dest, expected, size):
    started = time.perf_counter()
    with urllib.request.urlopen(url, timeout=60) as stream:
        data = stream.read(size+1)
    if len(data)!=size or hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError('fixed public download length/SHA mismatch')
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return {'file':dest.name, 'bytes':size, 'sha256':expected, 'wall_seconds':time.perf_counter()-started}


def main():
    beginning, cpu = time.perf_counter(), time.process_time()
    child0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    downloads, completed, download_failures = [], [], []
    scientific = None
    error = None
    execution_exit = None
    status = 'failed'
    with tempfile.TemporaryDirectory(prefix='hepta-public-babyai-train-') as td:
        root = pathlib.Path(td)
        work, deps = root/'experiment', root/'deps'
        work.mkdir()
        deps.mkdir()
        try:
            compressed = pathlib.Path(SOURCE_INPUT).read_bytes()
            if len(compressed)!=SOURCE_INPUT_BYTES or hashlib.sha256(compressed).hexdigest()!=SOURCE_INPUT_SHA:
                raise ValueError('frozen file input identity')
            raw = gzip.decompress(compressed)
            if hashlib.sha256(raw).hexdigest()!=BUNDLE_SHA:
                raise ValueError('embedded source bundle identity')
            for name, text in json.loads(raw).items():
                dest = (work/name).resolve()
                if not dest.is_relative_to(work):
                    raise ValueError('embedded source path escape')
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(text)
            for name in ('PROTOCOL.json','SEEDS.json','RUN.json'):
                shutil.copyfile(work/name, OUTPUT/name)
                completed.append(name)
            (OUTPUT/'SOURCES.json.gz').write_bytes(compressed)
            completed.append('SOURCES.json.gz')
            run = json.loads((work/'RUN.json').read_text())
            if run != {'mode':'train','information':'original101','method':ARM_METHOD}:
                raise ValueError('independent family identity')
            if platform.system()!='Linux':
                raise RuntimeError('Linux ru_maxrss KiB measurement required')
            if sys.version_info[:2]!=(3,13):
                raise RuntimeError('fixed environment wheels require Python 3.13')
            if importlib.util.find_spec('torch') is None:
                raise RuntimeError('Colab CPU image has no PyTorch; no model steps or development/test episodes executed')
            requests = [(a['url'],work/'public'/a['path'],a['sha256'],a['bytes']) for a in ASSETS]
            requests += [(w['url'],root/'wheels'/w['filename'],w['sha256'],w['size']) for w in WHEELS]
            if sum(v[3] for v in requests)>33554432:
                raise ValueError('fixed public download cap exceeded')
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                pending = {pool.submit(get,*args):args for args in requests}
                for future in concurrent.futures.as_completed(pending):
                    args = pending[future]
                    try:
                        downloads.append(future.result())
                    except Exception as exc:
                        download_failures.append({'file':args[1].name,'expected_bytes':args[3],'expected_sha256':args[2],'exception_type':type(exc).__name__,'partial_received_bytes':None})
            downloads.sort(key=lambda item:(item['file'],item['sha256']))
            dump(OUTPUT/'DOWNLOAD_ATTEMPTS.json',{'completed':downloads,'failed':download_failures,'request_count':len(requests),'verified_complete_bytes':sum(item['bytes'] for item in downloads),'failed_partial_network_bytes':None if download_failures else 0})
            completed.append('DOWNLOAD_ATTEMPTS.json')
            if download_failures:
                raise ValueError('one or more fixed public downloads failed; complete and failed prefixes preserved')
            install_start = time.perf_counter()
            completed.append('DEPENDENCY_INSTALL.log')
            with (OUTPUT/'DEPENDENCY_INSTALL.log').open('w') as log:
                installed = subprocess.run([sys.executable,'-m','pip','install','--no-index','--no-deps',
                                            '--target',str(deps),*[str(root/'wheels'/w['filename']) for w in WHEELS]],
                                           stdout=log,stderr=subprocess.STDOUT,timeout=120,check=False)
            if installed.returncode:
                raise RuntimeError('fixed environment dependency install failed')
            install_seconds = time.perf_counter()-install_start
            env = {**os.environ,'PYTHONPATH':str(deps),'PYTHONDONTWRITEBYTECODE':'1'}
            inventory_start = time.perf_counter()
            completed += ['RUNTIME_INVENTORY.stdout','RUNTIME_INVENTORY.stderr']
            with (OUTPUT/'RUNTIME_INVENTORY.stdout').open('w') as invout, (OUTPUT/'RUNTIME_INVENTORY.stderr').open('w') as inverr:
                inventory = subprocess.run([sys.executable,'-c',RUNTIME_INVENTORY_SOURCE,str(OUTPUT/'RUNTIME_IDENTITY.json')],env=env,stdout=invout,stderr=inverr,timeout=min(90,max(1,1160-int(time.perf_counter()-beginning))))
            if inventory.returncode!=0:
                raise ValueError('zero-forward runtime identity inventory failed')
            inventory_seconds = time.perf_counter()-inventory_start
            completed.append('RUNTIME_IDENTITY.json')
            runtime_bytes=(OUTPUT/'RUNTIME_IDENTITY.json').read_bytes()
            anchor=pathlib.Path(RUNTIME_ANCHOR)
            if ARM_INDEX==0:
                with anchor.open('xb') as f:
                    f.write(runtime_bytes);f.flush();os.fsync(f.fileno())
            elif anchor.read_bytes()!=runtime_bytes:
                raise ValueError('second family runtime identity differs from first pre-forward seal')
            dump(OUTPUT/'PRE_MODEL_SEAL.json',{'schema':'hepta.babyai.colab.pre-model-seal.v1','task':REQUEST_ID,'arm':ARM_METHOD,'source_sha256':sha(__file__),'source_bundle_sha256':BUNDLE_SHA,'source_file_sha256':SOURCE_INPUT_SHA,'runtime_identity_sha256':hashlib.sha256(runtime_bytes).hexdigest(),'protocol_sha256':sha(work/'PROTOCOL.json'),'seeds_sha256':sha(work/'SEEDS.json'),'run_sha256':sha(work/'RUN.json'),'all_public_inputs_downloaded_and_verified':downloads,'new_optimizer_steps':0,'new_model_forward_calls':0,'final_worlds':0})
            completed.append('PRE_MODEL_SEAL.json')
            with (OUTPUT/'SCIENCE_STDOUT.log').open('w') as stdout, (OUTPUT/'SCIENCE_STDERR.log').open('w') as stderr:
                proc = subprocess.Popen([sys.executable,str(work/'train_science.py'),'--root',str(work)],
                                        env=env,stdout=stdout,stderr=stderr,start_new_session=True)
                try:
                    execution_exit = proc.wait(timeout=max(1,1160-int(time.perf_counter()-beginning)))
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait()
                    execution_exit = -9
                    error = 'fixed cooperative whole-job wall cap'
            completed += ['SCIENCE_STDOUT.log','SCIENCE_STDERR.log']
            if (work/'output').is_dir():
                for p in sorted((work/'output').rglob('*')):
                    if p.is_file() and '__pycache__' not in p.parts:
                        relative = p.relative_to(work/'output')
                        dest = OUTPUT/'science'/relative
                        dest.parent.mkdir(parents=True,exist_ok=True)
                        shutil.copyfile(p,dest)
                        completed.append('science/'+relative.as_posix())
            mode = json.loads((work/'RUN.json').read_text())['mode']
            result_name = {'train':'SELECTION.json','final_test':'FINAL_TEST_CHUNK.json'}[mode]
            if (work/'output'/result_name).is_file():
                scientific = json.loads((work/'output'/result_name).read_text())
            if scientific and scientific.get('status')=='complete':
                if scientific['method']!=ARM_METHOD or scientific['information']!='original101' or scientific['new_optimizer_steps']!=EXPECTED_STEPS or len(scientific['candidates'])!=8 or scientific['final_test_episodes_read']!=0:
                    raise ValueError('completed independent family contract')
            status = 'scientific_work_complete' if execution_exit==0 and scientific and scientific['status']=='complete' else 'scientific_work_incomplete'
        except Exception as exc:
            error = {'type':type(exc).__name__,'message':str(exc)[:500]}
        for observed in ('DEPENDENCY_INSTALL.log','RUNTIME_INVENTORY.stdout','RUNTIME_INVENTORY.stderr','RUNTIME_IDENTITY.json','PRE_MODEL_SEAL.json','SCIENCE_STDOUT.log','SCIENCE_STDERR.log','DOWNLOAD_ATTEMPTS.json'):
            if (OUTPUT/observed).is_file() and observed not in completed:
                completed.append(observed)
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt = {'schema':'hepta-public-babyai-training-cloud-v1','request_id':REQUEST_ID,
                   'independent_reproduction':True,'original_unknown_request_not_retried':True,'method':ARM_METHOD,
                   'runtime_inventory_seconds':locals().get('inventory_seconds'),
                   'runtime_identity_sha256':sha(OUTPUT/'RUNTIME_IDENTITY.json') if (OUTPUT/'RUNTIME_IDENTITY.json').is_file() else None,
                   'status':status,'error':error,'execution_exit_code':execution_exit,
                   'source_sha256':sha(__file__),'source_bundle_sha256':BUNDLE_SHA,
                   'protocol_sha256':sha(OUTPUT/'PROTOCOL.json') if (OUTPUT/'PROTOCOL.json').exists() else None,
                   'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   'python':sys.version,'platform':platform.platform(),'public_downloads':downloads,
                   'cost':{'wall_seconds_before_receipt':time.perf_counter()-beginning,
                           'parent_CPU_seconds':time.process_time()-cpu,
                           'descendants_CPU_seconds':child.ru_utime+child.ru_stime-child0.ru_utime-child0.ru_stime,
                           'parent_max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                           'largest_descendant_rss_kib':child.ru_maxrss,'public_download_bytes':sum(a['bytes'] for a in downloads),
                           'public_download_bytes_scope':'SHA-verified complete downloads only; failed partial bytes unknown.',
                           'failed_download_count':len(download_failures),'failed_download_partial_bytes':None if download_failures else 0,
                           'dependency_install_seconds':locals().get('install_seconds'),
                           'new_optimizer_steps':scientific['new_optimizer_steps'] if scientific else None,
                           'final_test_episodes_read':scientific.get('final_test_episodes_read',0) if scientific else None,
                           'GPU_seconds':0,'new_LLM_calls':0,'private_input_bytes':0,
                           'original_author_LLM_prior_cost':None,'billed_amount':None,
                           'scope':'From main entry to receipt; child setup/inventory/science prefixes included. Initial interpreter/stdlib imports, final manifest serialization and package stage are outside this interval. Package stage separately measured; provider complete timing/billing and unfinished optimizer step counters remain separate or unknown.'},
                   'limitations':['Development only; no final-test effects may be inferred.',
                                  'Original101 and explicit-rule distillation have different information budgets.',
                                  'A missing or incomplete grid is not a trained candidate selection.']}
        dump(OUTPUT/'CLOUD_SCIENCE_RECEIPT.json',receipt)
        completed.append('CLOUD_SCIENCE_RECEIPT.json')
        manifest = {'schema':'hepta-artifact-manifest-v1','request_id':REQUEST_ID,'files':[]}
        for name in sorted(set(completed)):
            p = OUTPUT/name
            manifest['files'].append({'path':name,'bytes':p.stat().st_size,'sha256':sha(p)})
        dump(OUTPUT/'MANIFEST.json',manifest)
        print(json.dumps({'request_id':REQUEST_ID,'status':status,'files':len(manifest['files'])}),flush=True)



def package_evidence():
    import zipfile
    started, cpu = time.perf_counter(), time.process_time()
    manifest_path = OUTPUT/'MANIFEST.json'
    manifest = json.loads(manifest_path.read_bytes())
    rows = list(manifest['files']) + [{'path':'MANIFEST.json','bytes':manifest_path.stat().st_size,'sha256':sha(manifest_path)}]
    rows.append({'path':'FROZEN_DRIVER.py','bytes':pathlib.Path(__file__).stat().st_size,'sha256':sha(__file__)})
    entries = {}
    for row in rows:
        name = row['path']
        if name in entries or pathlib.Path(name).is_absolute() or '..' in pathlib.Path(name).parts:
            raise ValueError('unsafe or duplicate evidence member')
        path = pathlib.Path(__file__) if name == 'FROZEN_DRIVER.py' else OUTPUT/name
        raw = path.read_bytes()
        if len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:
            raise ValueError('evidence changed before packaging')
        entries[name] = raw
    if sum(map(len,entries.values())) > 67108864:
        raise ValueError('uncompressed evidence cap')
    target = OUTPUT/ARTIFACT_NAME
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,raw in sorted(entries.items()):
            z=zipfile.ZipInfo(name,date_time=(2026,12,2,0,0,0))
            z.compress_type=zipfile.ZIP_DEFLATED
            z.external_attr=0o100600<<16
            archive.writestr(z,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    if target.stat().st_size>33554432:
        raise ValueError('compressed evidence cap')
    with zipfile.ZipFile(target) as archive:
        if sorted(archive.namelist()) != sorted(entries) or archive.testzip() is not None:
            raise ValueError('evidence archive integrity')
        for name,raw in entries.items():
            if archive.read(name)!=raw:
                raise ValueError('evidence archive readback')
    cost={'schema':'hepta.babyai.colab.package.v1','artifact':ARTIFACT_NAME,'bytes':target.stat().st_size,'sha256':sha(target),'members':len(entries),'all_members_byte_readback':True,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-started,'new_model_forward_calls':0,'new_optimizer_steps':0,'parent_max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    observed_parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    observed_descendant_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    observed_peak_bytes=1024*max(observed_parent_kib,observed_descendant_kib)
    memory_acceptance={'kind':'posthoc per-process observed-RSS acceptance ceiling','measurement_point':'after complete ZIP byte/CRC readback; before small final receipt serialization','linux_ru_maxrss_unit':'KiB','parent_peak_kib':observed_parent_kib,'largest_descendant_peak_kib':observed_descendant_kib,'maximum_process_peak_bytes':observed_peak_bytes,'ceiling_bytes':8589934592,'passed':observed_peak_bytes<=8589934592,'hard_cgroup_limit':False,'aggregate_simultaneous_process_RSS_bound':False}
    cost['observed_RSS_acceptance']=memory_acceptance
    dump(OUTPUT/'PACK_RECEIPT.json',cost)
    print(json.dumps({'pack':cost}),flush=True)
    scientific_status=json.loads((OUTPUT/'CLOUD_SCIENCE_RECEIPT.json').read_bytes())['status']
    return scientific_status if memory_acceptance['passed'] else 'OBSERVED_RSS_ACCEPTANCE_REJECTED'

if __name__=='__main__':
    main()
    final_status=package_evidence()
    raise SystemExit(0 if final_status=='scientific_work_complete' else 2)

