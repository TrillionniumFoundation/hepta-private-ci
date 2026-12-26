"""No-network regressions for the fixed stage0-only recovery helper."""
from contextlib import redirect_stdout
from email.message import Message
import io
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import Mock, patch
import urllib.error

import remote_stage0 as recovery

MANIFEST = Path(__file__).resolve().parents[2] / 'wsp_r20_20261214/october/data/stage0.json'


class RemoteStage0Tests(unittest.TestCase):
    def test_server_canonical_redirect_preserves_target_and_upgrades_https(self):
        handler = recovery.CanonicalRedirect()
        path = '/datafeed/EURUSD/2026/09/05/05h_ticks.bi5'
        request = recovery.urllib.request.Request(recovery.ORIGIN + '2026/09/05/05h_ticks.bi5')
        location = 'http://datafeed.dukascopy.com' + path
        redirected = handler.redirect_request(request, None, 301, 'moved', {'Location': location}, location)
        self.assertEqual(redirected.full_url, location.replace('http:', 'https:', 1))
        self.assertEqual(len(handler.events), 1)
        self.assertEqual(handler.events[0]['location'], location)
        self.assertTrue(handler.events[0]['https_upgrade'])
        # The publisher may change its own canonical path/query; body identity,
        # not a guessed URL shape, determines whether returned bytes are accepted.
        other = 'https://datafeed.dukascopy.com/canonical/path?server=provided'
        redirected = handler.redirect_request(request, None, 302, 'moved', {'Location': other}, other)
        self.assertEqual(redirected.full_url, other)
        for refused in ('https://example.invalid' + path,
                        'http://dukascopy.com.example.invalid' + path,
                        'https://user@datafeed.dukascopy.com' + path):
            with self.assertRaises(urllib.error.HTTPError):
                handler.redirect_request(request, None, 301, 'moved', {'Location': refused}, refused)
            self.assertEqual(handler.events[-1]['location'], refused)
            self.assertFalse(handler.events[-1]['followed'])

    def test_rate_refusal_stops_after_one_fixed_origin_request(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'stage0_manifest.json').write_bytes(MANIFEST.read_bytes())
            headers = Message()
            headers['Retry-After'] = '3600'
            refused = Mock(side_effect=urllib.error.HTTPError('fixed source', 429, 'rate limit', headers, None))
            with patch('remote_stage0.urllib.request.build_opener', return_value=types.SimpleNamespace(open=refused)), \
                    redirect_stdout(io.StringIO()) as output:
                self.assertEqual(recovery.recover(root), 2)
            self.assertEqual(refused.call_count, 1)
            self.assertEqual(refused.call_args.args[0].full_url,
                             recovery.ORIGIN + '2026/09/05/05h_ticks.bi5')
            result = json.loads(output.getvalue().splitlines()[-1])
            self.assertFalse(result['complete'])
            self.assertEqual(result['failure']['status'], 429)
            self.assertEqual(result['failure']['retry_after'], '3600')
            self.assertEqual(result['verified_hours'], 0)
            self.assertFalse(any(root.glob('2026/09/*/*.bi5')))

    def test_bad_cache_stops_before_network_and_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'stage0_manifest.json').write_bytes(MANIFEST.read_bytes())
            path = root / '2026/09/05/05h_ticks.bi5'
            path.parent.mkdir(parents=True)
            path.write_bytes(b'bad cache')
            opened = Mock()
            with patch('remote_stage0.urllib.request.build_opener', return_value=types.SimpleNamespace(open=opened)), \
                    redirect_stdout(io.StringIO()) as output:
                self.assertEqual(recovery.recover(root), 2)
            opened.assert_not_called()
            self.assertEqual(path.read_bytes(), b'bad cache')
            result = json.loads(output.getvalue().splitlines()[-1])
            self.assertEqual(result['failure']['type'], 'ValueError')
            self.assertEqual(result['verified_hours'], 0)


if __name__ == '__main__':
    unittest.main()
