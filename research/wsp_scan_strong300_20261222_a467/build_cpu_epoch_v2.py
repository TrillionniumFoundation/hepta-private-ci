from pathlib import Path
import ast,hashlib,json
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'wsp_scan_strong_r2_20261222_a467'
ASSET='/home/qian-qi/wsp_scan_strong_cpu_r2_20261222_a467/assets_stage_v1'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
support=(OLD/'cloud_support.py').read_text();worker=(OLD/'cloud_worker.py').read_text()
assert pin(support.encode())['sha256']=='d7fff88d7ba621be16f729612cd9549b42ad549de478f4312cbf928824cbcb83'
assert pin(worker.encode())['sha256']=='7c725bbabbad6f37404bf2dfab1a4c55b566e7586f42af56ee2a7ff9ebe4c0c8'
fn=next(n for n in ast.parse(support).body if isinstance(n,ast.FunctionDef) and n.name=='source_tree')
new_source='''def source_tree():
    import shutil
    asset = Path(ASSET_ROOT)
    prepared_raw = (asset / "ASSET_RESULT.json").read_bytes()
    if hashlib.sha256(prepared_raw).hexdigest() != "a08158d020642185f186b081291a4a195f4a9a10187d7621700cc44aee256a6a":
        raise ValueError("fixed asset preparation identity")
    prepared = json.loads(prepared_raw)
    if not prepared["completed"] or prepared["git_blobs"] != 558:
        raise ValueError("incomplete public assets")
    for name, identity in prepared["files"].items():
        if pin((asset / "assets" / name).read_bytes()) != identity:
            raise ValueError("pinned asset changed: " + name)
    target = WORK / "source"
    shutil.copytree(asset / "assets/source", target)
    shutil.copytree(asset / "assets/downloads", WORK / "downloads")
    save("SOURCE_IDENTITY.json", {"commit": FROZEN["source_commit"],
         "verified_git_blobs": prepared["git_blobs"], "asset_preparation": pin(prepared_raw),
         "private_copy": True, "network_calls": 0})
    sys.path.insert(0, str(target))
    return target
'''
lines=support.splitlines(True);support=''.join(lines[:fn.lineno-1])+new_source+''.join(lines[fn.end_lineno:])
support=support.replace('WORK = Path.cwd() / "scan_r2_work"','WORK = Path.cwd() / "scan_r2_cpu_work"')
support=support.replace('START = time.monotonic()','resource.setrlimit(resource.RLIMIT_CPU, (900, 901))\nresource.setrlimit(resource.RLIMIT_AS, (3*1024**3, 3*1024**3))\nresource.setrlimit(resource.RLIMIT_FSIZE, (64*1024**2, 64*1024**2))\nSTART = time.monotonic()',1)
old='    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):\n        raise RuntimeError("requested Colab T4 is absent")'
assert worker.count(old)==1
worker=worker.replace(old,'    if torch.__version__ != "2.15.0+cpu" or torch.cuda.is_available():\n        raise RuntimeError("pinned official CPU Torch 2.15 absent")\n    torch.set_flush_denormal(True)\n    numeric_mode = [True]')
worker=worker.replace('"cuda"','"cpu"')
assert worker.count('        torch.cuda.synchronize()\n')==3
worker=worker.replace('        torch.cuda.synchronize()\n','')
worker=worker.replace('    torch.cuda.reset_peak_memory_stats()\n','')
worker=worker.replace('"peak_cuda_bytes": torch.cuda.max_memory_allocated()','"peak_cuda_bytes": None')
assert worker.count('        out = raw_forward(params, x)')==1
worker=worker.replace('        out = raw_forward(params, x)','        torch.set_flush_denormal(False)\n        try:\n            out = raw_forward(params, x)\n        finally:\n            torch.set_flush_denormal(numeric_mode[0])')
worker=worker.replace('    training_seconds = time.monotonic() - training_start','    training_seconds = time.monotonic() - training_start\n    numeric_mode[0] = False\n    torch.set_flush_denormal(False)')
old='    hf_files(["weights/instances/ncc5c260f/"], downloads / "hf")\n';assert worker.count(old)==1;worker=worker.replace(old,'')
old='    checked_files({p: SCAN_RAW_URL.format(commit=S.SCAN_COMMIT,path=p) for p in S.RAW_SHA256},\n                  S.RAW_SHA256, downloads / "scan")\n'
old=old.replace('S.SCAN_COMMIT,path','S.SCAN_COMMIT, path')
assert worker.count(old)==1;worker=worker.replace(old,'')
assert 'torch.cuda.synchronize' not in worker and 'torch.cuda.reset' not in worker
support=support.replace('def budget():', '_LAST_SPACE_CHECK = 0.0\n\ndef budget():\n    global _LAST_SPACE_CHECK\n    now = time.monotonic()\n    if now - _LAST_SPACE_CHECK >= 2:\n        used = sum(p.stat().st_size for p in WORK.rglob("*") if p.is_file())\n        if used > FROZEN["work_directory_bytes_limit"]:\n            raise RuntimeError("periodic worker directory byte budget")\n        _LAST_SPACE_CHECK = now')
out=HERE/'cpu_epoch_v2';out.mkdir(exist_ok=False);(out/'drivers').mkdir()
records=[]
for path in sorted((OLD/'frozen').glob('*.py')):
 tree=ast.parse(path.read_text());constants={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body[:3]}
 f=constants['FROZEN']
 if f['method']=='rulegen_grad_full':continue
 original=dict(f)
 f.update(schema='hepta.scan.original-grid-cpu-resource-epoch.v1',provider='hepta-runtime',account=None,accelerator='cpu',profile='rog-cpu1-groupmemory2g-original300-v2',compute_wall_seconds=1200,controller_timeout_seconds=1230,request_id='wsp-scan-cpu-r2-a467-'+path.stem,original_cloud_request_id=original['request_id'],original_source_driver_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),original_cloud_protocol=original,numeric_profile={'torch':'2.15.0+cpu','numpy':'2.3.5','threads':1,'training_flush_denormal':True,'numpy_forward_flush_denormal':False,'post_training_flush_denormal':False,'qualification_source_sha256':'d9f8a8d1d01fa5d5e754b9215bcff4c3558025317dbe1de37155d7403441ff3a','qualification_job':'1a29cfba05c-d253-90f9'},resource_scope='independent CPU epoch; not original unknown cloud execution; no equal-hardware speed claim')
 source='\n'.join(k+' = '+repr(v) for k,v in constants.items())+'\nASSET_ROOT = '+repr(ASSET)+'\n'+support+'\n'+worker
 compile(source,str(path),'exec')
 target=out/'drivers'/path.name;target.write_text(source)
 records.append({'id':path.stem,'driver':str(target.relative_to(out)),**pin(source.encode()),'method':f['method'],'lr':f['lr'],'fit_rows':f['fit_rows'],'permitted_coordinates':f['permitted_coordinates'],'checkpoints':f['checkpoints'],'budget_CPU_seconds':900,'budget_wall_seconds':1200})
