"""Private controller I/O and the exact account-launcher subprocess boundary.

The authorized host controller is the trust root. These receipts are not
signatures and do not authenticate files supplied by an arbitrary caller.
No provider method is called during import or draft admission.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import subprocess
import time


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def strict_json(raw):
    def unique(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError('duplicate original JSON key')
            out[key] = value
        return out
    value = json.loads(raw, object_pairs_hook=unique)
    canonical(value)
    return value


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def new_dir(path):
    path = Path(path)
    path.mkdir(mode=0o700)  # The caller supplies an already owned parent.
    sync_dir(path.parent)
    return path


def read(path, expected=None, cap=1 << 20):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        a = os.fstat(stream.fileno())
        if not stat.S_ISREG(a.st_mode) or not 0 <= a.st_size <= cap:
            raise ValueError('bounded whole regular controller input')
        raw = stream.read(cap + 1)
        b = os.fstat(stream.fileno())
    identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    if identity(a) != identity(b) or len(raw) > cap or (expected is not None and pin(raw) != expected):
        raise ValueError('complete immutable controller input differs')
    return raw


def save_bytes(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(Path(path).parent)
    if read(path, pin(raw), max(1 << 20, len(raw))) != raw:
        raise ValueError('durable complete controller readback')
    return pin(raw)


def save(path, value):
    return save_bytes(path, canonical(value) + b'\n')


def document(raw):
    if len(raw) > 65536:
        raise ValueError('bounded original formal JSON response')
    strict_json(raw)
    return dict(raw_utf8=raw.decode('utf-8'), pin=pin(raw))


class CommandFailure(RuntimeError):
    pass


class Account:
    """Run only the pinned official wrapper, under one original account/key.

No caller-supplied response injection exists in this production boundary.
Source paths and the account alias remain in the controller's private store.
Existing labels are never dispatched again, including an intent without a
completion. Recovery of such an operation requires original-key reconciliation.
"""
    def __init__(self, config, root):
        self.config, self.root = config, new_dir(root)
        if (type(config.get('argv_prefix')) is not list or not config['argv_prefix']
                or any(type(x) is not str or not x or '\x00' in x for x in config['argv_prefix'])
                or type(config.get('installed_sources')) is not list or not config['installed_sources']
                or any(type(config.get(x)) is not str or not config[x] or '\x00' in config[x]
                       for x in ('account_alias','provision_key'))):
            raise ValueError('complete pinned official account entry and source closure')
        self.verify_sources()
        self.calls = []

    def verify_sources(self):
        for item in self.config['installed_sources']:
            read(item['path'], item['pin'], 2 << 20)
        command = self.config['argv_prefix'][0]
        if not Path(command).is_absolute() or command not in {x['path'] for x in self.config['installed_sources']}:
            raise ValueError('exact executable wrapper is in the installed source manifest')

    def call(self, label, arguments, *, scoped, timeout):
        if not label or '/' in label or label in ('.', '..'):
            raise ValueError('single immutable operation label')
        self.verify_sources()
        folder = new_dir(self.root / label)
        argv = [*self.config['argv_prefix'], self.config['account_alias']]
        if scoped:
            argv += ['--provision-key', self.config['provision_key']]
        argv += list(arguments)
        intent = dict(schema='hepta-scalenet-controller-command-v1', argv=argv,
            timeout_seconds=timeout, original_provision_key=self.config['provision_key'],
            installed_source_manifest_sha256=pin(canonical(self.config['installed_sources']))['sha256'],
            no_automatic_retry=True, no_new_process_session=True)
        save(folder / 'INTENT.json', intent)
        start, before = time.monotonic(), resource.getrusage(resource.RUSAGE_CHILDREN)
        code, error = None, None
        with open(folder / 'stdout.raw', 'xb') as stdout, open(folder / 'stderr.raw', 'xb') as stderr:
            try:
                result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=stdout,
                    stderr=stderr, timeout=timeout, check=False, shell=False)
                code = result.returncode
            except BaseException as exc:
                error = type(exc).__name__
            finally:
                for stream in (stdout, stderr):
                    stream.flush(); os.fsync(stream.fileno())
        sync_dir(folder)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        outputs, output_error = {}, None
        try:
            for name in ('stdout','stderr'):
                outputs[name] = pin(read(folder/(name+'.raw'), cap=8 << 20))
        except BaseException as exc:
            output_error = type(exc).__name__  # Original files remain; never truncate a failure prefix.
        record = dict(schema='hepta-scalenet-controller-command-result-v1',
            returncode=code, error_type=error, wall_seconds=time.monotonic()-start,
            waited_child_user_seconds=after.ru_utime-before.ru_utime,
            waited_child_system_seconds=after.ru_stime-before.ru_stime,
            controller_self_cpu_prefix=time.process_time(),
            scope='This original CLI call and actually waited descendants; not remote GPU/scientific cost',
            complete_original_output_pins=outputs, output_readback_error=output_error,
            all_host_descendant_cost_complete='UNVERIFIED',
            remote_execution_state_inferred_from_local_exit=False)
        save(folder / 'COMMAND_RESULT.json', record)
        self.calls.append(dict(label=label, record=record))
        if error is not None or output_error is not None or code != 0:
            raise CommandFailure('original official call did not return qualified JSON: ' + label)
        raw = read(folder / 'stdout.raw', cap=65536)
        value = strict_json(raw)
        if type(value) is not dict:
            raise CommandFailure('original official response is not an object: ' + label)
        return dict(raw=raw, value=value, record=record, label=label)
