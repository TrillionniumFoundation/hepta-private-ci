"""Bounded single-row qualification wrapper; one frozen public file asset, no training."""
import concurrent.futures
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

sys.dont_write_bytecode = True
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "4"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
os.environ["SDL_VIDEODRIVER"] = "dummy"
REQUEST_ID = "wsp3fa-babyai-single-row-qualification-20261202-v1"
ARTIFACT_NAME = "QUALIFICATION_EVIDENCE.zip"
INPUT_CHUNKS = [{'index': 0, 'bytes': 1048576, 'sha256': '22fecb14ac4895fc7eebba000818f07ab229c4d537546aec40e73b4f845dbca9', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_00.bin'}, {'index': 1, 'bytes': 1048576, 'sha256': '4feb7c884051bb9f7712e1a9a0084e72a827dc26ffa11000b10083267a8fdba3', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_01.bin'}, {'index': 2, 'bytes': 1048576, 'sha256': '69d0bb3d6244b0ee202d8f2269a575e02f2663e1992f06b791ea23a1fdac8765', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_02.bin'}, {'index': 3, 'bytes': 1048576, 'sha256': 'af07da4c26d4dcff02dc77488dcdbb669c0ca2a7693fa94bcfd4a41c93fd1c90', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_03.bin'}, {'index': 4, 'bytes': 1048576, 'sha256': 'b41781705b11d9867ed1ddf1a1fc73f3e161840348200b4f01b5c2f1e9398683', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_04.bin'}, {'index': 5, 'bytes': 1048576, 'sha256': '11443b58cf374cc308b483363822a328e4d37937be49f643be7af69c1fcf7ae6', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_05.bin'}, {'index': 6, 'bytes': 1048576, 'sha256': '0d3a593993f17ea1277a469421b82815d6045844176a4cb368a13dc0438de0a6', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_06.bin'}, {'index': 7, 'bytes': 1048576, 'sha256': 'cb02f05719f734ead098bb3bc360e6088cefea0f2f13a53ce95ceba81f72a6ba', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_07.bin'}, {'index': 8, 'bytes': 1048576, 'sha256': '3424371f291b23818bd79232a3d2fd553e737f517d1aff64ff604e44f5c2754d', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_08.bin'}, {'index': 9, 'bytes': 1048576, 'sha256': '4ff9335ca792b4a62ccad23d7e0cd6c693b4cc03ca3527a842a3890f0277d0c4', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_09.bin'}, {'index': 10, 'bytes': 1048576, 'sha256': '04a8596dc3d8f96d7ec55db0b2eda80d625dae6f75659459aae9ed500a0a663d', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_10.bin'}, {'index': 11, 'bytes': 1048576, 'sha256': '33fa4b934354611453a19a768e1220917ce236ec11b96f3ae8ade3b2368a4234', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_11.bin'}, {'index': 12, 'bytes': 1048576, 'sha256': '25b5600393c68f68c6881e141373506fa5c1df4454bbc3710f6a5e82ed402b44', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_12.bin'}, {'index': 13, 'bytes': 1048576, 'sha256': '096275067a36f0f9861e447865c2392138e7318b97c09e3e29c2a8bb8dd03677', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_13.bin'}, {'index': 14, 'bytes': 1048576, 'sha256': '60131812cd3d33f488d0f58eb67f41f6b3fd9272bc5c33f1f7dffdad8d549c93', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_14.bin'}, {'index': 15, 'bytes': 1048576, 'sha256': '1f2fa4d984def1a95c1598c5270a84bbbff95c50ad1a6f582bb9a3794e526b6d', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_15.bin'}, {'index': 16, 'bytes': 1048576, 'sha256': 'd11ab810d70505a9bf26a4441c4109a0f612d918b5c5e4bbb685064fd60fea2d', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_16.bin'}, {'index': 17, 'bytes': 1048576, 'sha256': '681e7ebb3cdb8e1c90c930f04c5169a171817dd5f5e7501e23e0435b533802f6', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_17.bin'}, {'index': 18, 'bytes': 1048576, 'sha256': '3ac45ab4da4859e5658aea161fd0fb316fcefdf73e345f622521a41975ba5a1a', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_18.bin'}, {'index': 19, 'bytes': 1048576, 'sha256': '0e71a3a70e448251830da52f8aad4bad87a5cf54b4886162bd5d7553cd9ec94a', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_19.bin'}, {'index': 20, 'bytes': 1048576, 'sha256': 'd4c902b7f9974fb01f01c8a07c8f72f4a504c1bdb9f647fe01e7982e5d8561f2', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_20.bin'}, {'index': 21, 'bytes': 1048576, 'sha256': 'cbaccdce81606f58bb7462dd4cd6b9f4ca1a789875343f03651d0ad18ec542b3', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_21.bin'}, {'index': 22, 'bytes': 1048576, 'sha256': 'f4b1ef8593ef7a8338445a345976c988caf33ec79d1ce6d7832d633fd10858f2', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_22.bin'}, {'index': 23, 'bytes': 1048576, 'sha256': 'b635bbc85b38a4b33e010e73561402bd9c9406c6ce7e89eaad9fb732455f64d9', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_23.bin'}, {'index': 24, 'bytes': 818728, 'sha256': 'e02f7f5b94399f935425f1b1657efd05ac85053d3478b6755844bd6c480e97d0', 'remote_path': '/content/hepta_wsp3fa_single_row_qualification_20261202_v1__transport_v2_part_24.bin'}]
INPUT_BYTES = 25984552
INPUT_SHA256 = "fb3135de0f2b8c22fd7899f530d6826b8cd4941100f2575165c2bb6a894328f2"
INPUT_MANIFEST_SHA256 = "7ac0b2442cb2d72a699f32a5f38130af4782c46dd9f454e747a9f52a73952cbe"
RUNTIME_ANCHOR = "/content/hepta_wsp3fa_single_row_qualification_20261202_v1__runtime_identity.json"
RUNTIME_INVENTORY_SOURCE = "import hashlib,importlib,json,os,platform,sys\nfrom pathlib import Path\nimport numpy as np\nimport torch\nimport gymnasium,minigrid,threadpoolctl\nprint(json.dumps({'phase':'pre_assert_import_metadata','numpy':np.__version__,'torch':torch.__version__,'gymnasium':gymnasium.__version__,'minigrid':minigrid.__version__,'numpy_origin':np.__file__,'gymnasium_origin':gymnasium.__file__,'minigrid_origin':minigrid.__file__,'new_model_forward_calls':0,'new_optimizer_steps':0},sort_keys=True),flush=True)\nthreadpoolctl.threadpool_limits(4)\ntorch.set_num_threads(1);torch.set_num_interop_threads(1)\ntorch.use_deterministic_algorithms(True);torch.backends.mkldnn.enabled=False\nassert np.__version__=='2.4.6' and gymnasium.__version__=='1.4.0' and minigrid.__version__=='3.2.0'\nassert torch.get_num_threads()==torch.get_num_interop_threads()==1\npools=threadpoolctl.threadpool_info()\nassert all(p['num_threads']==4 for p in pools if p['user_api']=='blas')\ndef file_hash(p):\n h=hashlib.sha256()\n with open(p,'rb') as f:\n  for b in iter(lambda:f.read(1048576),b''):h.update(b)\n return {'bytes':Path(p).stat().st_size,'sha256':h.hexdigest()}\nfiles={}\nfor label,path in [('python',sys.executable),('torch_C',torch._C.__file__),('libtorch_cpu',Path(torch.__file__).parent/'lib/libtorch_cpu.so'),('numpy_core',importlib.import_module('numpy._core._multiarray_umath').__file__)]:\n files[label]=file_hash(path)\nfiles['numpy_module']=file_hash(np.__file__)\nassert files['numpy_module']=={'bytes':26277,'sha256':'92a46f791e453926d3292af2582b89995a289475f0eaaea71a949823200b838a'}\nassert files['numpy_core']=={'bytes':10452641,'sha256':'d527de761a83209d571d666d215696d9c9540acc5c4e96753b1dca59694516fa'}\nfor i,p in enumerate(pools):files['pool_'+str(i)+'_'+p['prefix']]=file_hash(p['filepath'])\ncpu={}\nfor line in Path('/proc/cpuinfo').read_text().splitlines():\n if ':' in line:\n  k,v=line.split(':',1)\n  if k.strip() in ('model name','flags','vendor_id') and k.strip() not in cpu:cpu[k.strip()]=v.strip()\nobj={'schema':'hepta.babyai.colab.runtime-identity.v1','python':sys.version,'python_major_minor':list(sys.version_info[:2]),'numpy':np.__version__,'torch':torch.__version__,'gymnasium':gymnasium.__version__,'minigrid':minigrid.__version__,'threadpoolctl':threadpoolctl.__version__,'torch_threads':1,'torch_interop_threads':1,'blas_threads':4,'mkldnn':False,'deterministic_algorithms':True,'platform_system':platform.system(),'machine':platform.machine(),'cpu':cpu,'torch_config':torch.__config__.show(),'threadpools':[{k:v for k,v in p.items() if k!='filepath'} for p in pools],'native_files':files,'new_model_forward_calls':0,'new_optimizer_steps':0}\nb=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\\n').encode()\np=Path(sys.argv[1])\nwith p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())\nprint(json.dumps({'runtime_identity_bytes':len(b),'runtime_identity_sha256':hashlib.sha256(b).hexdigest(),'new_model_forward_calls':0,'new_optimizer_steps':0}))\n"
WHEELS = [{'filename': 'cloudpickle-3.1.2-py3-none-any.whl', 'sha256': '9acb47f6afd73f60dc1df93bb801b472f05ff42fa6c84167d25cb206be1fbf4a', 'url': 'https://files.pythonhosted.org/packages/88/39/799be3f2f0f38cc727ee3b4f1445fe6d5e4133064ec2e4115069418a5bb6/cloudpickle-3.1.2-py3-none-any.whl', 'size': 22228}, {'filename': 'farama_notifications-0.0.6-py3-none-any.whl', 'sha256': 'f84839188efa1ce5bb361c2a84881b2dc2c0d0d7fb661ff00421820170930935', 'url': 'https://files.pythonhosted.org/packages/7c/f0/21f81892e4ed10f4ec3ef2e7cf8635fb76e7c0907c55d0da66be50094760/farama_notifications-0.0.6-py3-none-any.whl', 'size': 2897}, {'filename': 'gymnasium-1.4.0-py3-none-any.whl', 'sha256': '1cb947c59e7c72d8eabb2c2274c00cd20948e69f8452a9ef4092223be24fdf0e', 'url': 'https://files.pythonhosted.org/packages/38/4e/6a51be94ae8e9dc8eaddd6ea74a6dde754448c4c746b51a232681f81e41c/gymnasium-1.4.0-py3-none-any.whl', 'size': 476306}, {'filename': 'minigrid-3.2.0-py3-none-any.whl', 'sha256': '9de2d46320357543e5f665ba0e8590f4d6ca3f4aa8c56562e7f1e506973a73f3', 'url': 'https://files.pythonhosted.org/packages/23/6a/be00070b8e155262cb01df2f42bf1b99016da53641b5a3ded79b976d778d/minigrid-3.2.0-py3-none-any.whl', 'size': 141349}, {'filename': 'pygame_ce-2.5.8-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl', 'sha256': '5bb966b610e161a8f6d908b4c62ef3a1f3e922bc7bed73bd70a3e15dc780b90e', 'url': 'https://files.pythonhosted.org/packages/27/4d/03fd52c7f958b8e929757a118cada9aee16ae9d4fd84f2682ee0cbd3941d/pygame_ce-2.5.8-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl', 'size': 12145623}, {'filename': 'typing_extensions-4.16.0-py3-none-any.whl', 'sha256': '481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8', 'url': 'https://files.pythonhosted.org/packages/49/d3/b8441a820a491ddfc024b0b0cf0393375b75ea13866d9c66727e54c2fc80/typing_extensions-4.16.0-py3-none-any.whl', 'size': 45571}]
OUTPUT = Path.cwd()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    with Path(path).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def get(wheel, root):
    started = time.perf_counter()
    with urllib.request.urlopen(wheel["url"], timeout=60) as stream:
        data = stream.read(wheel["size"]+1)
    if len(data) != wheel["size"] or hashlib.sha256(data).hexdigest() != wheel["sha256"]:
        raise ValueError("fixed wheel download identity")
    path = root / wheel["filename"]
    with path.open("xb") as f:
        f.write(data)
    return {"filename": wheel["filename"], "bytes": len(data), "sha256": wheel["sha256"],
            "wall_seconds": time.perf_counter()-started}


