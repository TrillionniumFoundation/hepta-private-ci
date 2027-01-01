#!/usr/bin/env python3
"""Qualify native text decisions against the complete published Rust owner."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time

from test_assistant_text_abi import raw_frames
from test_network_host_abi import native_inputs, recheck_inputs


ROOT = Path(__file__).resolve().parents[2]
ORIGINAL_REVISION = '9d39adc19706a8aa8c35ee578d4d7c65f972e740'
ORIGINAL_TREE = 'b220706c9d15df7e3db22b7db5f8fcfc012c7779'
ORIGINAL_SHA = 'c2f4f3cc31798e871f8f2bffb10bc1dd544db5ccfe72b460e9bcbd3ae0c77933'
AUTHORITY_SHA = 'ab7d93756ea6c785aee49ab151e8f956f3601b6430ff090ca7f6e9aa1f6b8c06'
CORPUS_SHA = 'cf9a61b642d6f525c58f1536cdf590b24992ed3d87977c3a732aca6a1dd59fc9'
CONTRACT_SHA = '3d1d07864152589162144a375176e77cb17a876dd3600b28ca25240086024e63'
TOKEN = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|[A-Za-z_][A-Za-z_0-9]*|[0-9]+|[^\s]', re.S)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(path):
    return digest(Path(path).read_bytes())


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def bind(path, report, expected=None):
    path = path.resolve(strict=True)
    raw = path.read_bytes()
    actual = digest(raw)
    require(expected is None or actual == expected, 'source identity differs: ' + str(path))
    previous = report['inputs'].get(str(path))
    require(previous is None or previous == actual, 'source changed during admission: ' + str(path))
    report['inputs'][str(path)] = actual
    return raw


def source_inventory():
    listing = subprocess.check_output(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=ROOT)
    rows = []
    for raw in sorted(set(listing.split(b'\0')) - {b''}):
        path = ROOT / os.fsdecode(raw)
        if path.is_symlink():
            rows.append([os.fsdecode(raw), 'symlink', os.readlink(path)])
        else:
            require(path.is_file(), 'source inventory contains a non-file: ' + str(path))
            rows.append([os.fsdecode(raw), path.stat().st_size, sha(path)])
    return rows


def default_tokens(source):
    source, removed = re.subn(r'(?m)^#\[cfg\(feature = "hia-native"\)\]\npub fn [\s\S]*?^}\n', '', source)
    require(removed in (1, 5), 'unexpected number of native public entry points')
    source = re.sub(r'(?m)^#\[cfg\(feature = "hia-native"\)\]\nmod \w+;\n?', '', source)
    source = re.sub(r'(?m)^#\[cfg\(test\)\]\nmod \w+;\n?', '', source)
    source = source.replace('#[cfg(not(feature = "hia-native"))]\n', '')
    return [m.group() for m in TOKEN.finditer(source) if not m.group().startswith(('//', '/*'))]


def run(argv, label, work, report, *, cwd=None, environment=None, timeout=180, stdin=None):
    stdout = work / (label + '.stdout')
    stderr = work / (label + '.stderr')
    started = time.monotonic()
    row = {'label':label, 'argv':argv, 'timeout_seconds':timeout, 'cwd':str(cwd) if cwd else None}
    report['commands'].append(row)
    print(json.dumps({'stage':label,'state':'started','timeout_seconds':timeout}),flush=True)
    with stdout.open('xb') as so, stderr.open('xb') as se:
        process = subprocess.Popen(argv, cwd=cwd, env=environment, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                                   stdout=so, stderr=se, start_new_session=True)
        try:
            process.communicate(input=stdin, timeout=timeout)
        except subprocess.TimeoutExpired:
            row['timed_out'] = True
            row['owned_process_group'] = process.pid
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=3)
            row['leader_reaped'] = True
        row['returncode'] = process.returncode
    row.update(elapsed_seconds=time.monotonic()-started, stdout_sha256=sha(stdout), stderr_sha256=sha(stderr),
               stdout_bytes=stdout.stat().st_size, stderr_bytes=stderr.stat().st_size)
    dump(work/'PROGRESS.json',{'commands':report['commands']})
    print(json.dumps({'stage':label,'state':'finished','returncode':process.returncode,'elapsed_seconds':row['elapsed_seconds']}),flush=True)
    require(not row.get('timed_out') and process.returncode == 0, 'original command failed: ' + label)
    return stdout.read_bytes()


def expanded_inputs(corpus):
    rows = []
    public_calls = 0
    for case in corpus['texts']:
        text = case['text']
        if isinstance(text, dict):
            require(set(text) == {'repeat','count','suffix'} and type(text['count']) is int
                    and 0 <= text['count'] <= 1048577, 'bad repeated text fixture')
            text = text['repeat'] * text['count'] + text['suffix']
        require(isinstance(text,str), 'bad text fixture')
        for mode in ('bytes','tokens'):
            for budget in corpus['budgets']:
                rows.append({'id':f"{case['id']}/{mode}/{budget}", 'operation':'text', 'text':text,
                             'policy':{'mode':mode,'limit':budget}})
                public_calls += 2
    for case in corpus['item_sequences']:
        for mode in ('bytes','tokens'):
            for budget in corpus['budgets']:
                rows.append({'id':f"{case['id']}/{mode}/{budget}", 'operation':'items', 'items':case['items'],
                             'policy':{'mode':mode,'limit':budget}})
                public_calls += 1
    for value in corpus['signed_values']:
        rows.append({'id':f'signed/{value}', 'operation':'signed', 'bytes':value})
        public_calls += 1
    require(len({row['id'] for row in rows}) == len(rows), 'duplicate public fixture')
    return ('\n'.join(json.dumps(row,ensure_ascii=False,separators=(',',':')) for row in rows)+'\n').encode(), len(rows), public_calls


def capture_builds(args, library, work, report, environment):
    wrapper = work / 'capture_rustc.py'
    wrapper.write_text(
        '#!/usr/bin/python3\nimport json,os,sys\nfrom pathlib import Path\n'
        'args=sys.argv[2:]\n'
        "if '--crate-name' in args and args[args.index('--crate-name')+1] in ('codex_utils_output_truncation','codex_protocol'):\n"
        "    crate=args[args.index('--crate-name')+1]\n"
        "    externs=dict(args[i+1].split('=',1) for i,arg in enumerate(args) if arg=='--extern')\n"
        "    output=Path(os.environ['HIA_OUTPUT_TEXT_CAPTURE'])\n"
        "    if crate=='codex_protocol':output=output.with_name(output.stem+'-protocol.json')\n"
        "    with output.open('x') as f:json.dump({'compiler':sys.argv[1],'argv':args,'externs':externs},f,indent=2)\n"
        'os.execv(sys.argv[1],sys.argv[1:])\n')
    wrapper.chmod(0o755)
    report['capture_wrapper_sha256'] = sha(wrapper)
    builds = {}
    report['cargo_builds'] = builds
    artifact_inputs = {}
    for label in ('reference','native'):
        current = environment.copy()
        current['RUSTC_WORKSPACE_WRAPPER'] = str(wrapper)
        current['HIA_OUTPUT_TEXT_CAPTURE'] = str(work / (label + '-rustc.json'))
        current['CARGO_TARGET_DIR'] = str(args.target_dir/label)
        current['RUSTC'] = args.rustc
        command = [args.cargo, 'build', '--locked', '-p', 'codex-utils-output-truncation', '--message-format=json']
        if label == 'native':
            current['CODEX_HIA_NATIVE_LIB_DIR'] = str(library)
            command += ['--features','codex-utils-output-truncation/hia-native']
        else:
            current.pop('CODEX_HIA_NATIVE_LIB_DIR', None)
        raw = run(command, label+'-cargo', work, report, cwd=ROOT/'codex-rs', environment=current, timeout=1800)
        messages = [json.loads(line) for line in raw.splitlines() if line.startswith(b'{')]
        require(any(m.get('reason') == 'build-finished' and m.get('success') is True for m in messages), 'Cargo did not finish successfully')
        units = [m for m in messages if m.get('reason') == 'compiler-artifact']
        capture = json.loads((work/(label+'-rustc.json')).read_bytes())
        require(Path(capture['compiler']).resolve() == Path(args.rustc).resolve(), 'captured compiler differs')
        require(set(capture['externs']) == {'codex_protocol','codex_utils_string'}, 'owner dependency set changed')
        configs = [capture['argv'][i+1] for i,arg in enumerate(capture['argv']) if arg == '--cfg']
        require(('feature="hia-native"' in configs) == (label == 'native'), 'native/default compiler feature state differs')
        def unit(name, exact_dependency=None):
            matches = [m for m in units if m['target']['name'] == name
                       and any(p.endswith('.rlib') for p in m['filenames'])
                       and (exact_dependency is None or exact_dependency in m['filenames'])]
            require(len(matches) == 1, 'Cargo artifact is missing or ambiguous: ' + name)
            row = matches[0]
            paths = [p for p in row['filenames'] if p.endswith('.rlib')]
            require(len(paths) == 1, 'Cargo library is ambiguous: ' + name)
            return row, paths[0]
        owner, owner_path = unit('codex_utils_output_truncation')
        string, string_path = unit('codex_utils_string', capture['externs']['codex_utils_string'])
        protocol, protocol_path = unit('codex_protocol', capture['externs']['codex_protocol'])
        protocol_capture_path = work/(label+'-rustc-protocol.json')
        if not protocol_capture_path.exists():
            require(label == 'native' and protocol_path == builds['reference']['dependencies']['codex_protocol'],
                    'uncaptured protocol does not match the unchanged reference Cargo artifact')
            protocol_capture_path = work/'reference-rustc-protocol.json'
        protocol_capture = json.loads(protocol_capture_path.read_bytes())
        require(Path(protocol_capture['compiler']).resolve() == Path(args.rustc).resolve(),
                'captured protocol compiler differs')
        protocol_args = protocol_capture['argv']
        require(protocol_args[protocol_args.index('--crate-name')+1] == 'codex_protocol',
                'captured protocol crate differs')
        extra = [protocol_args[i+1].split('=',1)[1] for i,arg in enumerate(protocol_args)
                 if arg == '-C' and protocol_args[i+1].startswith('extra-filename=')]
        require(len(extra) == 1, 'protocol Cargo filename suffix is missing or ambiguous')
        actual_protocol = Path(protocol_args[protocol_args.index('--out-dir')+1])/('libcodex_protocol'+extra[0]+'.rlib')
        require(str(actual_protocol) == protocol_path, 'protocol capture and owner dependency are crossed')
        _, serde_json = unit('serde_json', protocol_capture['externs']['serde_json'])
        require(owner['features'] == (['hia-native'] if label == 'native' else []), 'owner feature set differs')
        require(('hia-native' in string['features']) == (label == 'native'), 'original/native string dependency differs')
        require(capture['externs']['codex_protocol'] in protocol['filenames']
                and capture['externs']['codex_utils_string'] in string['filenames'],
                'Cargo/captured metadata-library pair differs')
        dependencies = {'codex_protocol':protocol_path,'codex_utils_string':string_path}
        files = []
        for row in units:
            for name in row['filenames']:
                path = Path(name)
                require(path.is_file(), 'Cargo declared a missing artifact: ' + name)
                current_sha = sha(path)
                previous = artifact_inputs.get(name)
                require(previous is None or previous == current_sha, 'previous Cargo artifact was replaced: ' + name)
                artifact_inputs[name] = current_sha
                files.append({'path':name,'bytes':path.stat().st_size,'sha256':current_sha})
        dirs = [capture['argv'][i+1] for i,arg in enumerate(capture['argv']) if arg == '-L']
        for input_path in (work/(label+'-rustc.json'), protocol_capture_path):
            current_sha = sha(input_path)
            require(str(input_path) not in artifact_inputs or artifact_inputs[str(input_path)] == current_sha,
                    'captured compiler invocation changed')
            artifact_inputs[str(input_path)] = current_sha
            files.append({'path':str(input_path),'bytes':input_path.stat().st_size,'sha256':current_sha})
        builds[label] = {'capture':capture,'protocol_capture':protocol_capture,
                         'target_dir':current['CARGO_TARGET_DIR'],
                         'protocol_capture_path':str(protocol_capture_path),'dependencies':dependencies,
                         'owner':owner_path,'serde_json':serde_json,
                         'search_paths':dirs,'units':units,'files':files}
    return builds, artifact_inputs


def verify(args, report):
    library = args.library_dir.resolve(strict=True)
    native_inputs(library/'network_host.so', ROOT/'hia/network_host.hepta', args.build_profile, report)
    flag, count = {'full-native40': ('full40_manifest_verified', 40),
                   'full-native41': ('full41_manifest_verified', 41),
                   'full-native42': ('full42_manifest_verified', 42),
                   'full-native43': ('full43_manifest_verified', 43),
                   'full-native44': ('full44_manifest_verified', 44)}[args.build_profile]
    require(report['native_build'][flag] is True
            and report['native_build']['module_count'] == count, 'complete requested native build required')
    bind(Path(__file__), report)
    bind(ROOT/'hia/tests/test_assistant_text_abi.py', report)
    contract = json.loads(bind(ROOT/'hia/output_text_helpers_buffer_contract.json', report, CONTRACT_SHA))
    require(contract['schema'] == 'codex.hia.output-text-helpers-buffer-contract.v1'
            and contract['entry_profile'] == 'borrowed-buffers-u32-v1'
            and contract['source_frame']['bytes'] == 64 and contract['reply']['bytes'] == 96,
            'output-text ABI contract differs')
    bind(ROOT/contract['source_path'],report,contract['source_sha256'])
    authority = json.loads(bind(ROOT/contract['authority']['path'],report,AUTHORITY_SHA))
    raw = authority['utf8'].encode()
    require(authority['revision'] == ORIGINAL_REVISION and authority['tree'] == ORIGINAL_TREE
            and authority['source_path'] == 'codex-rs/utils/output-truncation/src/lib.rs'
            and len(raw) == authority['bytes'] and digest(raw) == authority['sha256'] == ORIGINAL_SHA
            and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == authority['git_blob'],
            'complete published original source differs')
    current = bind(ROOT/authority['source_path'],report).decode()
    original_tokens = default_tokens(authority['utf8'])
    require(default_tokens(current) == original_tokens, 'the complete default Rust owner changed')
    report['original_source'] = {key:authority[key] for key in ('revision','tree','source_path','git_blob','sha256','bytes')}
    report['default_production_token_count'] = len(original_tokens)
    report['default_production_tokens_sha256'] = digest(json.dumps(original_tokens,separators=(',',':')).encode())
    corpus = json.loads(bind(ROOT/contract['corpus']['path'],report,CORPUS_SHA))
    require(corpus['schema'] == 'codex.hia.output-text-helpers-inputs.v1'
            and len(corpus['valid_frames']) == 38 and len(corpus['invalid_frames']) == 44, 'frozen raw cases differ')
    observer = bind(ROOT/'hia/tests/output_text_helpers_observer.rs',report)
    for path in (ROOT/'codex-rs/utils/output-truncation').rglob('*.rs'):
        bind(path,report)
    require(recheck_inputs(report), 'native or source input changed before raw calls')
    raw_frames(library,corpus,report,module='output_text_helpers')
    require(report['native_calls'] == 1224, 'not all original raw controls ran')
    work = args.report.parent / (args.report.stem+'-evidence')
    work.mkdir(mode=0o700)
    original = work/'original_lib.rs';original.write_bytes(raw)
    observer_path = work/'observer.rs';observer_path.write_bytes(observer)
    inputs, observations, public_calls = expanded_inputs(corpus)
    require(public_calls == 1547, 'not all frozen public cases were selected')
    (work/'input.jsonl').write_bytes(inputs)
    before = source_inventory();dump(work/'SOURCE_INVENTORY.json',before)
    report['physical_source_inventory'] = {'entries':len(before),'sha256':sha(work/'SOURCE_INVENTORY.json')}
    environment = os.environ.copy()
    for name in ('RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','CODEX_HIA_SIMILAR_POLICY_CONFIG'):
        environment.pop(name,None)
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    environment['CARGO_INCREMENTAL'] = '0'
    environment['CARGO_BUILD_JOBS'] = '2'
    environment['CARGO_PROFILE_DEV_DEBUG'] = '0'
    environment['CARGO_PROFILE_TEST_DEBUG'] = '0'
    args.rustc = str(Path(shutil.which(args.rustc)).resolve(strict=True))
    args.cargo = shutil.which(args.cargo)
    require(args.cargo is not None, 'Cargo is unavailable')
    report['rustc'] = {'path':args.rustc,'sha256':sha(args.rustc),
                       'version':run([args.rustc,'-Vv'],'rustc-identity',work,report,timeout=30).decode()}
    require(report['rustc']['version'].startswith('rustc 1.96.1 '), 'wrong original Rust toolchain')
    builds, artifacts = capture_builds(args,library,work,report,environment)
    reference = work/'liboutput_reference.rlib'
    command = [args.rustc,'--edition=2024','--crate-name','output_reference','--crate-type','rlib',str(original),'-o',str(reference)]
    for name,path in builds['reference']['dependencies'].items():
        command += ['--extern',name+'='+path]
    for directory in builds['reference']['search_paths']:
        command += ['-L',directory]
    run(command,'complete-original-owner',work,report,environment=environment,timeout=180)
    outputs = []
    for label in ('reference','native'):
        build = builds[label]
        owner = str(reference) if label == 'reference' else build['owner']
        binary = work/(label+'-observer')
        command = [args.rustc,'--edition=2024','--crate-name','output_text_observer',str(observer_path),
                   '--extern','output_owner='+owner,'--extern','codex_protocol='+build['dependencies']['codex_protocol'],
                   '--extern','serde_json='+build['serde_json'],'-o',str(binary)]
        for directory in build['search_paths']:
            command += ['-L',directory]
        run(command,label+'-observer-compile',work,report,environment=environment,timeout=180)
        output = run([str(binary)],label+'-observer',work,report,environment=environment,timeout=300,stdin=inputs)
        require(len(output.splitlines()) == observations, 'observer omitted public cases: ' + label)
        outputs.append(output)
    require(outputs[0] == outputs[1], 'native public results differ from the complete original Rust owner')
    require(original.read_bytes() == raw and observer_path.read_bytes() == observer
            and (work/'input.jsonl').read_bytes() == inputs, 'oracle source or fixture changed')
    require(source_inventory() == before, 'physical source inventory changed')
    require(all(sha(path) == value for path,value in artifacts.items()), 'Cargo artifacts changed after consumers')
    require(recheck_inputs(report), 'native/source inputs changed during qualification')
    report.update(public_calls=public_calls, observations=observations, original_behavior_equal=True,
                  original_output_sha256=digest(outputs[0]), output_bytes=len(outputs[0]),
                  complete_source_inventory_unchanged=True, cargo_artifacts_unchanged=True,
                  evidence_directory=str(work), required_cases_skipped=0)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library-dir',type=Path,required=True)
    parser.add_argument('--build-profile',choices=['full-native40','full-native41', 'full-native42', 'full-native43', 'full-native44'],default='full-native40')
    parser.add_argument('--target-dir',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--rustc',default=os.environ.get('RUSTC','rustc'))
    parser.add_argument('--cargo',default='cargo')
    args=parser.parse_args()
    args.report=args.report.resolve();args.target_dir=args.target_dir.resolve()
    require(not args.report.exists() and not args.target_dir.exists(),'use new report and Cargo target paths')
    require(not args.report.is_relative_to(ROOT) and not args.target_dir.is_relative_to(ROOT),'outputs must be outside the source')
    args.report.parent.mkdir(parents=True,exist_ok=True)
    report={'schema':'codex.hia.output-text-helpers-qualification.v1','passed':False,'commands':[], 'calls':[],
            'whole_product_qualified':False,'allocation_failure_timing_qualified':False,
            'scope':'Complete published original Rust owner/default dependencies and actual HIA production owner; raw frame and reply refusal controls are separate evidence.'}
    try:
        verify(args,report);report['passed']=True
    except BaseException as error:
        report['error']=f'{type(error).__name__}: {error}'
        raise
    finally:
        if 'inputs' in report:
            report['inputs_unchanged_after_calls']=recheck_inputs(report)
            report['passed'] &= report['inputs_unchanged_after_calls']
        dump(args.report,report)
    print(json.dumps({key:report[key] for key in ('passed','native_calls','public_calls','original_behavior_equal')}))


if __name__=='__main__':
    main()
