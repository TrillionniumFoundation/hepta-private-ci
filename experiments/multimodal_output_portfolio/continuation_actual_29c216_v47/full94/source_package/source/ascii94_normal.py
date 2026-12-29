"""Construct exactly one full94 producer request; never launches a process."""
from pathlib import Path
import ascii94_contract as R


def request(root, source_sha, binding_descriptor, binding):
    root = Path(root); output = Path(binding['output_root']); execution = binding['execution']
    if not root.is_absolute() or root.resolve() != root or not output.is_absolute() or output.resolve() != output:
        raise ValueError('Canonical installed root and unique actual output')
    if (type(execution) is not dict or set(execution) != {'host','python','cwd'}
            or execution['host'] != 'desktop'
            or any(not Path(execution[k]).is_absolute() for k in ('python','cwd'))):
        raise ValueError('Explicit current desktop interpreter and working directory')
    return {'host':execution['host'],'executable':execution['python'],
        'args':['-I','-B','-u',str(root/'source/run_ascii94_once.py'),'--root',str(root),
                '--source-sha',source_sha,'--binding',binding_descriptor['path'],
                '--binding-sha',binding_descriptor['sha256'],'--output',str(output)],
        'cwd':execution['cwd'],'idempotency_key':R.KEY,'timeout_seconds':R.NORMAL_WALL,
        'cpu_quota_percent':100,'memory_max_bytes':R.ADDRESS_SPACE,'nice':15,
        'env':{'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}}


def reader_request(root,source_sha,binding_descriptor,output,execution):
    """A separate saved-data job after the actual full producer normal exists."""
    root=Path(root);output=Path(output)
    if (not root.is_absolute() or root.resolve()!=root or not output.is_absolute() or output.resolve()!=output
            or type(execution) is not dict or set(execution)!={'host','python','cwd'}
            or execution['host']!='desktop'):
        raise ValueError('Exact current saved-reader source and environment')
    return {'host':execution['host'],'executable':execution['python'],
        'args':['-I','-B','-u',str(root/'source/verify_ascii94_saved.py'),'--root',str(root),
                '--source-sha',source_sha,'--binding',binding_descriptor['path'],
                '--binding-sha',binding_descriptor['sha256'],'--output',str(output)],
        'cwd':execution['cwd'],'idempotency_key':R.READER_KEY,'timeout_seconds':R.READER_NORMAL,
        'cpu_quota_percent':100,'memory_max_bytes':R.ADDRESS_SPACE,'nice':15,
        'env':{'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}}