def unpack(root):
    parts = []
    for index, item in enumerate(INPUT_CHUNKS):
        if item["index"] != index:
            raise ValueError("fixed input chunk order")
        part = Path(item["remote_path"]).read_bytes()
        if len(part) != item["bytes"] or hashlib.sha256(part).hexdigest() != item["sha256"]:
            raise ValueError("fixed input chunk length/hash")
        parts.append(part)
    raw = b"".join(parts)
    if len(raw) != INPUT_BYTES or hashlib.sha256(raw).hexdigest() != INPUT_SHA256 or len(raw) > 67108864:
        raise ValueError("frozen reassembled input asset length/hash/cap")
    with (OUTPUT / "FROZEN_INPUTS.zip").open("xb") as f:
        f.write(raw)
    import io
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or "INPUT_MANIFEST.json" not in names or z.testzip() is not None:
            raise ValueError("input archive integrity")
        manifest_raw = z.read("INPUT_MANIFEST.json")
        if hashlib.sha256(manifest_raw).hexdigest() != INPUT_MANIFEST_SHA256:
            raise ValueError("input manifest identity")
        manifest = json.loads(manifest_raw)
        if set(names) != set(manifest["files"]) | {"INPUT_MANIFEST.json"}:
            raise ValueError("input archive member set")
        if sum(i.file_size for i in z.infolist()) > 67108864:
            raise ValueError("decoded input cap")
        for name in names:
            if Path(name).is_absolute() or ".." in Path(name).parts or "\\" in name:
                raise ValueError("input member path")
            data = z.read(name)
            if name != "INPUT_MANIFEST.json":
                expected = manifest["files"][name]
                if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
                    raise ValueError("input member identity")
            dest = root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                f.write(data)
    return manifest


