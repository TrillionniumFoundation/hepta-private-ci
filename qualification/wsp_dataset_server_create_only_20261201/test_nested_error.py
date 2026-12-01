"""One targeted admission control; no upload claim, provider, or old test suite."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import unittest

import server_create_only as C
import private_dataset as P
from kaggle_transport import AdapterError
from test_continuation import Fixture, MockTransport, manager

# Exact complete public error body from the stopped read-only HTTP response.
RAW_HTTP_ERROR = b'{"error":{"code":403,"message":"Permission \\u0027datasets.get\\u0027 was denied","status":"PERMISSION_DENIED"}}'
EXPECTED_ERROR_SHA = 'df43bfe05a4a415be217adf87eb635e14f08c0d9f7ab1dcd9378c240161e732b'


class NestedErrorAdmission(unittest.TestCase):
    def test_original_nested_body_and_fail_closed_variants(self):
        self.assertEqual(len(RAW_HTTP_ERROR), 110)
        self.assertEqual(hashlib.sha256(RAW_HTTP_ERROR).hexdigest(), EXPECTED_ERROR_SHA)
        for name, raw, admitted in [
            ('original_complete_body', RAW_HTTP_ERROR, True),
            ('top_level_legacy_fixture', P.canonical(json.loads(RAW_HTTP_ERROR)['error']), False),
            ('missing_error', b'{}', False),
            ('unexpected_container', P.canonical(dict(error=json.loads(RAW_HTTP_ERROR)['error'], other=0)), False),
            ('contradictory_status', P.canonical(dict(error=dict(code=404,
                message="Permission 'datasets.get' was denied", status='PERMISSION_DENIED'))), False),
        ]:
            with self.subTest(shape=name), tempfile.TemporaryDirectory() as td:
                fixture = Fixture(td)
                fixture.error_raw = raw
                fixture.state['events'][1]['response'].update(bytes=len(raw), sha256=P.digest(raw))
                fixture.refresh()
                transport = MockTransport(fixture)
                instance = manager(fixture, transport)
                with instance.locked():
                    if admitted:
                        original_path, request, state = instance._original(fixture.key)
                        self.assertEqual(original_path, fixture.path)
                        self.assertEqual(request['manifest'], fixture.manifest)
                        self.assertEqual(state['status'], 'UNKNOWN_NO_WRITE_REPLAY')
                        self.assertIs(state['create_attempted'], False)
                    else:
                        with self.assertRaises(AdapterError):
                            instance._original(fixture.key)
                self.assertEqual(transport.calls, [])
                self.assertEqual(transport.puts, [])
                self.assertEqual(transport.downloads, [])
                self.assertIsNone(transport._blob_intents)
                self.assertIsNone(transport._create_values)
                self.assertFalse(transport._create_dispatched)
                self.assertFalse((fixture.path / C.SLOT).exists())
                fixture.unchanged(self)


if __name__ == '__main__':
    os.umask(0o077)
    started = time.monotonic(); cpu = time.process_time()
    suite = unittest.TestSuite([NestedErrorAdmission('test_original_nested_body_and_fail_closed_variants')])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    receipt = dict(schema='hepta-dataset-original-nested-error-control-v1',
        status='PASS' if result.wasSuccessful() and result.testsRun == 1 else 'FAIL',
        tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
        original_public_error_body=dict(bytes=len(RAW_HTTP_ERROR), sha256=hashlib.sha256(RAW_HTTP_ERROR).hexdigest()),
        invalid_shapes_rejected=4 if result.wasSuccessful() else None,
        actual_auth_calls=0, provider_calls=0, blob_starts=0, puts=0, creates=0,
        continuation_claims=0, original_two_controls_repeated=False,
        private_inputs=False, model_calls=0, scientific_entropy=0,
        self_cpu_before_final=time.process_time()-cpu,
        wall_before_final=time.monotonic()-started)
    P.create_bytes(Path(os.environ['CONTINUATION_CONTROL_OUTPUT'])/'CONTROL_RESULT.json',
        json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n')
    print(json.dumps(receipt,sort_keys=True,allow_nan=False),flush=True)
    raise SystemExit(0 if receipt['status']=='PASS' else 1)
