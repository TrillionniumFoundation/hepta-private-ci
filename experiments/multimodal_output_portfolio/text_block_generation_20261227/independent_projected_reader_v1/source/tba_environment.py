"""Selected existing Python/NumPy identities for the readonly process only."""
import json
import platform
import sys
from pathlib import Path
from actor72_io import read,record,save


def before(source,out,check):
    lock=json.loads(read(source/'READONLY_ENVIRONMENT_LOCK.original.json',65536))
    wanted={'python':lock['python'],**lock['dependency_files']}
    files={name:record(Path(pin['path']),16<<20) for name,pin in wanted.items()}
    save(out/'READONLY_DEPENDENCY_FILES_BEFORE_RETURN.json',files)
    check('readonly selected executable and NumPy files',all(files[name]=={k:pin[k] for k in ('bytes','sha256')}
          for name,pin in wanted.items()))
    import numpy as np
    observed={'python_executable':sys.executable,'version':platform.python_version(),
              'implementation':platform.python_implementation(),'system':platform.system(),
              'machine':platform.machine(),'byteorder':sys.byteorder,'numpy_version':np.__version__,
              'numpy_origin':np.__spec__.origin,
              'numpy_loader':type(np.__spec__.loader).__module__+'.'+type(np.__spec__.loader).__qualname__}
    save(out/'READONLY_ENVIRONMENT_BEFORE_RETURN.json',observed)
    check('readonly exact original selected environment',observed=={
        'python_executable':lock['python']['path'],**{k:lock[k] for k in
        ('version','implementation','system','machine','byteorder','numpy_version','numpy_origin','numpy_loader')}})
    return {'wanted':wanted,'files':files}


def after(state,out):
    files={name:record(Path(pin['path']),16<<20) for name,pin in state['wanted'].items()}
    save(out/'READONLY_DEPENDENCY_FILES_AFTER_RETURN.json',files)
    if files!=state['files']:
        raise ValueError('Readonly selected dependency bytes changed')
