"""Metadata-only validation of already returned discovery artifacts; no service calls."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def sha(data):
    return hashlib.sha256(data).hexdigest()

def create(name, data):
    path = ROOT / name
    with path.open('xb') as handle:
        handle.write(data)
    assert path.read_bytes() == data
    return {'path': str(path), 'bytes': len(data), 'sha256': sha(data)}

def main():
    raw = json.loads((ROOT / 'HIA_MANIFEST_READ.tool.json').read_text())
    envelope = raw['structuredContent']
    assert envelope['status'] == 'completed' and not raw.get('isError')
    document = envelope['result']
    assert document['next_cursor'] is None
    data = document['content'].encode('utf-8')
    assert sha(data) == document['artifact']['sha256']
    manifest = json.loads(data)
    artifacts = {'manifest': create('HIA_MANIFEST.original.json', data)}
    catalogue = manifest['catalog_sha256']
    pages = json.loads((ROOT / 'HIA_BACKEND_LANGUAGE_REGISTRY_PAGE0.tool.json').read_text())
    assert len(pages) == 3
    decoded = {}
    for page in pages:
        assert page['status'] == 'fulfilled'
        value = page['value']
        kind = value['kind']
        tool = value['result']
        reply = tool['structuredContent']
        assert reply['status'] == 'completed' and not tool.get('isError')
        result = reply['result']
        assert result['next_cursor'] is None
        assert value['request']['catalog_sha256'] == catalogue
        expected = (manifest['profile_manifests']['backend'] if kind == 'backend'
                    else manifest['resources']['core_language' if kind == 'language' else 'schema_registry'])
        assert expected == value['request']['artifact'] == result['artifact']
        contents = result['content'].encode('utf-8')
        assert sha(contents) == expected['sha256']
        suffix = '.md' if kind == 'language' else '.json'
        artifacts[kind] = create('HIA_' + kind.upper() + '.original' + suffix, contents)
        decoded[kind] = contents.decode() if kind == 'language' else json.loads(contents)
    backend, registry = decoded['backend'], decoded['registry']
    assert backend['catalog_sha256'] == catalogue
    assert backend['implementation'] == manifest['installation']
    opcodes = registry['instruction_catalog']
    assert set(backend['opcodes']) == {x['name'] for x in opcodes['instructions']}
    assert backend['core_schemas'] == [x['schema'] for x in registry['primitive']]
    assert not any(x in opcodes['types'] for x in ('f32', 'f64', 'float32', 'float64'))
    lines = decoded['language'].splitlines()
    needles = ['all three versions', 'These targets admit primitive v1',
               'AArch64 and RV64 v8 emission', 'floats and 32-bit word models',
               'full_seven_deliverables_complete']
    excerpts = {needle: [{'line': i+1, 'text': line} for i, line in enumerate(lines) if needle in line]
                for needle in needles}
    result = {
        'schema': 'repo-audit.saved-hia-discovery-completeness.v1',
        'passed_metadata_identity_checks': True,
        'catalog_sha256': catalogue,
        'all_four_documents_complete_next_cursor_null': True,
        'profiles_are_from_one_manifest_and_installation': True,
        'artifacts': artifacts,
        'installation': manifest['installation'],
        'backend_profile': backend['profile'],
        'target': backend['target'],
        'external_abi': backend['external_abi'],
        'opcodes': backend['opcodes'],
        'types': opcodes['types'],
        'instruction_catalog_sha256_separate_domain': opcodes['catalog_sha256'],
        'primitive_schemas': backend['core_schemas'],
        'composite_schemas': [x['schema'] for x in registry['composite_versions']],
        'language_document_excerpts': excerpts,
        'documentation_discrepancies': [
            'Registry includes composite.v4; language prose and version table enumerate only v1/v2/v3.',
            'Language target table broadly says v1-v8 on listed targets, while a later sentence explicitly rejects AArch64/RV64 v8 emission. Installed backend is explicitly direct Linux x86-64; cross-target v8 not inferred.'
        ],
        'new_native_or_compiler_calls': 0,
        'new_service_calls_in_this_verifier': 0,
        'scope': 'Saved discovery bytes and manifest/profile coherence only; no native execution admission or source implementation proof.'
    }
    create('SAVED_DISCOVERY_VERIFICATION.json', (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode())
    print(json.dumps({'passed': True, 'catalog': catalogue, 'opcodes': len(backend['opcodes']), 'artifacts': artifacts}, ensure_ascii=False))

if __name__ == '__main__':
    main()
