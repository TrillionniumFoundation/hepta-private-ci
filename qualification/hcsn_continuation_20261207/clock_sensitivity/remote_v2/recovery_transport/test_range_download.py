"""Protocol rejection and complete-byte reconstruction without any live service."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from range_download import ranged_transport


class Failure(Exception):
    def __init__(self, code, message, **unused):
        super().__init__(message)
        self.code = code


class Base:
    def _download_url(self, url):
        if not url.startswith("https://storage.googleapis.com/"):
            raise Failure("UNSAFE_HOST", "Unapproved test host")


class Reply(io.BytesIO):
    def __init__(self, body, headers, status=206):
        super().__init__(body)
        self.headers, self.status = headers, status


class RangeProtocolTest(unittest.TestCase):
    def run_transfer(self, mutation=None, expected_failure=None):
        body = bytes(range(251))*13000
        calls = []

        class Opener:
            def open(self, request, timeout):
                start, end = map(int, request.get_header("Range")[6:].split("-"))
                calls.append((start, end, request.get_header("Accept-encoding"), timeout))
                headers = {"Content-Length":str(end-start+1), "Content-Range":f"bytes {start}-{end}/{len(body)}", "ETag":'"fixed-v1"'}
                value, status = body[start:end+1], 206
                if mutation:
                    headers, value, status = mutation(headers, value, status, start)
                return Reply(value, headers, status)

        module = SimpleNamespace(KaggleTransport=Base, AdapterError=Failure, RemoteError=Failure, NoRedirect=lambda:None)
        with tempfile.TemporaryDirectory() as temporary, patch("urllib.request.build_opener", return_value=Opener()), contextlib.redirect_stdout(io.StringIO()):
            target = Path(temporary)/"payload.bin"
            action = lambda:ranged_transport(module)().download("https://storage.googleapis.com/fixed", target,
                               expected_size=len(body), max_bytes=len(body), require_content_length=True)
            if expected_failure:
                with self.assertRaises(Failure) as caught:
                    action()
                self.assertEqual(caught.exception.code, expected_failure)
                self.assertFalse(target.exists())
            else:
                result = action()
                self.assertEqual(target.read_bytes(), body)
                self.assertEqual(result["sha256"], hashlib.sha256(body).hexdigest())
                receipt = json.loads((Path(temporary)/"payload.bin.RANGES.json").read_text())
                self.assertEqual(sum(c["bytes"] for c in receipt["chunks"]), len(body))
                self.assertEqual(len(calls), 4)
                self.assertTrue(all(encoding == "identity" for _,_,encoding,_ in calls))

    def test_complete_partition(self):
        self.run_transfer()

    def test_reject_full_response(self):
        self.run_transfer(lambda h,b,s,a:(h,b,200), "RANGE_UNSUPPORTED")

    def test_reject_wrong_range(self):
        self.run_transfer(lambda h,b,s,a:({**h,"Content-Range":"bytes 1-2/3"},b,s), "RANGE_IDENTITY")

    def test_reject_compressed_response(self):
        self.run_transfer(lambda h,b,s,a:({**h,"Content-Encoding":"gzip"},b,s), "RANGE_ENCODING")

    def test_reject_etag_change(self):
        self.run_transfer(lambda h,b,s,a:({**h,"ETag":'"changed"' if a else h["ETag"]},b,s), "RANGE_ETAG")

    def test_short_body_attempt_budget(self):
        self.run_transfer(lambda h,b,s,a:(h,b[:-1],s), "RANGE_TRANSPORT_ERROR")


if __name__ == "__main__":
    unittest.main()
