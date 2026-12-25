"""Observed source/images, BLAS and floating controls. No model or RNG execution."""
from pathlib import Path
import ctypes
import json
import os
import resource
import stat
import struct
import sys
import time
import kernel_fd_inventory
from image_journal import observe_images
IMAGE_CONTRACT = kernel_fd_inventory.CONTRACT
from shared import need, pin, bounded_read

THREAD_KEYS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
               'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS')
PROFILE = {'CPU': (45, 46), 'AS': (1 << 30, 1 << 30), 'FSIZE': (4 << 20, 4 << 20),
           'NOFILE': (64, 64), 'CORE': (0, 0)}
PROCESS_PROFILE = {'name':'private-cpu-process-60-v1','wall_seconds':60,
    'cpu_soft_seconds':45,'cpu_hard_seconds':46,'address_space_bytes':1 << 30,
    'file_bytes':4 << 20,'nofile':64,'core_bytes':0,'nice':15,'affinity_count':1,
    'scope':'scientific-child-process','cgroup_enforced':False,
    'aggregate_memory_or_CPU_quota_claimed':False}


def process_identity():
    with open('/proc/self/stat', 'rb') as f:
        raw = f.read(8193)
    need(len(raw) <= 8192, 'bounded actual process identity')
    return {'pid': os.getpid(), 'start_ticks': int(raw.decode().rsplit(')', 1)[1].split()[19])}


def read_proc(path, maximum):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        chunks, total = [], 0
        while True:
            raw = os.read(fd, min(65536, maximum+1-total))
            if not raw: break
            total += len(raw); need(total <= maximum, 'bounded complete process metadata')
            chunks.append(raw)
        return b''.join(chunks)
    finally:
        os.close(fd)


def official(cfg, cloud_path):
    attestation = Path(os.environ['HEPTA_PRIVATE_INPUT_ATTESTATION']).resolve(strict=True)
    root = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT']).resolve(strict=True)
    work = attestation.parent
    need(work == Path.cwd().resolve() and attestation.name == 'hepta-input-attestation.json',
         'actual official child work and input receipt')
    cloud = bounded_read(cloud_path, 256 << 10)[0]
    resource_raw = bounded_read(work/'hepta-process-resources.json', 1 << 20)[0]
    input_raw = bounded_read(attestation, 1 << 20)[0]
    receipt, inputs = json.loads(resource_raw), json.loads(input_raw)
    need(receipt['schema'] == 'hepta-colab-private-process-resource-v1'
         and receipt['profile'] == PROCESS_PROFILE
         and receipt['pid'] == os.getpid() and receipt['source_imports_before_limits'] is False
         and receipt['code_sha256'] == pin(cloud)['sha256']
         and receipt['cgroup_enforced'] is False, 'actual source-bound official resources')
    for name, cap in PROFILE.items():
        actual = resource.getrlimit(getattr(resource, 'RLIMIT_'+name))
        need(list(actual) == receipt['actual_rlimits'][name]
             and all(0 <= value <= upper for value, upper in zip(actual, cap)), 'original '+name+' limit')
    need(len(os.sched_getaffinity(0)) == 1 and list(sorted(os.sched_getaffinity(0))) == receipt['affinity']
         and os.nice(0) >= 15 and os.nice(0) == receipt['nice'], 'same official affinity/nice')
    need(inputs['schema'] == 'hepta-colab-private-input-attestation-v1'
         and inputs['input_root'] == str(root)
         and inputs['all_file_bytes_verified_before_child'] is True
         and inputs['all_file_bytes_unchanged_after_child'] is None,
         'actual before-child phase, not invented after-child receipt')
    wanted = sorted((row for row in cfg['inputs'].values() if row['bytes'] > 0), key=lambda row: row['name'])
    need(sorted(inputs['files'], key=lambda row: row['name']) == wanted
         and inputs['total_bytes'] == sum(row['bytes'] for row in wanted)
         and inputs['router_binding']['task_id'] == cfg['key'], 'complete official fixed input identity')
    return {'input_root': root, 'work': work, 'attestation_path': attestation,
        'resource_path': work/'hepta-process-resources.json', 'cloud_pin': pin(cloud),
        'input_receipt_raw': input_raw, 'resource_receipt_raw': resource_raw,
        'input_receipt': inputs, 'resource_receipt': receipt}


