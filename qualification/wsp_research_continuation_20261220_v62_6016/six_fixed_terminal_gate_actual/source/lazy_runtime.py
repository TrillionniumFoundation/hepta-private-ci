"""Source/image gates and read-only process audit; no model runtime."""
import ctypes
import hashlib
import os
from pathlib import Path
import stat
import struct
import sys

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def read_bound(item, image=False):
    path = Path(item['path'])
    need(path.is_absolute() and path.resolve() == path and not path.is_symlink(), 'canonical frozen file')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size == item['bytes']
             and before.st_size <= 16 * 1048576 and not before.st_mode & 0o022,
             'bounded non-writable regular input/image')
        if not image:
            need(before.st_uid == os.getuid() and before.st_nlink == 1, 'owned unique task input')
        else:
            need(before.st_uid == item['uid'] and before.st_gid == item['gid']
                 and stat.S_IMODE(before.st_mode) == item['mode'], 'frozen image owner/mode')
        raw = stream.read(before.st_size + 1)
        after = os.fstat(stream.fileno())
    need(all(getattr(before, k) == getattr(after, k) for k in
         ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_uid', 'st_gid', 'st_mode')),
         'stable whole-file observation')
    need(pin(raw) == {k: item[k] for k in ('bytes', 'sha256')}, 'whole frozen SHA and length')
    return raw

def environment(profile):
    need(sys.version_info[:3] == tuple(profile['python_version']) and sys.byteorder == 'little'
         and os.uname().machine == 'x86_64' and sys.float_info.radix == 2
         and sys.float_info.mant_dig == 53 and sys.float_info.max_exp == 1024,
         'frozen CPython/x86_64 binary64 interpretation')
    need(str(Path(sys.executable).resolve()) == profile['python']['path'], 'actual interpreter origin')
    for item in profile['images']:
        read_bound(item, image=True)
    library = ctypes.CDLL(profile['libm']['path'])
    getround = library.fegetround
    getround.argtypes, getround.restype = [], ctypes.c_int
    getenv = library.fegetenv
    getenv.argtypes, getenv.restype = [ctypes.c_void_p], ctypes.c_int
    calls = {'fegetround_metadata_calls': 0, 'fegetenv_metadata_calls': 0}
    def observe():
        calls['fegetround_metadata_calls'] += 1
        rounding = getround()
        frame = (ctypes.c_ubyte * 32)()
        calls['fegetenv_metadata_calls'] += 1
        status = getenv(ctypes.addressof(frame))
        mxcsr = struct.unpack('<I', bytes(frame)[28:32])[0]
        need(status == 0 and rounding == 0 and mxcsr & 0x6000 == 0
             and mxcsr & 0x8040 == 0 and mxcsr & 0x1f80 == 0x1f80,
             'RNE, gradual subnormals, masked SSE exceptions')
        return {'rounding': rounding, 'mxcsr': mxcsr, 'fegetenv_status': status,
                'control_bits': mxcsr & 0xffc0, 'status_flags_may_change': True,
                'exceptions_masked': True, 'rounding_mode_modified': False}
    return observe, calls

def install_audit(input_paths, output_root, source_paths):
    allowed = set(input_paths) | set(source_paths)
    out = str(output_root)
    denials = []
    def deny(event, detail):
        if len(denials) < 128:
            denials.append({'event': event, 'detail': str(detail)[:512]})
        raise PermissionError('fixed-input process audit: ' + event)
    def hook(event, args):
        if event.startswith('socket.') or event in (
                'subprocess.Popen', 'os.system', 'os.fork', 'os.forkpty', 'os.posix_spawn',
                'os.exec', 'ctypes.dlopen', 'ctypes.dlsym', 'os.remove', 'os.rename', 'os.rmdir'):
            deny(event, args[:2])
        if event == 'open':
            path, mode, flags = args
            if isinstance(path, int):
                return
            path = os.fsdecode(path)
            writable = flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
            own_output = os.path.isabs(path) and os.path.normpath(path) == path and path.startswith(out + '/')
            if writable and not own_output:
                deny(event, path)
            if not writable and not own_output and path not in allowed:
                deny(event, path)
        if event == 'os.mkdir' and not str(args[0]).startswith(out + '/'):
            deny(event, args[0])
        if event == 'exec' and args[0].co_filename not in source_paths:
            deny(event, args[0].co_filename)
    sys.addaudithook(hook)
    return denials
