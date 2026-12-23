"""Explicit synthetic identity records for offline tests; never qualification data."""
import hashlib
import json

import bank_archive as bank
import identity_retention as retention


def copy(value):
    return json.loads(json.dumps(value))


def sha(body):
    return hashlib.sha256(body).hexdigest()


def make(config):
    config = copy(config)
    payloads = {'core/SOURCE_MANIFEST.json': b'{"synthetic_manifest":true}\n',
                'adapter/synthetic_module.py': b'# synthetic source only\n'}
    sources = {n:dict(bytes=len(b),sha256=sha(b)) for n,b in payloads.items()}
    config['core_manifest_sha256'] = sources['core/SOURCE_MANIFEST.json']['sha256']
    entry = b'synthetic-reviewed-entry-only'
    originals = {
        'BANK_MANIFEST.json':dict(name='BANK_MANIFEST.json',bytes=61803,sha256=bank.BANK_SHA),
        'result.json':dict(name='result.json',bytes=51949,sha256=bank.RESULT_SHA)}
    each,remainder = divmod(bank.TOTAL_BYTES-61803-51949,293)
    for number in range(293):
        name = 'synthetic_member_%03d.bin' % number
        originals[name] = dict(name=name,bytes=each+(number<remainder),
                              sha256=sha(('synthetic-identity-'+str(number)).encode()))
    expected = config['environment']
    snapshot = dict(source_files=sources,bank_files=originals,
        entry_source=dict(bytes=len(entry),sha256=sha(entry)),
        core_manifest_sha256=config['core_manifest_sha256'],
        environment=dict(python='3.13.18 synthetic offline fixture',
            packages=expected['packages'],actual_module_versions=expected['packages'],
            module_entry_identities=expected['module_entry_identities'],
            qualification=expected['qualification']))
    proof = dict(schema='natural-private600-identity-proof-v2',status='passed',
        before_complete=True,after_complete=True,before=copy(snapshot),after=copy(snapshot),
        before_details={},after_details={},before_sha256=retention.digest(snapshot),
        after_sha256=retention.digest(snapshot))
    # Tests scope-patch this expected identity; production never accepts it.
    return config,proof,sources,payloads,entry,retention.digest(originals)