def main():
    beginning, cpu, mono = time.perf_counter(), time.process_time(), time.monotonic()
    child0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    completed, failed_downloads, downloads = [], [], []
    scientific = None
    error = None
    execution_exit = None
    status = "setup_incomplete"
    # 1080 s for all setup+qualification, leaving 80 s of the 1160 s
    # cooperative whole-job budget for copying, complete packaging and receipts.
    science_deadline = mono + 1080
    def remaining(cap):
        seconds = science_deadline-time.monotonic()
        if seconds <= 0:
            raise TimeoutError("qualification setup/science deadline")
        return min(cap, seconds)
    with tempfile.TemporaryDirectory(prefix="hepta-babyai-single-row-qual-") as temporary:
        root = Path(temporary)
        work, deps, wheels = root/"experiment", root/"deps", root/"wheels"
        work.mkdir()
        deps.mkdir()
        wheels.mkdir()
        try:
            manifest = unpack(work)
            completed.append("FROZEN_INPUTS.zip")
            for name in ("QUALIFICATION_PROTOCOL.json", "ENDPOINTS.json", "EXPECTED_RUNTIME.json",
                         "INPUT_MANIFEST.json", "SIX_SELECTION_LINEAGE.json"):
                shutil.copyfile(work/name, OUTPUT/name)
                completed.append(name)
            if platform.system() != "Linux" or sys.version_info[:2] != (3, 13):
                raise RuntimeError("fixed Linux Python3.13 environment contract")
            if importlib.util.find_spec("torch") is None:
                raise RuntimeError("existing PyTorch required; no automatic installation")
            if sum(w["size"] for w in WHEELS) > 33554432:
                raise RuntimeError("public download budget")
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                futures = {pool.submit(get, w, wheels): w for w in WHEELS}
                for future in concurrent.futures.as_completed(futures):
                    w = futures[future]
                    try:
                        downloads.append(future.result())
                    except Exception as exc:
                        failed_downloads.append({"filename": w["filename"], "expected_bytes": w["size"],
                                                 "expected_sha256": w["sha256"],
                                                 "exception_type": type(exc).__name__,
                                                 "partial_network_bytes": None})
            dump(OUTPUT/"DOWNLOAD_ATTEMPTS.json", {"completed": downloads, "failed": failed_downloads,
                 "request_count": len(WHEELS), "verified_complete_bytes": sum(w["bytes"] for w in downloads),
                 "failed_partial_network_bytes": None if failed_downloads else 0})
            completed.append("DOWNLOAD_ATTEMPTS.json")
            if failed_downloads:
                raise RuntimeError("pinned wheel download failed; no retry")
            install_start = time.perf_counter()
            with (OUTPUT/"DEPENDENCY_INSTALL.log").open("xb") as f:
                p = subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps",
                                    "--target", str(deps), *[str(wheels/w["filename"]) for w in WHEELS]],
                                   stdout=f, stderr=subprocess.STDOUT, timeout=remaining(120))
            if p.returncode != 0:
                raise RuntimeError("task-local pinned dependencies failed")
            install_seconds = time.perf_counter()-install_start
            env = {**os.environ, "PYTHONPATH": str(deps), "PYTHONDONTWRITEBYTECODE": "1"}
            inventory_start = time.perf_counter()
            with (OUTPUT/"RUNTIME_INVENTORY.stdout").open("xb") as out, (OUTPUT/"RUNTIME_INVENTORY.stderr").open("xb") as err:
                p = subprocess.run([sys.executable, "-c", RUNTIME_INVENTORY_SOURCE,
                                    str(OUTPUT/"RUNTIME_IDENTITY.json")], env=env,
                                   stdout=out, stderr=err, timeout=remaining(90))
            if p.returncode != 0:
                raise RuntimeError("zero-model runtime inventory failed")
            inventory_seconds = time.perf_counter()-inventory_start
            runtime_raw = (OUTPUT/"RUNTIME_IDENTITY.json").read_bytes()
            expected = json.loads((work/"EXPECTED_RUNTIME.json").read_bytes())
            actual = json.loads(runtime_raw)
            for key, value in expected["required_fields"].items():
                if actual[key] != value:
                    raise RuntimeError("fixed runtime field mismatch: "+key)
            for key, value in expected["native_files"].items():
                if actual["native_files"][key] != value:
                    raise RuntimeError("fixed native binary mismatch: "+key)
            if not set(expected["required_CPU_flags"]).issubset(set(actual["cpu"]["flags"].split())):
                raise RuntimeError("fixed CPU capability gate")
            with Path(RUNTIME_ANCHOR).open("xb") as f:
                f.write(runtime_raw)
                f.flush()
                os.fsync(f.fileno())
            dump(OUTPUT/"PRE_MODEL_SEAL.json", {
                "schema": "hepta.babyai.single-row.wrapper-pre-model.v1", "request_id": REQUEST_ID,
                "driver_sha256": sha(__file__), "input_sha256": INPUT_SHA256,
                "input_manifest_sha256": INPUT_MANIFEST_SHA256,
                "runtime_identity_sha256": hashlib.sha256(runtime_raw).hexdigest(),
                "fresh_independent_qualification_environment": True,
                "old_training_or_H_parity_inherited": False, "new_model_forward_calls": 0,
                "new_optimizer_steps": 0, "new_final_worlds": 0})
            with (OUTPUT/"SCIENCE_STDOUT.log").open("xb") as out, (OUTPUT/"SCIENCE_STDERR.log").open("xb") as err:
                child = subprocess.Popen([sys.executable, str(work/"qualifier.py"), "--root", str(work),
                    "--inventory", str(OUTPUT/"RUNTIME_IDENTITY.json"),
                    "--deadline-monotonic", str(science_deadline)], env=env,
                    stdout=out, stderr=err, start_new_session=True)
                try:
                    execution_exit = child.wait(timeout=max(0.001, science_deadline-time.monotonic()))
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
                    execution_exit = -9
                    error = {"type": "TimeoutExpired", "message": "fixed setup+qualification deadline",
                             "in_flight_forward_partial_cost": "May be incomplete; preserve counters and event prefix. Never infer zero from missing receipt."}
                finally:
                    if child.poll() is None:
                        os.killpg(child.pid, signal.SIGKILL)
                        child.wait()
            if (work/"output"/"RESULT.json").is_file():
                scientific = json.loads((work/"output"/"RESULT.json").read_bytes())
            status = "qualification_complete" if (execution_exit == 0 and scientific
                and scientific.get("status") == "complete" and scientific.get("all_15_labels_qualified") is True
                and scientific["training_steps"] == 0 and scientific["final_test_worlds"] == 0) else "qualification_incomplete"
        except BaseException as exc:
            error = {"type": type(exc).__name__, "message": str(exc)[:500]}
        finally:
            if (work/"output").is_dir():
                for p in sorted((work/"output").rglob("*")):
                    if p.is_file() and "__pycache__" not in p.parts:
                        relative = p.relative_to(work/"output")
                        dest = OUTPUT/"science"/relative
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(p, dest)
                        completed.append("science/"+relative.as_posix())
        for name in ("DEPENDENCY_INSTALL.log", "RUNTIME_INVENTORY.stdout", "RUNTIME_INVENTORY.stderr",
                     "RUNTIME_IDENTITY.json", "PRE_MODEL_SEAL.json", "SCIENCE_STDOUT.log",
                     "SCIENCE_STDERR.log", "DOWNLOAD_ATTEMPTS.json", "FROZEN_INPUTS.zip"):
            if (OUTPUT/name).is_file() and name not in completed:
                completed.append(name)
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt = {"schema": "hepta.babyai.single-row.cloud-receipt.v1", "request_id": REQUEST_ID,
            "status": status, "error": error, "execution_exit_code": execution_exit,
            "driver_sha256": sha(__file__), "input_sha256": INPUT_SHA256,
            "runtime_identity_sha256": sha(OUTPUT/"RUNTIME_IDENTITY.json") if (OUTPUT/"RUNTIME_IDENTITY.json").exists() else None,
            "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "progress": scientific.get("progress") if scientific else None,
            "cost": {"parent_CPU_seconds": time.process_time()-cpu,
                     "descendants_CPU_seconds": child.ru_utime+child.ru_stime-child0.ru_utime-child0.ru_stime,
                     "wall_seconds": time.perf_counter()-beginning,
                     "parent_max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                     "largest_descendant_rss_kib": child.ru_maxrss,
                     "public_download_bytes": sum(w["bytes"] for w in downloads),
                     "failed_partial_network_bytes": None if failed_downloads else 0,
                     "setup_install_wall_seconds": locals().get("install_seconds"),
                     "setup_inventory_wall_seconds": locals().get("inventory_seconds"),
                     "uploaded_input_bytes": INPUT_BYTES, "new_optimizer_steps": 0, "new_final_worlds": 0,
                     "GPU_seconds": 0, "new_LLM_calls": 0, "billed_amount": None,
                     "scope": "Main entry through receipt; setup/inventory/child science included. Initial stdlib/interpreter startup and subsequent packaging are separate; full native provider timing required."},
            "cooperative_whole_job_seconds": 1160, "setup_science_subdeadline_seconds": 1080,
            "automatic_retry": False, "qualification_results_never_used_for_weight_or_backend_choice": True}
        dump(OUTPUT/"CLOUD_RECEIPT.json", receipt)
        completed.append("CLOUD_RECEIPT.json")
        files = []
        for name in sorted(set(completed)):
            p = OUTPUT/name
            files.append({"path": name, "bytes": p.stat().st_size, "sha256": sha(p)})
        dump(OUTPUT/"MANIFEST.json", {"schema": "hepta-artifact-manifest-v1", "files": files})
    return status, mono


