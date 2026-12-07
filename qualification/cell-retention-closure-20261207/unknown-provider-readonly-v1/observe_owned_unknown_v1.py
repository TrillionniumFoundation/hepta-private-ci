"""Observe known lost-ACK requests through the installed owned-profile reader.

This never submits, probes guessed IDs, fetches sources, or edits a request
ledger. A matching catalog entry is an unbound observation, never a Save ACK.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time


HELPER = Path('/tmp/hepta-artifact-subset-ca1a-v7.py')
HELPER_SHA = '9ed84ac24f3a903fd3011dfa31571f62fd32d86c391dc0fcadbc46509b51ec6b'
REQUESTS = ('hc-908db0b68208f14cdee9e7ad6bbc8c52c16a0a37',
            'hc-976fb03a1c3e45606fbd2f3c7f0d0f7dcb4efcb2')
OUTPUT = Path('/home/qian-qi/.local/state/hepta-cell-research/owned-unknown-inventory-ca1a-v1.json')


def helper_namespace():
    fd = os.open(HELPER, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_uid != os.geteuid()
                or before.st_nlink != 1 or before.st_size != 19877 or before.st_mode & 0o022):
            raise ValueError('fixed recovery helper identity differs')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            body = stream.read(19878)
        after = os.fstat(fd)
        version = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if version(before) != version(after) or hashlib.sha256(body).hexdigest() != HELPER_SHA:
            raise ValueError('fixed recovery helper bytes changed')
        namespace = dict(__name__='sealed_recovery_source', __file__=str(HELPER))
        exec(compile(body, str(HELPER), 'exec'), namespace)
        return namespace
    finally:
        os.close(fd)


def main():
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError('fixed interpreter with -I -B required')
    if OUTPUT.exists():
        raise ValueError('inspect the original bounded catalog observation')
    os.umask(0o077)
    started = time.monotonic()
    receipt = dict(schema='hepta.known-unknown-owned-profile-observation.v1',
        status='STARTED', request_ids=list(REQUESTS), helper_sha256=HELPER_SHA,
        submission_sent=False, get_request_sent=False, guessed_ids_used=False,
        request_ledger_modified=False, durable_ack_reconstructed=False,
        scientific_result_claimed=False, matches=[], pages=[])
    try:
        module = helper_namespace()
        adapter, pins = module['prepare_adapter'](dict(account='qiqian'))
        from kaggle_jobs import verified_owned_notebook_inventory
        from kaggle_transport import AdapterError
        account = adapter.transport.account()
        username = account['username']
        declared = []
        for request in REQUESTS:
            with adapter.ledger.locked(request):
                original = adapter.ledger.load(request)
                if original.get('submission_state') == 'ACCEPTED':
                    raise ValueError('original request is already accepted; use its bound receipt')
                ref = original.get('notebook_ref')
                if not isinstance(ref, str) or not re.fullmatch(re.escape(username)+r'/[a-z0-9-]+', ref):
                    raise ValueError('original unique expected ref is not authenticated-owned')
                declared.append(dict(request_id=request, expected_ref=ref,
                    match_nonce='hepta-'+request[:18],
                    original_submission_state=original.get('submission_state'),
                    original_kernel_id=original.get('kernel_id'),
                    original_version=original.get('notebook_version')))
        receipt['declared_originals'] = declared
        receipt['fixed_release_pins'] = pins

        class ProfileObservation:
            def call(self, action, values):
                if time.monotonic()-started > 120:
                    raise ValueError('bounded original profile observation time budget exhausted')
                if action != 'list' or values.get('group') != 'PROFILE' or values.get('user') != username:
                    raise ValueError('only the authenticated owner profile read is permitted')
                response = adapter.transport.call(action, values)
                raw = json.dumps(response, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
                kernels = response.get('kernels', []) if isinstance(response, dict) else []
                receipt['pages'].append(dict(index=len(receipt['pages'])+1,
                    response_sha256=hashlib.sha256(raw).hexdigest(),
                    items=len(kernels) if isinstance(kernels, list) else None,
                    exact_public_entries_retained=False))
                if isinstance(kernels, list):
                    for item in kernels:
                        if not isinstance(item, dict):
                            continue
                        ref, title = item.get('ref'), item.get('title')
                        for old in declared:
                            if (ref == old['expected_ref']
                                    or any(isinstance(value, str) and old['match_nonce'] in value for value in (ref, title))):
                                if not isinstance(ref, str) or not re.fullmatch(re.escape(username)+r'/[a-z0-9-]+', ref):
                                    raise ValueError('matching title does not prove an owned actual ref')
                                identifiers = {key: item[key] for key in ('id', 'kernelId', 'kernel_id', 'versionNumber', 'version_number')
                                    if key in item and type(item[key]) in (int, str)}
                                receipt['matches'].append(dict(request_id=old['request_id'],
                                    observed_ref=ref, observed_title=title, identifiers=identifiers,
                                    binding='UNBOUND_CATALOG_CANDIDATE_NOT_SUBMISSION_ACK'))
                return response

        try:
            receipt['inventory_proof'] = verified_owned_notebook_inventory(
                ProfileObservation(), account, observe_redacted=True)
            receipt['status'] = 'CATALOG_OBSERVED_SUBMISSION_STILL_UNBOUND'
        except AdapterError as error:
            receipt.update(status='CATALOG_READ_INCOMPLETE', error=error.as_dict())
    except BaseException as error:
        # Only fixed error messages/types leave the credential-owning process.
        receipt.update(status='OBSERVATION_FAILED', error_type=type(error).__name__)
        if 'AdapterError' in locals() and isinstance(error, AdapterError):
            receipt['error'] = error.as_dict()
        if type(error) is ValueError:
            receipt['local_validation_error'] = str(error)
    finally:
        receipt['wall_seconds'] = time.monotonic()-started
        receipt['source_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        body = (json.dumps(receipt, sort_keys=True, indent=2)+'\n').encode()
        with OUTPUT.open('xb') as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps(dict(status=receipt['status'], pages=len(receipt['pages']),
            matches=len(receipt['matches']), output=str(OUTPUT), bytes=len(body),
            sha256=hashlib.sha256(body).hexdigest(), submission_state_changed=False)), flush=True)


if __name__ == '__main__':
    main()
