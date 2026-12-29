"""Explicit completion of byte-copy preparation after retained newline failure.
Existing identical copies are only reread; new files are create-only.
Never import a candidate or execute arithmetic qualification.
"""
from pathlib import Path
import ast
import hashlib
import json
import os

WORK = Path('/workspace/scratch/29c21622cfa1')
ROOT = WORK / 'ndu_text_q13_hia_source_v1'
REF = WORK / 'root_direct_shared_text_construct_v2'
RAW = WORK / 'root_direct_text_boundary_actual_v1/original/science'
BRIDGE = WORK / 'ndu_text_q13_hia_bridge_v1'
HIA = WORK / 'root_text_q24_hia_feasibility_v1'

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def write(rel, raw):
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        if p.read_bytes() != raw:
            raise ValueError('existing preparation copy differs; never overwrite')
        return {'path': rel, **pin(raw)}
    with p.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    if p.read_bytes() != raw:
        raise IOError('full preparation byte readback')
    return {'path': rel, **pin(raw)}

def put(rel, value):
    return write(rel, (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode())

def decode_log(name):
    raw = (HIA / name).read_bytes()
    top = json.loads(raw)
    if 'response' in top:
        wrapped = top['response']
        x = json.loads(next(y['text'] for y in wrapped['content'] if y['type'] == 'text'))
        if 'structuredContent' in wrapped and wrapped['structuredContent'] != x:
            raise ValueError('tool text / structured result differs')
        result = x['result']
    else:
        x = json.loads(next(y['text'] for y in top['content'] if y['type'] == 'text'))
        stream = x['stdout']
        if 'bytes_hex' in stream and bytes.fromhex(stream['bytes_hex']) != stream['text'].encode():
            raise ValueError('full log text / bytes differs')
        result = json.loads(stream['text'])['response']['result']
    if result.get('next_cursor') is not None:
        raise ValueError('document is not complete')
    content = result['content'].encode()
    if hashlib.sha256(content).hexdigest() != result['artifact']['sha256']:
        raise ValueError('decoded artifact full SHA mismatch')
    return content, {'tool_original': str(HIA / name), **pin(raw), 'artifact': result['artifact']}

def main():
    inputs, documents = [], []
    manifest_raw = (REF / 'first_reference_v2/FILE_MANIFEST.json').read_bytes()
    manifest = json.loads(manifest_raw)
    admission = json.loads((REF / 'root_actual_v2/ROOT_ADMISSION.json').read_bytes())
    if pin(manifest_raw) != admission['manifest'] or admission['full_members'] != manifest['members']:
        raise ValueError('actual reference manifest identity')
    for row in manifest['members']:
        src = REF / 'first_reference_v2' / row['path']
        raw = src.read_bytes()
        if pin(raw) != {k: row[k] for k in ('bytes', 'sha256')}:
            raise ValueError('upstream original differs')
        copied = write('inputs/reference/' + row['path'], raw)
        inputs.append({**copied, 'source_path': str(src), 'role': 'saved_reference_original'})
    copied = write('inputs/reference/FILE_MANIFEST.json', manifest_raw)
    inputs.append({**copied, 'source_path': str(REF / 'first_reference_v2/FILE_MANIFEST.json'), 'role': 'original_manifest'})
    for src in sorted((REF / 'root_actual_v2').iterdir()):
        copied = write('inputs/reference_control/' + src.name, src.read_bytes())
        inputs.append({**copied, 'source_path': str(src), 'role': 'original_reference_process_control'})
    tree = ast.parse((REF / 'source.py').read_text())
    pins = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'PINS' for t in node.targets):
            pins = ast.literal_eval(node.value)
    if type(pins) is not dict or len(pins) != 4:
        raise ValueError('exact upstream four-RAW lock')
    for name, (size, sha) in pins.items():
        src = RAW / name
        data = src.read_bytes()
        if pin(data) != {'bytes': size, 'sha256': sha}:
            raise ValueError('original RAW identity differs')
        copied = write('inputs/raw/' + name, data)
        inputs.append({**copied, 'source_path': str(src), 'role': 'previously_released_development_saved_words'})
    for rel, src in [
        ('read_documents/CONSTRUCT_V2_SOURCE.original.txt', REF / 'source.py'),
        ('read_documents/CONSTRUCT_V2_PROTOCOL.original.md', REF / 'PROTOCOL_ZH.md'),
        ('read_documents/BRIDGE_THEORY.original.md', BRIDGE / 'THEORY_ZH.md'),
        ('read_documents/BRIDGE_HANDOFF.original.json', BRIDGE / 'HANDOFF.json'),
        ('read_documents/BRIDGE_OPERATION_PLAN.original.json', BRIDGE / 'source_design/OPERATION_PLAN.json'),
        ('read_documents/HIA_MANIFEST.original.json', HIA / 'MANIFEST.content.original.json'),
        ('read_documents/SCALAR_VALIDATION_PROFILE.original.json', HIA / 'SCALAR_VALIDATION_PROFILE.content.original.txt'),
        ('read_documents/TARGET_PROFILE.original.json', HIA / 'TARGET_PROFILE.content.original.txt'),
        ('read_documents/COMPILER_PROFILE.original.json', HIA / 'COMPILER_PROFILE.content.original.txt'),
        ('read_documents/CORE_LANGUAGE.original.txt', BRIDGE / 'source_notes/CORE_LANGUAGE.returned.txt'),
        ('read_documents/ASSEMBLY_GRAMMAR.original.txt', BRIDGE / 'source_notes/HIA_ASSEMBLY.complete.returned.txt'),
        ('read_documents/BACKEND_PROFILE.original.txt', BRIDGE / 'source_notes/BACKEND_PROFILE.returned.txt'),
    ]:
        documents.append({**write(rel, src.read_bytes()), 'source_path': str(src)})
    pages = []
    for name in ['SCALAR_CALL_VALIDATION_GUIDE_LOGS.original.json', 'SCALAR_CALL_VALIDATION_GUIDE_PAGE2_LOGS_000.original.json']:
        top = json.loads((HIA / name).read_bytes())
        normal = json.loads(next(t['text'] for t in top['content'] if t['type'] == 'text'))
        result = json.loads(normal['stdout']['text'])['response']['result']
        pages.append(result)
    if pages[0]['next_cursor'] is None or pages[1]['next_cursor'] is not None or pages[0]['artifact'] != pages[1]['artifact']:
        raise ValueError('exact two-page artifact chain')
    guide = b''.join(p['content'].encode() for p in pages)
    hmanifest = json.loads((HIA / 'MANIFEST.content.original.json').read_bytes())
    if pin(guide)['sha256'] != hmanifest['resources']['scalar_call_validation_guide']['sha256']:
        raise ValueError('full validation guide concatenation identity')
    documents.append({**write('read_documents/SCALAR_CALL_VALIDATION_GUIDE.original.txt', guide),
                      'sources': [str(BRIDGE / 'source_notes/SCALAR_CALL_VALIDATION_GUIDE.returned.txt'),
                                  str(HIA / 'SCALAR_CALL_VALIDATION_GUIDE_PAGE2.content.original.txt')]})
    for name, output in [('LANGUAGE_CATALOG_V9_START.original.json', 'CORE_V9_OPCODE_CATALOG.original.json'),
                         ('WORKLOAD_SCHEMA_LOGS.original.json', 'WORKLOAD_SCHEMA.original.json'),
                         ('SCALAR_VALIDATION_PROFILE_LOGS_000.original.json', 'SCALAR_VALIDATION_PROFILE.artifact.json'),
                         ('TARGET_PROFILE_LOGS_000.original.json', 'TARGET_PROFILE.artifact.json'),
                         ('COMPILER_PROFILE_LOGS_000.original.json', 'COMPILER_PROFILE.artifact.json')]:
        data, origin = decode_log(name)
        documents.append({**write('read_documents/' + output, data), 'origin': origin})
    put('contracts/INPUT_LOCK.json', {'schema': 'ndu.text-q13-hia.saved-input-lock.v1',
        'members': inputs, 'original_reference_result_sha256': admission['result']['sha256'],
        'data_scope': 'two already exposed development rows, four saved text positions, 94 classes; no new target/source access',
        'copying_saved_bytes_is_not_quantization_or_new_reference_execution': True})
    put('contracts/DOCUMENT_PINS.json', {'schema': 'ndu.text-q13-hia.document-pins.v1', 'members': documents,
        'read_as_text_only': True, 'HIA_calls_by_this_preparation': 0})
    put('preparation/INPUT_PREPARATION_REPORT.json', {'status': 'SOURCE_ONLY_BYTE_COPY_COMPLETED_AFTER_EXPLICIT_PREPARATION_FAILURE',
        'input_members': len(inputs), 'input_bytes': sum(x['bytes'] for x in inputs),
        'document_members': len(documents), 'document_bytes': sum(x['bytes'] for x in documents),
        'candidate_imports': 0, 'quantizer_calls': 0, 'Core_execution_calls': 0,
        'model_codec_HIA_target_calls': 0, 'upstream_originals_modified': False})
    print(json.dumps({'input_members': len(inputs), 'document_members': len(documents), 'candidate_calls': 0}))

if __name__ == '__main__':
    main()
