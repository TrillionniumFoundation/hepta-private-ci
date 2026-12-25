"""No-network contract checks for the new transport; no stage data or model."""
import hashlib
import importlib.util
import ssl
import unittest
from email.message import Message
from pathlib import Path

spec = importlib.util.spec_from_file_location("pool_v4", Path(__file__).with_name("remote_stage0_pool_v4.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class Response:
    def __init__(self, status=200, body=b"", headers=None, will_close=False):
        self.status, self.body, self.position = status, body, 0
        self.headers = Message()
        for k, v in (headers or {}).items():
            self.headers[k] = v
        self.version = 11
        self.will_close = will_close
        self.closed = False

    def getheader(self, key):
        return self.headers.get(key)

    def read(self, n):
        data = self.body[self.position:self.position+n]
        self.position += len(data)
        return data

    def isclosed(self):
        return self.closed or self.position == len(self.body)

    def close(self):
        self.closed = True


class Factory:
    def __init__(self, queues, request_error=None):
        self.queues = {k: list(v) for k, v in queues.items()}
        self.instances = []
        self.requests = []
        self.connects = []
        self.request_error = request_error

    def __call__(self, host, timeout, context):
        test = self
        assert timeout == 25
        assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED

        class Connection:
            sock = None

            def connect(self):
                test.connects.append(host)
                self.sock = object()

            def request(self, method, target, headers):
                test.requests.append((host, method, target, headers))
                if test.request_error is not None:
                    raise test.request_error

            def getresponse(self):
                return test.queues[host].pop(0)

            def close(self):
                self.sock = None

        conn = Connection()
        self.instances.append((host, conn))
        return conn


def row(hour, body=b"exact-published-byte-fixture"):
    return {"path": "2026/09/08/" + hour + "h_ticks.bi5",
            "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


def redirect(hour, body=b""):
    return Response(301, body, {"Location":
        "http://datafeed.dukascopy.com/datafeed/EURUSD/2026/09/08/" + hour + "h_ticks.bi5"})


class TransportContracts(unittest.TestCase):
    def test_two_hosts_reuse_sockets_and_preserve_verified_bytes(self):
        body = b"exact-published-byte-fixture"
        f = Factory({"www.dukascopy.com": [redirect("12"), redirect("13")],
                     "datafeed.dukascopy.com": [Response(body=body), Response(body=body)]})
        pool = m.CanonicalPool(connection_factory=f, proxy_reader=lambda: {})
        for hour in ("12", "13"):
            data, final, chain = pool.fetch(row(hour, body))
            self.assertEqual(data, body)
            self.assertTrue(final.startswith("https://datafeed.dukascopy.com/"))
            self.assertEqual(len(chain), 1)
        self.assertEqual(len(f.connects), 2)
        self.assertEqual(pool.reused_socket_requests, 2)
        self.assertEqual(len(f.requests), 4)
        self.assertEqual(len(f.instances), 2)
        self.assertTrue(all(e["fully_drained"] for e in pool.events))
        pool.close()

    def test_server_close_reconnects_only_for_next_distinct_request(self):
        body = b"exact-published-byte-fixture"
        f = Factory({"www.dukascopy.com":
                     [Response(body=body, will_close=True), Response(body=body)]})
        pool = m.CanonicalPool(connection_factory=f, proxy_reader=lambda: {})
        pool.fetch(row("12", body)); pool.fetch(row("13", body))
        self.assertEqual(len(f.connects), 2)
        self.assertEqual(len(f.requests), 2)
        self.assertNotEqual(f.requests[0][2], f.requests[1][2])
        self.assertEqual(pool.reused_socket_requests, 0)

    def test_http_503_records_retry_after_without_retry(self):
        f = Factory({"www.dukascopy.com": [Response(503, headers={"Retry-After": "240"})]})
        pool = m.CanonicalPool(connection_factory=f, proxy_reader=lambda: {})
        with self.assertRaises(m.urllib.error.HTTPError) as cm:
            pool.fetch(row("12"))
        self.assertEqual(cm.exception.code, 503)
        self.assertEqual(cm.exception.headers["Retry-After"], "240")
        self.assertEqual(len(f.requests), 1)
        self.assertEqual(len(f.connects), 1)
        self.assertIsNone(f.instances[0][1].sock)

    def test_reset_does_not_reconnect_or_reissue_request(self):
        f = Factory({}, request_error=ConnectionResetError("fixture"))
        pool = m.CanonicalPool(connection_factory=f, proxy_reader=lambda: {})
        with self.assertRaises(ConnectionResetError):
            pool.fetch(row("12"))
        self.assertEqual(len(f.requests), 1)
        self.assertEqual(len(f.connects), 1)
        self.assertEqual(pool.events[0]["failure_type"], "ConnectionResetError")

    def test_illegal_host_hour_and_scheme_rejected_before_follow(self):
        targets = ["https://example.invalid/datafeed/EURUSD/2026/09/08/12h_ticks.bi5",
                   "https://datafeed.dukascopy.com/datafeed/EURUSD/2026/09/09/12h_ticks.bi5",
                   "file:///datafeed/EURUSD/2026/09/08/12h_ticks.bi5"]
        for target in targets:
            with self.subTest(target=target):
                f = Factory({"www.dukascopy.com": [Response(301, headers={"Location": target})]})
                pool = m.CanonicalPool(connection_factory=f, proxy_reader=lambda: {})
                with self.assertRaises(ValueError):
                    pool.fetch(row("12"))
                self.assertEqual(len(f.requests), 1)
                self.assertEqual(len(f.instances), 1)

    def test_wrong_length_and_hash_never_return_body(self):
        for body in (b"short", b"x" * 40, b"X" * len(b"exact-published-byte-fixture")):
            with self.subTest(length=len(body)):
                f = Factory({"www.dukascopy.com": [Response(body=body)]})
                pool = m.CanonicalPool(connection_factory=f, proxy_reader=lambda: {})
                with self.assertRaisesRegex(ValueError, "published hour"):
                    pool.fetch(row("12"))
                self.assertNotIn("body_verified", pool.events[0])
                self.assertEqual(len(f.requests), 1)
                self.assertIsNone(f.instances[0][1].sock)

    def test_proxy_rejects_with_zero_connection_objects_or_requests(self):
        f = Factory({})
        with self.assertRaisesRegex(ValueError, "proxy unsupported"):
            m.CanonicalPool(connection_factory=f, proxy_reader=lambda: {"https": "https://fixture.invalid"})
        self.assertEqual(f.instances, [])
        self.assertEqual(f.requests, [])

    def test_large_redirect_body_is_closed_before_other_host(self):
        body = b"exact-published-byte-fixture"
        f = Factory({"www.dukascopy.com": [redirect("12", b"x" * (m.MAX_REDIRECT_DRAIN + 2))],
                     "datafeed.dukascopy.com": [Response(body=body)]})
        pool = m.CanonicalPool(connection_factory=f, proxy_reader=lambda: {})
        self.assertEqual(pool.fetch(row("12"))[0], body)
        self.assertFalse(pool.events[0]["fully_drained"])
        self.assertIsNone(f.instances[0][1].sock)
        self.assertEqual(pool.events[0]["redirect_body_bytes_read"], m.MAX_REDIRECT_DRAIN + 1)

    def test_redirect_loop_is_bounded_without_data_request_retry(self):
        f = Factory({"www.dukascopy.com":
                     [Response(301, headers={"Location":
                       "https://www.dukascopy.com/datafeed/EURUSD/2026/09/08/12h_ticks.bi5"})
                      for _ in range(11)]})
        pool = m.CanonicalPool(connection_factory=f, proxy_reader=lambda: {})
        with self.assertRaisesRegex(ValueError, "too many"):
            pool.fetch(row("12"))
        self.assertEqual(len(f.requests), 11)
        self.assertEqual(len(f.connects), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
