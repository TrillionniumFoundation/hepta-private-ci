"""Ordinary fresh Colab child. Lower-only diagnostic limits, no private inputs."""
import os
import resource
import signal
import sys
import time

def need(ok, why):
    if not ok: raise ValueError(why)

need('ipykernel' not in sys.modules and 'IPython' not in sys.modules,
     'ordinary independent child, never notebook-kernel execution')
need(os.getpgrp() == os.getpid() and os.getsid(0) == os.getpid(),
     'ordinary runner independent session')
KINDS = {'CPU': resource.RLIMIT_CPU, 'AS': resource.RLIMIT_AS,
         'FSIZE': resource.RLIMIT_FSIZE, 'NOFILE': resource.RLIMIT_NOFILE,
         'CORE': resource.RLIMIT_CORE}
LIMITS = {'CPU': (10, 11), 'AS': (1 << 30, 1 << 30),
          'FSIZE': (4 << 20, 4 << 20), 'NOFILE': (64, 64), 'CORE': (0, 0)}
INHERITED = {'rlimits': {k: list(resource.getrlimit(v)) for k, v in KINDS.items()},
             'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.nice(0)}
for key, (soft, hard) in LIMITS.items():
    oldsoft, oldhard = resource.getrlimit(KINDS[key])
    h = hard if oldhard == resource.RLIM_INFINITY else min(hard, oldhard)
    s = soft if oldsoft == resource.RLIM_INFINITY else min(soft, oldsoft)
    resource.setrlimit(KINDS[key], (min(s, h), h))
need(bool(INHERITED['affinity']), 'nonempty inherited affinity')
os.sched_setaffinity(0, {INHERITED['affinity'][0]})
if os.nice(0) < 15: os.nice(15-os.nice(0))
signal.alarm(30)
SELF_RESOURCES = {'schema': 'v101-ordinary-child-self-limits-v1', 'inherited': INHERITED,
    'actual_rlimits': {k: list(resource.getrlimit(v)) for k, v in KINDS.items()},
    'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.nice(0),
    'alarm_before_target_imports': 30,
    'source_stdlib_imports_before_self_limits': ['os', 'resource', 'signal', 'sys', 'time'],
    'official_private_pre_source_resource_attestation_claimed': False,
    'cgroup_or_aggregate_parent_child_enforcement_claimed': False}

from pathlib import Path
import hashlib
import stat

SOURCE = None
DIAGNOSTIC = None
ORIGINAL_V98 = None
PROBE = None


def main():
    need(len(SOURCE) == 22, 'unchanged original V98 source module set')
    root = Path.cwd()/'v101_frozen_import_source'
    root.mkdir(mode=0o700, exist_ok=False)
    sys.dont_write_bytecode = True
    for name, triple in list(sorted(SOURCE.items())) + [('diagnose_images.py', DIAGNOSTIC), ('probe_image_fds.py', PROBE)]:
        raw, size, digest = triple
        need(type(raw) is bytes and len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
             and name == Path(name).name and name.endswith('.py') and name[:-3] not in sys.modules,
             'complete original module bytes and absent module identity')
        fd = os.open(str(root/name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        info = os.stat(root/name, follow_symlinks=False)
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and (root/name).read_bytes() == raw,
             'source whole-byte readback')
    sys.path.insert(0, str(root))
    import diagnose_images
    cloud = Path(__file__).read_bytes()
    binding = {'bytes': len(cloud), 'sha256': hashlib.sha256(cloud).hexdigest(),
               'original_V98': ORIGINAL_V98}
    observed_status = diagnose_images.run(str(root), SELF_RESOURCES, binding)
    import probe_image_fds
    return probe_image_fds.run(observed_status, binding)


if __name__ == '__main__':
    raise SystemExit(main())
