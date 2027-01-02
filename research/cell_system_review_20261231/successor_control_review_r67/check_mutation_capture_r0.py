#!/usr/bin/env python3
"""Bounded filesystem regression of one exact, frozen mutation-capture helper."""
from pathlib import Path
from types import SimpleNamespace
import ast
import base64
import copy
import difflib
import hashlib
import json
import os
import resource
import signal
import stat
import time

ROOT = Path(__file__).resolve().parent
FROZEN = Path('/tmp/hepta-a77714-artifact-selection17-control-r1/final')
OUTPUT = ROOT / 'capture_mechanical_r0'
CHECKS = 0


def need(ok, message):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise AssertionError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def extract(path, names, namespace):
    source = path.read_text()
    tree = ast.parse(source)
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    need({node.name for node in nodes} == set(names), 'exact selected function namespace')
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), namespace)


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(30)
    start = time.monotonic()
    OUTPUT.mkdir(exist_ok=False)
    source_paths = [FROZEN / name for name in ('qualify_ci.py', 'source_guard.py', 'SOURCE_CAPSULE.json', 'PROTOCOL.json')]
    source_pins = {p.name: {'bytes': p.stat().st_size, 'sha256': sha(p.read_bytes())} for p in source_paths}
    capsule = json.loads((FROZEN / 'SOURCE_CAPSULE.json').read_text())
    plan = json.loads((FROZEN / 'PROTOCOL.json').read_text())
    allowed = plan['allowed_overlay_paths']
    need(len(allowed) == 5 and set(allowed) == {r['path'] for r in capsule['files']}, 'actual five source input')
    fifth = next(p for p in allowed if p.endswith('/structural_comparison_tests.rs'))
    extra = 'codex-rs/hepta-intelligence-eval/src/mechanical_existing_context.bin'
    results = []
    names = ['unchanged', 'allowed_fifth_file', 'unexpected_existing_text', 'allowed_mode_change',
             'unexpected_symlink_literal', 'unexpected_binary_bytes', 'payload_over_8MiB',
             'source_changed_during_capture', 'untracked_namespace']
    for ordinal, name in enumerate(names):
        case = OUTPUT / f'{ordinal:02d}_{name}'
        work = case / 'source'
        out = case / 'observed'
        work.mkdir(parents=True)
        out.mkdir()
        for row in capsule['files']:
            p = work / row['path']; p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(row['content'].encode()); p.chmod(0o644)
        (work / extra).write_bytes(b'original baseline context\n')
        calls = []
        untracked = []

        def git_stub(base, *arguments):
            need(base == work and arguments == ('ls-files', '--others', '--exclude-standard', '-z'), 'only explicit ls-files stub')
            calls.append(list(arguments))
            return b''.join(n.encode() + b'\0' for n in untracked)

        guard_ns = {'Path': Path, 'hashlib': hashlib, 'json': json, 'os': os, 'stat': stat,
                    'MAX_FILE': 64 * 1024**2, 'MAX_SOURCE': 3 * 1024**3,
                    'git': git_stub}
        extract(FROZEN / 'source_guard.py',
                {'require', 'sha', 'blob', 'strict_json', 'read', 'save', 'canonical_path', 'file_row', 'inventory'}, guard_ns)
        guard = SimpleNamespace(**guard_ns)
        expected = guard.inventory(work, {n: {} for n in allowed + [extra]})
        before_expected = copy.deepcopy(expected)
        before_text = {p: (work / p).read_bytes() for p in allowed}
        monitors = []
        hook_used = False

        def save(label, value):
            nonlocal hook_used
            guard.save(out / label, value)
            if name == 'source_changed_during_capture' and label.endswith('.observed-mutation.json'):
                (work / fifth).write_bytes(before_text[fifth] + b'\n// late mutation\n')
                hook_used = True

        namespace = {'EXPECTED': expected, 'MUTABLE_TEXT': dict(before_text), 'FORMATTED_STATES': [],
                     'PACKAGE': FROZEN, 'PLAN': plan, 'WORK': work, 'MIB': 1024**2,
                     'guard': guard, 'read': guard.read, 'require': guard.require, 'sha': sha,
                     'save': save, 'os': os, 'base64': base64, 'difflib': difflib, 'json': json,
                     'monitor': lambda **kw: monitors.append(kw)}
        extract(FROZEN / 'qualify_ci.py', {'capture_source_mutation'}, namespace)
        expected_payload = None
        if name == 'allowed_fifth_file':
            (work / fifth).write_bytes(before_text[fifth] + b'\n// synthetic accepted mutation\n')
        elif name == 'unexpected_existing_text':
            expected_payload = b'changed baseline context\n'; (work / extra).write_bytes(expected_payload)
        elif name == 'allowed_mode_change':
            (work / fifth).chmod(0o755)
        elif name == 'unexpected_symlink_literal':
            (work / extra).unlink(); (work / extra).symlink_to('unopened_target')
            expected_payload = b'unopened_target'
        elif name == 'unexpected_binary_bytes':
            expected_payload = b'\x00\xff\x80new\n'; (work / extra).write_bytes(expected_payload)
        elif name == 'payload_over_8MiB':
            (work / extra).write_bytes(b'x' * (8 * 1024**2))
        elif name == 'untracked_namespace':
            new_name = 'codex-rs/hepta-intelligence-eval/src/new_unexpected.rs'
            (work / new_name).write_bytes(b'// new unexpected source\n'); untracked.append(new_name)
        accepted = name in ('unchanged', 'allowed_fifth_file')
        error = None
        try:
            namespace['capture_source_mutation']('scoped_fix')
            need(accepted, 'unexpected helper acceptance')
        except ValueError as exc:
            error = str(exc)
            need(not accepted, 'unexpected helper refusal')
        if accepted:
            snapshot = json.loads((out / 'scoped_fix.source-capsule.json').read_text())
            need(snapshot['scope_accepted'] is True and len(snapshot['files']) == 5, 'accepted full five-source capsule')
            for row in snapshot['files']:
                need(row['content'].encode() == (work / row['path']).read_bytes(), 'saved actual post-mutation bytes')
            need(namespace['EXPECTED'] == guard.inventory(work, {n: {} for n in allowed + [extra]}), 'accepted actual state installed')
            need(len(namespace['FORMATTED_STATES']) == 1 and monitors == [{'force': True}], 'single completed state')
        else:
            need(namespace['EXPECTED'] == before_expected and namespace['MUTABLE_TEXT'] == before_text,
                 'refused observation never becomes expected source')
            need(namespace['FORMATTED_STATES'] == [] and monitors == [], 'no accepted-state or terminal-monitor claim')
            if name != 'untracked_namespace':
                need((out / 'scoped_fix.complete-source.json').is_file() and
                     (out / 'scoped_fix.observed-mutation.json').is_file(), 'complete identity observation saved first')
            if expected_payload is not None:
                captured = json.loads((out / 'scoped_fix.unexpected-source-capture.json').read_text())
                need(captured['complete'] is True and len(captured['files']) == 1, 'complete unexpected payload saved before refusal')
                need(captured['files'][0]['path'] == extra and
                     base64.b64decode(captured['files'][0]['content'], validate=True) == expected_payload,
                     'exact unexpected bytes without target dereference')
            if name == 'allowed_mode_change':
                report = json.loads((out / 'scoped_fix.mutation.json').read_text())
                need(report['scope_accepted'] is False and report['mode_changed_paths'] == [fifth], 'mode refusal after capture')
            if name == 'payload_over_8MiB':
                need('bounded full mutation payload' in error and
                     not (out / 'scoped_fix.unexpected-source-capture.json').exists(), 'budget refusal without false complete-payload claim')
            if name == 'source_changed_during_capture':
                need(hook_used and 'observed source stable through capture' in error, 'capture-time mutation detected')
            if name == 'untracked_namespace':
                need(error == 'unexpected new source' and not list(out.iterdir()), 'untracked namespace rejected before identity snapshot')
        results.append({'case': name, 'expected': 'accept' if accepted else 'reject',
                        'actual': 'accept' if error is None else 'reject', 'error': error,
                        'passed': True, 'explicit_git_stub_calls': len(calls)})
    need({p.name: {'bytes': p.stat().st_size, 'sha256': sha(p.read_bytes())} for p in source_paths} == source_pins,
         'frozen sources unchanged')
    report = {'schema': 'hepta.artifact-selection20.capture-helper.mechanical.r0', 'status': 'passed',
              'scope': 'exact extracted capture helper and nine original file/JSON helpers; ordinary files and explicit ls-files stub',
              'full_qualifier_executions': 0, 'actual_Git_Rust_fmt_Clippy_native_model_CI_calls': 0,
              'cases': results, 'case_count': len(results), 'checks': CHECKS,
              'elapsed_seconds': time.monotonic() - start, 'source_pins': source_pins,
              'actual_resource_limits': {str(n): list(resource.getrlimit(n)) for n in (resource.RLIMIT_CPU, resource.RLIMIT_AS, resource.RLIMIT_FSIZE)}}
    target = ROOT / 'CAPTURE_MECHANICAL_RESULT_R0.json'
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'status': 'passed', 'cases': len(results), 'checks': CHECKS, 'result_sha256': sha(target.read_bytes()),
                      'Rust_native_model_CI_calls': 0}))


if __name__ == '__main__':
    main()
