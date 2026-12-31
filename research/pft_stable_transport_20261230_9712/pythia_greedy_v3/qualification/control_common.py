"""Real frozen-metadata controls; stop the real runner before its numeric import."""
import ast
from contextlib import contextmanager
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

LOCAL_MODULES = ('run_greedy_replay', 'greedy_io', 'greedy_loader_compat',
                 'greedy_lineage', 'greedy_core', 'prepare_public_inputs')
NUMERIC_MODULES = ('numpy', 'torch', 'transformers', 'safetensors', 'tokenizers')


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def bounded(path, cap=2 << 20):
    with Path(path).open('rb') as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap:
        raise ValueError('qualification_file_cap')
    return raw


class PreNumericImportBoundary(Exception):
    pass


@contextmanager
def source_modules(directory, entry):
    directory = Path(directory).resolve()
    old_path = list(sys.path)
    old_modules = {name: sys.modules.get(name) for name in LOCAL_MODULES}
    for name in LOCAL_MODULES:
        sys.modules.pop(name, None)
    try:
        sys.path.insert(0, str(directory))
        path = directory / (entry + '.py')
        spec = importlib.util.spec_from_file_location(entry, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[entry] = module
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path[:] = old_path
        for name, module in old_modules.items():
            sys.modules.pop(name, None)
            if module is not None:
                sys.modules[name] = module


class Controls:
    def __init__(self, production, work):
        self.production = Path(production)
        self.source = self.production / 'source'
        self.work = Path(work)
        self.assertions_attempted = self.assertions_completed = 0
        self.fixture_counts = {
            'direct_lineage_attempts': 0, 'direct_lineage_returns': 0,
            'direct_lineage_rejections': 0, 'real_perform_attempts': 0,
            'real_perform_preimport_boundaries': 0, 'real_perform_rejections': 0,
            'direct_validate_inputs_attempts': 0, 'direct_validate_inputs_rejections': 0,
            'fixture_copies': 0, 'fixture_files_copied': 0, 'fixture_bytes_copied': 0,
            'static_binding_wiring_checks': 0,
            'nested_subprocesses': 0, 'real_model_or_weight_or_tensor_operations': 0}
        self.cases = []
        self.inputs = json.loads(bounded(self.source / 'prepared/INPUTS.json'))
        self.software = json.loads(bounded(self.source / 'prepared/SOFTWARE_LOCK.json'))
        self.assets = json.loads(bounded(self.source / 'prepared/ORIGINAL_ASSETS_MANIFEST.json'))
        self.protocol = json.loads(bounded(self.source / 'SCIENTIFIC_PROTOCOL.json'))

    def check(self, condition, label):
        self.assertions_attempted += 1
        if not condition:
            raise AssertionError(label)
        self.assertions_completed += 1

    def lineage(self, label, mutate=None, expected=None):
        protocol = copy.deepcopy(self.protocol)
        if mutate is not None:
            mutate(protocol)
        frozen_before = encoded(self.protocol)
        self.fixture_counts['direct_lineage_attempts'] += 1
        row = {'kind': 'direct_real_lineage', 'label': label, 'expected_error': expected}
        self.cases.append(row)
        try:
            with source_modules(self.source / 'science', 'greedy_lineage') as module:
                result = module.verify_preflight_lineage(self.source / 'prepared', protocol,
                    self.inputs, self.software, self.assets)
            self.fixture_counts['direct_lineage_returns'] += 1
            row['returned'] = result
            self.check(expected is None, label + ': rejection required')
            self.check(result['status'] == 'bound_prior_tokenization_evidence'
                       and result['model_compatibility_proven_by_preflight'] is False,
                       label + ': metadata only return scope')
        except ValueError as error:
            self.fixture_counts['direct_lineage_rejections'] += 1
            row['error'] = {'type': type(error).__name__, 'message': str(error)}
            self.check(expected is not None and str(error) == expected,
                       label + ': exact rejection')
        finally:
            self.check(encoded(self.protocol) == frozen_before, label + ': original protocol unmodified')
        return row


    def fixture(self, label):
        target = self.work / label
        target.mkdir(exist_ok=False)
        source = target / 'source'
        freeze = json.loads(bounded(self.source / 'SOURCE_PACK_FREEZE.json'))
        names = sorted(freeze['files']) + ['SOURCE_PACK_FREEZE.json']
        for name in names:
            raw = bounded(self.source / name)
            if name != 'SOURCE_PACK_FREEZE.json':
                self.check(identity(raw) == freeze['files'][name], label + ': copied source identity')
            dest = source / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as stream:
                stream.write(raw)
            self.fixture_counts['fixture_files_copied'] += 1
            self.fixture_counts['fixture_bytes_copied'] += len(raw)
        cache = target / 'cache'
        cache.mkdir()
        config = bounded(source / 'config.json')
        with (cache / 'config.json').open('xb') as stream:
            stream.write(config)
        self.fixture_counts['fixture_files_copied'] += 1
        self.fixture_counts['fixture_bytes_copied'] += len(config)
        self.fixture_counts['fixture_copies'] += 1
        return source, cache, target / 'unused_model_output'

    def perform(self, label, mutate=None, expected=None, source_sha_override=None,
                protocol_sha_override=None):
        source, cache, unused_out = self.fixture(label)
        if mutate is not None:
            mutate(source, cache)
        args = SimpleNamespace(source_manifest=source / 'science/SOURCE_MANIFEST.json',
            source_sha256=source_sha_override or identity(bounded(source / 'science/SOURCE_MANIFEST.json'))['sha256'],
            protocol=source / 'SCIENTIFIC_PROTOCOL.json',
            protocol_sha256=protocol_sha_override or identity(bounded(source / 'SCIENTIFIC_PROTOCOL.json'))['sha256'],
            prepared=source / 'prepared', assets_manifest=source / 'prepared/ORIGINAL_ASSETS_MANIFEST.json',
            model_assets_manifest=source / 'MODEL_LOAD_ASSETS.json', cache=cache, out=unused_out)
        code = bounded(source / 'science/run_greedy_replay.py')
        tree = ast.parse(code)
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'perform']
        self.check(len(functions) == 1, label + ': one real perform definition')
        function = functions[0]
        numeric = [node for node in ast.walk(function)
                   if isinstance(node, ast.Import) and any(
                       alias.name in ('greedy_core',) + NUMERIC_MODULES for alias in node.names)]
        boundary = min(numeric, key=lambda node: node.lineno)
        self.check(isinstance(boundary, ast.Import) and len(boundary.names) == 1
                   and boundary.names[0].name == 'greedy_core'
                   and boundary.names[0].asname is None and boundary in function.body,
                   label + ': stop line is first direct numeric import')
        self.check(not any(name.split('.')[0] in NUMERIC_MODULES for name in sys.modules),
                   label + ': no preexisting numeric module')
        row = {'kind': 'unmodified_real_perform_prefix', 'label': label, 'expected_error': expected,
               'runner_identity': identity(code), 'stop_statement': 'import greedy_core',
               'stop_line': boundary.lineno, 'calls': {}, 'model_loading_qualified': False,
               'sentinel_reached': False}
        self.cases.append(row)
        result = {'phase': 'identity'}
        self.fixture_counts['real_perform_attempts'] += 1
        with source_modules(source / 'science', 'run_greedy_replay') as module:
            target_code = module.perform.__code__
            self.check(Path(target_code.co_filename).resolve() == (source / 'science/run_greedy_replay.py').resolve(),
                       label + ': real function code filename')
            def trace(frame, event, argument):
                if event == 'call' and Path(frame.f_code.co_filename).parent == source / 'science':
                    name = Path(frame.f_code.co_filename).name + ':' + frame.f_code.co_name
                    row['calls'][name] = row['calls'].get(name, 0) + 1
                if frame.f_code is target_code and event == 'line' and frame.f_lineno == boundary.lineno:
                    row['sentinel_reached'] = True
                    row['source_roster_contains_core'] = 'greedy_core.py' in frame.f_locals['source_before']
                    row['config_roster'] = frame.f_locals['asset_before']
                    row['token_prefix_count'] = len(frame.f_locals['prefix_rows'])
                    row['protected_prefix_count'] = len(frame.f_locals['protect_rows'])
                    row['core_not_yet_imported'] = 'greedy_core' not in sys.modules
                    raise PreNumericImportBoundary('completed_real_metadata_prefix_not_model_load')
                return trace
            old_trace = sys.gettrace()
            self.check(old_trace is None, label + ': fresh trace ownership')
            try:
                sys.settrace(trace)
                module.perform(args, result)
                self.check(False, label + ': real perform must not run beyond sentinel')
            except PreNumericImportBoundary:
                self.fixture_counts['real_perform_preimport_boundaries'] += 1
                self.check(expected is None, label + ': rejection required before numeric import')
                required = {'greedy_io.py:source_module_bindings', 'greedy_io.py:read_bound',
                            'greedy_io.py:verify_roster', 'greedy_lineage.py:verify_preflight_lineage',
                            'run_greedy_replay.py:validate_inputs'}
                self.check(required <= set(row['calls']), label + ': complete real metadata chain observed')
                self.check(row['source_roster_contains_core'] and row['core_not_yet_imported']
                           and set(row['config_roster']) == {'config.json'}
                           and row['token_prefix_count'] == 12 and row['protected_prefix_count'] == 32,
                           label + ': source/config/input coverage')
                self.check(result['tokenization_lineage']['status'] == 'bound_prior_tokenization_evidence',
                           label + ': lineage actually returned')
            except ValueError as error:
                self.fixture_counts['real_perform_rejections'] += 1
                row['error'] = {'type': type(error).__name__, 'message': str(error)}
                self.check(expected is not None and str(error) == expected,
                           label + ': exact real-prefix rejection')
                self.check(not row['sentinel_reached'], label + ': fail before numerical import')
            finally:
                sys.settrace(old_trace)
                row['load_counts'] = result.get('load_counts')
                self.check(row['load_counts'] is not None and all(value == 0 for value in row['load_counts'].values()),
                           label + ': every real load counter remains zero')
                self.check(not any(name.split('.')[0] in NUMERIC_MODULES for name in sys.modules),
                           label + ': numeric modules remain absent')
                self.check(not unused_out.exists() and not (cache / 'model.safetensors').exists(),
                           label + ': no model output or checkpoint file')
        return row

    def validate(self, label, mutate_inputs=None, mutate_protocol=None, expected=None):
        inputs, protocol = copy.deepcopy(self.inputs), copy.deepcopy(self.protocol)
        if mutate_inputs is not None:
            mutate_inputs(inputs)
        if mutate_protocol is not None:
            mutate_protocol(protocol)
        self.fixture_counts['direct_validate_inputs_attempts'] += 1
        row = {'kind': 'direct_real_input_validator', 'label': label, 'expected_error': expected}
        self.cases.append(row)
        with source_modules(self.source / 'science', 'run_greedy_replay') as module:
            try:
                module.validate_inputs(inputs, protocol)
                self.check(False, label + ': rejection required')
            except ValueError as error:
                self.fixture_counts['direct_validate_inputs_rejections'] += 1
                row['error'] = {'type': type(error).__name__, 'message': str(error)}
                self.check(str(error) == expected, label + ': real validator exact rejection')



