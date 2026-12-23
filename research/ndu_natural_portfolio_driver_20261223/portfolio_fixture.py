"""Explicit synthetic original-interface fixture; no natural data or ML imports."""
from copy import deepcopy
import os
from pathlib import Path
from types import SimpleNamespace

from portfolio_driver_sources import POSTERIOR_DRIVER, POSTERIOR_DRIVER_SHA, need, sha

HELPERS = {
    'qualify_bundle.py': '689704926f60e243aa7f8669a76d59d73216d9f2be36c964b2f2297a00034d60',
    'qualify_bank_state.py': 'c9822ec516f615b7bbbef9e43bd49813d1558dec3486f90524c25b4c566a3766',
    'qualify_codec_tree.py': 'dfc6cce19345be9d8041cac270210daeee0910ebdeb3690e1435d90474473d2f',
}


def write(path, raw):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    need(path.parent.resolve() == path.parent and type(raw) is bytes, 'Canonical private fixture file')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        need(stream.write(raw) == len(raw), 'Full synthetic original bytes')
        stream.flush()
        os.fsync(stream.fileno())


def file_descriptor(path, io, with_path=True):
    raw, identity = io.read_original(path, 128 * 1024**2)
    result = dict(bytes=len(raw), sha256=identity['sha256'])
    if with_path:
        result['path'] = str(Path(path).absolute())
    return result


def fixture(root, source_root, closure, old, old_words, modules):
    """Run the pinned posterior conversion on mock ZIP/audit only, then seal it."""
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    io = modules['io']
    for name in ('audit_codec', 'audit_tree', 'audit_state', 'audit_bank'):
        old.load_module(name, old.READER / (name + '.py'), old_words['reader/' + name + '.py'])
    helper_words = {}
    for name in ('qualify_codec_tree.py', 'qualify_bank_state.py', 'qualify_bundle.py'):
        raw, _identity = old.read_file(old.READER / name)
        need(sha(raw) == HELPERS[name], 'Pinned original standard-library fixture source')
        helper_words[name] = raw
        write(root / 'fixture_sources' / name, raw)
        old.load_module(name[:-3], old.READER / name, raw)
    factory = old.load_module('qualify_law_driver', old.BINDING / 'qualify_law_driver.py',
                             old_words['binding/qualify_law_driver.py'])
    args, audit, files = factory.fixture(root, 'train', source_root)
    prior = old.load_module('posterior_driver', POSTERIOR_DRIVER / 'posterior_driver.py',
                            old_words['driver/posterior_driver.py'])
    prior_args = SimpleNamespace(**{**vars(args), 'source_manifest_sha256': POSTERIOR_DRIVER_SHA,
                                   'output': root / 'posterior_result'})
    converted = prior.run(prior_args)
    need(converted['passed'] is True, 'Synthetic old conversion completed all original batches')
    gate = modules['posterior_gate'].verify_complete(prior_args.output, POSTERIOR_DRIVER_SHA,
                                                    args.audit_sha256, args.archive_sha256, 0)
    need(gate['batches'] == 7 and [b['selected_checkpoint_index'] for b in converted['batches']]
         == [0, 1, 2, 3, 4, 0, 3], 'All proposals and the rejected-last-proposal fixture')
    write(root / 'OLD_COMPLETE_GATE.json', io.canonical(gate))
    stdout = root / 'posterior_first.execute.stdout.original.txt'
    stderr = root / 'posterior_first.execute.stderr.original.txt'
    write(stdout, io.canonical({key: converted[key] for key in ('passed', 'arm', 'mode', 'progress')}))
    write(stderr, b'')
    receipt = dict(archive_sha256=args.archive_sha256, audit_sha256=args.audit_sha256,
        error=None, returncode=0, source_manifest_sha256=POSTERIOR_DRIVER_SHA, wall_seconds=0.0,
        original_logs={path.name: file_descriptor(path, io, False) for path in (stdout, stderr)})
    process = root / 'posterior_first.execute.EXECUTION.private.json'
    write(process, io.canonical(receipt))
    spec = dict(schema='fixed-generator-original-portfolio-inputs-v1', arm='phase_trainable',
        archive=file_descriptor(args.archive, io), audit=file_descriptor(args.audit, io),
        posterior_root=str(prior_args.output), process=file_descriptor(process, io),
        stdout=file_descriptor(stdout, io), stderr=file_descriptor(stderr, io),
        posterior_manifest=file_descriptor(prior_args.output / 'OUTPUT_MANIFEST.json', io, False),
        posterior_terminal=file_descriptor(prior_args.output / 'TERMINAL.private.json', io, False),
        posterior_result=file_descriptor(prior_args.output / 'RESULT.private.json', io, False))
    write(root / 'FIXTURE_SCOPE.json', io.canonical(dict(
        schema='fixed-generator-portfolio-driver-synthetic-fixture-scope-v1',
        original_science_ZIP_and_numeric_audit_mocked=True,
        original_runtime_process_receipt_mocked=True, old_conversion_called_in_this_process=True,
        no_actual_separate_old_CLI_process_claimed=True, complete_old_output_gate_executed=True,
        existing_21_generator_sources_read_as_bytes_only=True, natural_bank_or_outcome_read=False,
        checkpoint_retained_index=3, rejected_last_proposal_index=4)))
    path = root / 'INPUT_SPECIFICATION.private.json'
    raw = io.canonical(spec); write(path, raw)
    return SimpleNamespace(inputs=path, inputs_sha256=sha(raw), source_manifest_sha256=closure,
                           output=root.parent / 'complete'), spec, helper_words, audit, files


def altered(args, spec, root, io, *, mutate=None, output=None):
    value = deepcopy(spec)
    if mutate is not None:
        mutate(value)
    raw = io.canonical(value)
    path = root / 'INPUT_SPECIFICATION.private.json'
    write(path, raw)
    return SimpleNamespace(**{**vars(args), 'inputs': path, 'inputs_sha256': sha(raw),
                             'output': output if output is not None else root / 'result'}), value


def replay_graph_words(baseline_root, rows, io):
    """Control-flow fixture only; never relabel copied words as a fresh solve."""
    names = ('ORIGINAL_TREES.private.json', 'SOLVER_MODEL.private.json', 'BASELINE.private.json',
             'FREE.private.json', 'HARD_ZERO.private.json', 'BINDING.private.json')
    words = {('graphs/graph_%02d/' % index) + name:
             io.read_original(baseline_root / ('graphs/graph_%02d/' % index) / name, 6 * 1024**2)[0]
             for index in range(5) for name in names}
    def replay(_spec, _audit, _audit_sha, _bundle, _checkpoints, _prior, _modules, output, progress):
        for name, raw in words.items():
            output.write(name, raw, 6 * 1024**2)
        progress.update(pending=None, original_trees_preserved=40, posterior_graphs_reconstructed=5,
                        solver_results_preserved=10, graphs_completed=5)
        return deepcopy(rows)
    return replay
