#!/usr/bin/env python3
"""Read installed SDK source; do not import SDK/auth, contact cloud or activate."""
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time


def need(value, code):
    if not value:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'


def read_file(path, cap, expected=None, *, interpreter=False):
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts, 'ABSOLUTE_PATH_REQUIRED')
    if interpreter:
        path = path.resolve(strict=True)
    else:
        need(not any(p.is_symlink() for p in (path, *path.parents)), 'SYMLINK_INPUT')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        first = os.fstat(stream.fileno())
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and first.st_size <= cap,
             'REGULAR_BOUNDED_INPUT')
        need(first.st_uid in (0, os.geteuid()) and not first.st_mode & 0o022, 'UNSAFE_OWNER_MODE')
        raw = stream.read(cap + 1)
        last = os.fstat(stream.fileno())
    current = path.lstat()
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink')
    need(len(raw) <= cap and all(getattr(first, k) == getattr(last, k) == getattr(current, k)
                                for k in fields), 'INPUT_CHANGED')
    if expected is not None:
        need(sha(raw) == expected, 'INPUT_SHA_MISMATCH')
    return raw, {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'DUPLICATE_JSON_KEY')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, 'NONFINITE_JSON'))


def signature(node, supplied):
    a = node.args
    positional = a.posonlyargs + a.args
    required_keywords = [x.arg for x, default in zip(a.kwonlyargs, a.kw_defaults) if default is None]
    fits = (len(positional) - len(a.defaults) <= supplied
            and (a.vararg is not None or supplied <= len(positional))
            and not required_keywords and not node.decorator_list)
    return {'name': node.name, 'line': node.lineno, 'end_line': node.end_lineno,
            'positional_only': [x.arg for x in a.posonlyargs],
            'positional': [x.arg for x in a.args],
            'defaults': [ast.unparse(x) for x in a.defaults],
            'keyword_only': [x.arg for x in a.kwonlyargs],
            'required_keyword_only': required_keywords,
            'vararg': a.vararg.arg if a.vararg else None,
            'kwarg': a.kwarg.arg if a.kwarg else None,
            'decorators': [ast.unparse(x) for x in node.decorator_list],
            'checked_unbound_positional_count': supplied,
            'syntax_accepts_call_shape': bool(fits)}


