"""Declared Python file-open accounting. This is not an OS sandbox."""
from pathlib import Path
import os
import sys


def install_scope(read_paths, write_root, dependency_roots):
    allowed_reads = {str(Path(p).resolve()) for p in read_paths}
    output = str(Path(write_root).resolve()) + '/'
    dependencies = tuple(str(Path(p).resolve()) for p in dependency_roots)
    events, reads = [], set()

    def audit(event, args):
        if event != 'open':
            return
        mode = args[1] or ''
        flags = args[2] if len(args) > 2 else 0
        writing = any(c in str(mode) for c in 'wax+') or bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
        if isinstance(args[0], int):
            if not (writing and args[0] in (1, 2)):
                raise PermissionError('unexpected descriptor open')
            return
        path = str(Path(args[0]).resolve())
        dependency = any(path.startswith(p + '/') for p in dependencies)
        own_output = path.startswith(output)
        allowed = own_output if writing else own_output or path in allowed_reads or dependency
        events.append(dict(path=path, writing=writing, allowed=allowed, dependency=dependency))
        if not allowed:
            raise PermissionError('undeclared file open: ' + path)
        if not writing:
            reads.add(path)

    sys.addaudithook(audit)
    return events, reads