assert len(records)==10 and all(x['fit_rows']==65 for x in records)
protocol={'schema':'hepta.scan.cpu-resource-epoch.v1','trajectories':records,'optimizer_updates':3000,'check_queries':40,'rulegen_2065_rows':'separate preferred Colab GPU epoch, unchanged 2 learning rates x 300 updates','parallelism':2,'group_CPU_percent':200,'group_memory_bytes':2*1024**3,'epoch_wall_seconds':6600,'total_child_CPU_upper_seconds':9010,'per_worker_artifact_bytes':32*1024**2,'per_worker_work_bytes':1024**3,'selector':'original 8 queries per family; unchanged base included; no historical-test selection','historical_test':'previously exposed 3568 rows; not fresh holdout','qualification':'completed original 65-row numerical parity and flush comparison, no optimizer updates','failure':'keep originals and partial checkpoints; no automatic replay; every child starts once','scientific_grid_unchanged':True,'parent_sha256':constants['FROZEN']['parent_sha256'],'source_commit':constants['FROZEN']['source_commit'],'cpu_support':pin(support.encode()),'cpu_worker':pin(worker.encode())}
(out/'cpu_support.py').write_text(support);(out/'cpu_worker.py').write_text(worker)
(out/'PROTOCOL.json').write_text(json.dumps(protocol,sort_keys=True,indent=2)+'\n')
print(json.dumps({'trajectories':records,'protocol':pin((out/'PROTOCOL.json').read_bytes())},sort_keys=True))