def cpu_profile():
    affinity = sorted(os.sched_getaffinity(0))
    need(len(affinity) == 1, 'same one-CPU execution domain')
    raw = read_proc('/proc/cpuinfo', 2 << 20).decode('utf-8', 'strict')
    blocks = [{line.split(':', 1)[0].strip(): line.split(':', 1)[1].strip()
               for line in block.splitlines() if ':' in line} for block in raw.split('\n\n')]
    selected = [b for b in blocks if b.get('processor') == str(affinity[0])]
    need(len(selected) == 1, 'actual allowed logical processor metadata')
    keys = ('vendor_id', 'cpu family', 'model', 'model name', 'stepping', 'microcode', 'flags')
    need(all(key in selected[0] for key in keys), 'complete x86 numeric dispatch metadata')
    return {key: selected[0][key] for key in keys}


def observe(np, excluded_source_roots, outputs, phase, budget):
    from threadpoolctl import threadpool_info
    pools = threadpool_info()
    need(0 < len(pools) <= 8 and all(x.get('num_threads') == 1 for x in pools),
         'actual single-thread numerical providers')
    need(all(os.environ.get(k) == '1' for k in THREAD_KEYS), 'all fixed numerical thread variables')
    need(sys.byteorder == 'little' and np.dtype('<f8').itemsize == 8
         and struct.calcsize('P') == 8, 'observed original binary64 ABI')
    controls = numeric_environment()
    hardware = cpu_profile()
    original = observe_images(kernel_fd_inventory.inventory, excluded_source_roots, outputs, phase, budget)
    need(original['numpy_loaded'], 'actual NumPy images and modules recorded')
    providers = []
    for row in pools:
        path = str(Path(row['filepath']).resolve(strict=True))
        need(path in original['mapped_paths'], 'BLAS provider is an actually bound mapped image')
        providers.append({k: row.get(k) for k in
            ('user_api','internal_api','num_threads','version','architecture')} | {'path': path})
    contract = {'schema':'fresh64-kernel-fd-images-numeric-contract-v102-v1',
        'python_version': original['python_version'], 'executable': original['executable'],
        'files':original['files'], 'module_origins':original['module_origins'],
        'mapped_paths':original['mapped_paths'], 'numpy_version':np.__version__,
        'byteorder':sys.byteorder, 'pointer_bits':64, 'cpu':hardware,
        'thread_environment':{k:os.environ[k] for k in THREAD_KEYS},
        'providers':sorted(providers,key=lambda row:row['path']),
        'fenv_controls':{k:controls[k] for k in
            ('rounding','x87_control','mxcsr_control_without_status_flags')},
        'runtime_image_contract_id':IMAGE_CONTRACT,
        'actual_kernel_fd_device_inode_and_full_content_checked':True}
    return {'numerical_contract':contract,'kernel_fd_inventory':original,
            'floating_environment':controls,'process':process_identity(),
            'affinity':sorted(os.sched_getaffinity(0)),'nice':os.nice(0)}


# The numerical-environment function below is copied verbatim from the already
# fixed admitted_entry.py, and its AST/source identity is frozen separately.
def numeric_environment():
    need(sys.platform == "linux" and os.uname().machine == "x86_64", "fixed Linux x86_64 fenv layout")
    libc = ctypes.CDLL(None)
    getround, getenv = libc.fegetround, libc.fegetenv
    getround.argtypes, getround.restype = [], ctypes.c_int
    getenv.argtypes, getenv.restype = [ctypes.c_void_p], ctypes.c_int
    buf = ctypes.create_string_buffer(128)
    need(getenv(buf) == 0 and getround() == 0, "actual round-to-nearest fenv observations")
    raw = bytes(buf.raw[:32])
    x87 = struct.unpack_from("<H", raw)[0]
    mxcsr = struct.unpack_from("<I", raw, 28)[0]
    need(x87 & 0x0c00 == 0 and mxcsr & ((3 << 13) | (1 << 15) | (1 << 6)) == 0,
         "actual nearest/gradual-underflow controls")
    return {"fenv32_hex": raw.hex(), "rounding": 0, "x87_control": x87,
            "mxcsr_control_without_status_flags": mxcsr & ~63,
            "scope": "actual boundary observation, not whole-interval instrumentation"}