def write_new(root, name, raw):
    caps = {'INPUT.original.json': 32768, 'SDK_contents.original.py': 262144,
            'SDK_pyvenv.original.cfg': 16384, 'READINESS.json': 1048576, 'MANIFEST.json': 8192}
    need(name in caps and len(raw) <= caps[name], 'OUTPUT_FILE_CAP')
    fd = os.open(root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    observed, info = read_file(root / name, 1 << 20, sha(raw))
    need(observed == raw, 'OUTPUT_READBACK')
    return {'name': name, 'bytes': info['bytes'], 'sha256': info['sha256']}


def main():
    os.umask(0o077)
    started = time.monotonic()
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(45)
    for kind, soft, hard in ((resource.RLIMIT_CPU, 20, 21),
                             (resource.RLIMIT_AS, 256 << 20, 256 << 20),
                             (resource.RLIMIT_FSIZE, 1 << 20, 1 << 20),
                             (resource.RLIMIT_NOFILE, 64, 64), (resource.RLIMIT_CORE, 0, 0)):
        old_soft, old_hard = resource.getrlimit(kind)
        limit = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
        hard = limit(old_hard, hard)
        resource.setrlimit(kind, (min(limit(old_soft, soft), hard), hard))
    need(len(sys.argv) == 3 and sys.flags.isolated and sys.flags.no_site
         and sys.dont_write_bytecode, 'ISOLATED_ARGV_REQUIRED')
    _source, source_info = read_file(Path(__file__).absolute(), 32768, sys.argv[1])
    raw = sys.stdin.buffer.read((32 << 10) + 1)
    need(len(raw) <= 32 << 10 and sha(raw) == sys.argv[2], 'INPUT_IDENTITY')
    spec = unique_json(raw)
    need(spec['schema'] == 'hepta-colab-sdk-source-readiness-v1', 'INPUT_SCHEMA')
    need(str(Path(__file__).absolute()) == spec['source_path'], 'SOURCE_PATH')
    _current, current_info = read_file(sys.executable, 16 << 20, spec['python_sha256'], interpreter=True)
    _sdk, sdk_info = read_file(spec['sdk_python'], 16 << 20, spec['python_sha256'], interpreter=True)
    venv = Path(spec['sdk_venv'])
    need(Path(spec['sdk_python']) == venv / 'bin/python', 'SDK_INTERPRETER_BINDING')
    cfg, cfg_info = read_file(venv / 'pyvenv.cfg', 16384)
    version = 'python' + str(sys.version_info.major) + '.' + str(sys.version_info.minor)
    contents_path = venv / 'lib' / version / 'site-packages/colab_cli/contents.py'
    sdk_source, sdk_source_info = read_file(contents_path, 256 << 10)
    text = sdk_source.decode('utf-8')
    parsed = ast.parse(text, filename=str(contents_path))
    classes = [n for n in parsed.body if isinstance(n, ast.ClassDef) and n.name == 'ContentsClient']
    need(len(classes) == 1, 'CONTENTS_CLASS_NOT_UNIQUE')
    methods = {}
    for name, argc in {'__init__': 2, 'upload': 3, 'download': 3, '_request': 3}.items():
        found = [n for n in classes[0].body if isinstance(n, ast.FunctionDef) and n.name == name]
        if len(found) != 1:
            methods[name] = {'name': name, 'found_count': len(found), 'syntax_accepts_call_shape': False}
        else:
            methods[name] = signature(found[0], argc)
            methods[name]['source'] = ast.get_source_segment(text, found[0])
    shape_ok = all(row['syntax_accepts_call_shape'] for row in methods.values())
    report = {'schema': 'hepta-colab-sdk-source-readiness-observation-v1',
              'complete_source_observation': True, 'all_required_call_shapes_accepted': shape_ok,
              'source': source_info, 'input_sha256': sha(raw), 'system_python': current_info,
              'sdk_python': sdk_info, 'system_python_version': sys.version, 'sdk_pyvenv_cfg': cfg_info,
              'contents_source': sdk_source_info, 'methods': methods,
              'runtime_interoperability_verified': False, 'account_readiness_observed': False,
              'credentials_read': False, 'sdk_imports': 0, 'cloud_calls': 0, 'subprocesses': 0,
              'live_entry_writes': 0, 'dependencies_installed': 0,
              'elapsed_before_publication_seconds': time.monotonic() - started,
              'limits_scope': 'one local process; normal H limits independently observed',
              'failure_can_leave_prefix_without_receipt': True}
    out = Path(spec['output_root'])
    need(out.is_absolute() and not out.exists()
         and not any(p.is_symlink() for p in (out, *out.parents)), 'CREATE_ONLY_OUTPUT')
    need(out.parent.is_dir(), 'OUTPUT_PARENT_MISSING')
    out.mkdir(mode=0o700)
    rows = [write_new(out, 'INPUT.original.json', raw),
            write_new(out, 'SDK_contents.original.py', sdk_source),
            write_new(out, 'SDK_pyvenv.original.cfg', cfg),
            write_new(out, 'READINESS.json', canonical(report))]
    manifest = {'schema': 'hepta-colab-sdk-source-readiness-manifest-v1',
                'files': rows, 'manifest_excludes_itself': True,
                'total_before_manifest': sum(r['bytes'] for r in rows)}
    write_new(out, 'MANIFEST.json', canonical(manifest))
    need({p.name for p in out.iterdir()} == {r['name'] for r in rows} | {'MANIFEST.json'}, 'FINAL_NAMESPACE')
    print(json.dumps({'complete': True, 'files': 5, 'sdk_imports': 0,
                      'call_shape_accepted': shape_ok, 'cloud_calls': 0}, sort_keys=True), flush=True)
    return 0 if shape_ok else 2


if __name__ == '__main__':
    raise SystemExit(main())