def package(status, mono):
    t, c = time.perf_counter(), time.process_time()
    manifest = json.loads((OUTPUT/"MANIFEST.json").read_bytes())
    rows = list(manifest["files"]) + [
        {"path": "MANIFEST.json", "bytes": (OUTPUT/"MANIFEST.json").stat().st_size, "sha256": sha(OUTPUT/"MANIFEST.json")},
        {"path": "FROZEN_DRIVER.py", "bytes": Path(__file__).stat().st_size, "sha256": sha(__file__)}]
    entries = {}
    for item in rows:
        name = item["path"]
        if name in entries or Path(name).is_absolute() or ".." in Path(name).parts:
            raise RuntimeError("archive member path")
        p = Path(__file__) if name == "FROZEN_DRIVER.py" else OUTPUT/name
        raw = p.read_bytes()
        if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise RuntimeError("artifact changed before packaging")
        entries[name] = raw
    if sum(map(len, entries.values())) > 100663296:
        raise RuntimeError("uncompressed evidence cap")
    target = OUTPUT/ARTIFACT_NAME
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, raw in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 2, 0, 0, 0))
            info.external_attr = 0o100600 << 16
            z.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    if target.stat().st_size > 67108864:
        raise RuntimeError("compressed evidence cap")
    with zipfile.ZipFile(target) as z:
        if set(z.namelist()) != set(entries) or z.testzip() is not None:
            raise RuntimeError("ZIP whole-set/CRC")
        for name, raw in entries.items():
            if z.read(name) != raw:
                raise RuntimeError("ZIP full byte readback")
    parent = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    descendant = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    rss = max(parent, descendant)*1024
    elapsed = time.monotonic()-mono
    accepted = rss <= 8589934592 and elapsed <= 1160
    dump(OUTPUT/"PACK_RECEIPT.json", {
        "schema": "hepta.babyai.single-row.package.v1", "artifact": ARTIFACT_NAME,
        "bytes": target.stat().st_size, "sha256": sha(target), "members": len(entries),
        "all_members_byte_and_CRC_readback": True, "CPU_seconds": time.process_time()-c,
        "wall_seconds": time.perf_counter()-t, "whole_job_elapsed_seconds": elapsed,
        "cooperative_whole_job_acceptance": elapsed <= 1160,
        "observed_RSS_acceptance": {"kind": "posthoc per-process observed-RSS ceiling",
            "parent_peak_kib": parent, "largest_descendant_peak_kib": descendant,
            "maximum_process_peak_bytes": rss, "ceiling_bytes": 8589934592,
            "passed": rss <= 8589934592, "hard_cgroup_limit": False,
            "aggregate_simultaneous_process_RSS_bound": False},
        "new_model_forward_calls": 0, "new_optimizer_steps": 0, "new_final_worlds": 0})
    print(json.dumps({"status": status, "package_accepted": accepted,
                      "archive_bytes": target.stat().st_size, "archive_sha256": sha(target)}), flush=True)
    return accepted and status == "qualification_complete"


if __name__ == "__main__":
    status, mono = main()
    raise SystemExit(0 if package(status, mono) else 2)
