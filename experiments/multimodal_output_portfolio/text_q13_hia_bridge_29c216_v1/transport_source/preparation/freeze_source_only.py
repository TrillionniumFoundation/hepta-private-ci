"""Hash documents and AST-compile the unexecuted splitter, never import it."""
from pathlib import Path
import ast
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PACKAGE = Path('/workspace/scratch/29c21622cfa1/ndu_text_q13_hia_source_v1')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (ROOT / name).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if (ROOT / name).read_bytes() != raw:
        raise IOError('whole source metadata readback')
    return {'path': name, **pin(raw)}


def main():
    if (ROOT / 'SOURCE_MANIFEST.json').exists() or (ROOT / 'HANDOFF.json').exists():
        raise ValueError('source freeze create-only')
    original = []
    for name in ('SOURCE_MANIFEST.json', 'source/qualification.py', 'source/q13_io.py',
                 'read_documents/WORKLOAD_SCHEMA.original.json'):
        raw = (SOURCE_PACKAGE / name).read_bytes()
        original.append({'path': str(SOURCE_PACKAGE / name), **pin(raw)})
    if original[0]['sha256'] != 'b039e4988c779493c317dec59a6b41eb959e3f369c22141c0e13ead0a17b6871':
        raise ValueError('old qualifier changed')
    save('SOURCE_PINS.json', {'schema': 'ndu.q13.fixed-split.source-pins.v1', 'members': original,
                             'read_scope': 'frozen writer/schema only; no actual workload or result read'})
    save('ACTUAL_BINDING.template.json', {
        'schema': 'ndu.text-q13-hia.fixed-workload-transport-binding.v1',
        'qualification_source_manifest': {k: original[0][k] for k in ('bytes', 'sha256')},
        'qualification_result': {'path': None, 'bytes': None, 'sha256': None},
        'qualification_receipt': {'path': None, 'bytes': None, 'sha256': None},
        'workloads': [{'row': i, 'file': {'path': None, 'bytes': None, 'sha256': None}} for i in range(2)]})
    records = []
    for file in sorted(ROOT.rglob('*.py')):
        raw = file.read_bytes()
        tree = ast.parse(raw, filename=str(file))
        compile(tree, str(file), 'exec')
        records.append({'path': file.relative_to(ROOT).as_posix(), **pin(raw)})
    # Counts of fixed serialization-source literals only. No case is constructed.
    fragments = ['{"arguments":[', '],"expected":{"status":"returned","values":[',
                 ']},"function":"text_q13"}']
    top = ['{"cases":[', '],"repetitions":1,"schema":"hepta.hia.agent.workload.v1","warmup_iterations":0}\n']
    fragment_sizes = [len(x.encode('ascii')) for x in fragments]
    top_sizes = [len(x.encode('ascii')) for x in top]
    if fragment_sizes != [14, 44, 25] or sum(top_sizes) != 90:
        raise ValueError('serialization literal-length derivation')
    save('STATIC_REVIEW.json', {'schema': 'ndu.q13.fixed-split.static.v1', 'AST_compile_only': records,
        'serialization_source_literal_sizes': fragment_sizes, 'top_literal_sizes': top_sizes,
        'case_fixed_bytes_including_five_integer_commas': 88,
        'generic_case_max_bytes': 228, 'generic_full_376_max_bytes': 86193,
        'generic_split_188_max_bytes': 43141, 'generic_split_base64_max_characters': 57524,
        'bridge_case_max_bytes': 204, 'bridge_full_376_max_bytes': 77169,
        'bridge_split_188_max_bytes': 38629,
        'actual_workload_generation_or_reads': 0, 'splitter_calls': 0, 'qualification_or_quantizer_calls': 0,
        'Core_HIA_model_codec_target_calls': 0, 'new_samples': 0,
        'old_97_member_source_modified': False})
    members = []
    for file in sorted(ROOT.rglob('*')):
        if file.is_file():
            if file.is_symlink(): raise ValueError('regular source files only')
            members.append({'path': file.relative_to(ROOT).as_posix(), **pin(file.read_bytes())})
    mf = save('SOURCE_MANIFEST.json', {'schema': 'ndu.q13.fixed-split.source-manifest.v1',
        'members': members, 'status': 'SOURCE_ONLY_NOT_EXECUTED'})
    hand = save('HANDOFF.json', {'schema': 'ndu.q13.fixed-split.handoff.v1',
        'status': 'FROZEN_SOURCE_ONLY_AWAITING_ROOT_REVIEW_AND_ACTUAL_INPUTS', 'root': str(ROOT),
        'source_manifest': mf, 'members': len(members),
        'splitter': {'path': 'source/split_workloads.py', **pin((ROOT / 'source/split_workloads.py').read_bytes())},
        'entry': 'python -I -B <package>/source/split_workloads.py <ACTUAL_BINDING.json> <NEW_OUTPUT_DIR>',
        'fixed_parts_per_original_row': [[0, 188], [188, 376]], 'output_workloads': 4,
        'total_original_cases': 752, 'new_qualification_samples': 0,
        'author_splitter_qualification_quantizer_Core_HIA_model_calls': 0,
        'CPU_soft_hard_seconds': [10, 15], 'wall_seconds': 30, 'AS_bytes': 256 << 20,
        'output_total_bytes': 16 << 20, 'output_file_count_max': 64,
        'actual_qualification_result_or_new_workload_inputs': None,
        'original_two_376_files_and_97_member_source_unchanged': True,
        'u64_transport': 'Python integers; no JavaScript Number round trip',
        'root_normal_archive_and_HIA_admission_remain_separate': True})
    for file in ROOT.rglob('*'):
        if file.is_file(): file.chmod(0o444)
    print(json.dumps({'manifest': mf, 'handoff': hand, 'members': len(members), 'splitter_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
