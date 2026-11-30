import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import zipfile

from range_zip import Archive, Budget, Ranges


class Sparse(io.RawIOBase):
    def __init__(self):
        self.pos, self.size, self.writes = 0, 0, []

    def writable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset + (0 if whence == 0 else self.pos if whence == 1 else self.size)
        return self.pos

    def write(self, value):
        self.writes.append((self.pos, bytes(value)))
        self.pos += len(value)
        self.size = max(self.size, self.pos)
        return len(value)

    def slice(self, start, length):
        result = bytearray(length)
        for at, value in self.writes:
            lo, hi = max(start, at), min(start + length, at + len(value))
            if lo < hi:
                result[lo-start:hi-start] = value[lo-at:hi-at]
        return bytes(result)


class Response(io.BytesIO):
    def __init__(self, raw, status, headers):
        super().__init__(raw)
        self.status, self.headers, self.read_bytes = status, headers, 0

    def read(self, n=-1):
        value = super().read(n)
        self.read_bytes += len(value)
        return value


class Transport:
    def __init__(self, source, status=206, wrong_range=False, truncated=False):
        self.source, self.status = source, status
        self.wrong_range, self.truncated, self.responses = wrong_range, truncated, []

    def open(self, request, timeout):
        lo, hi = map(int, request.get_header("Range")[6:].split("-"))
        raw = self.source.slice(lo, hi-lo+1)
        headers = {"Content-Range": f"bytes {lo}-{hi}/{self.source.size}",
                   "Content-Length": str(hi-lo+1), "ETag": '"fixed-original"'}
        if self.wrong_range:
            headers["Content-Range"] = "bytes 0-1/2"
        response = Response(raw[:-1] if self.truncated else raw, self.status, headers)
        self.responses.append(response)
        return response


def fixture(offset=0, duplicate=False, method=zipfile.ZIP_DEFLATED):
    source = Sparse()
    source.seek(offset)
    raw = b"complete original member\x00" * 17
    with zipfile.ZipFile(source, "w", compression=method, allowZip64=True) as z:
        z.writestr("official/data.npy", raw)
        if duplicate:
            z.writestr("official/data.npy", raw)
    return source, raw


def source_client(sparse, **kwargs):
    transport = Transport(sparse, **kwargs)
    budget = Budget(2 << 20, 32, 20)
    return Ranges("https://zenodo.org/api/fixed/content", sparse.size, budget, transport), transport


class RangeControls(unittest.TestCase):
    def test_complete_member_and_create_only(self):
        source, raw = fixture()
        client, _ = source_client(source)
        archive = Archive(client)
        with tempfile.TemporaryDirectory() as directory:
            record = archive.save("official/data.npy", hashlib.sha256(raw).hexdigest(), directory, "data.npy", len(raw))
            self.assertEqual(Path(directory, "data.npy").read_bytes(), raw)
            self.assertEqual((record["complete_member_verified"], record["whole_container_verified"]), (True, False))
            with self.assertRaises(FileExistsError):
                archive.save("official/data.npy", hashlib.sha256(raw).hexdigest(), directory, "data.npy")

    def test_zip64_offsets_without_allocating_container(self):
        source, raw = fixture((1 << 32) + 8192)
        client, _ = source_client(source)
        archive = Archive(client)
        with tempfile.TemporaryDirectory() as directory:
            archive.save("official/data.npy", hashlib.sha256(raw).hexdigest(), directory, "data.npy")
            self.assertEqual(Path(directory, "data.npy").read_bytes(), raw)
        self.assertLess(client.budget.received, 1 << 20)
        self.assertGreater(source.size, 1 << 32)

    def test_ignored_range_never_reads_body(self):
        source, _ = fixture()
        client, transport = source_client(source, status=200)
        with self.assertRaisesRegex(ValueError, "ignored Range"):
            Archive(client)
        self.assertEqual((client.budget.requests, client.budget.received), (1, 0))
        self.assertEqual(transport.responses[0].read_bytes, 0)

    def test_wrong_content_range_and_truncation(self):
        source, _ = fixture()
        for kwargs in ({"wrong_range": True}, {"truncated": True}):
            with self.subTest(kwargs=kwargs):
                client, _ = source_client(source, **kwargs)
                with self.assertRaises(ValueError):
                    Archive(client)
                self.assertEqual(client.budget.requests, 1)

    def test_member_hash_failure_retains_complete_prefix(self):
        source, raw = fixture()
        client, _ = source_client(source)
        archive = Archive(client)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "SHA"):
                archive.save("official/data.npy", "0" * 64, directory, "data.npy")
            self.assertFalse(Path(directory, "data.npy").exists())
            self.assertEqual(Path(directory, "data.npy.partial").read_bytes(), raw)

    def test_duplicate_and_symlink_members_rejected(self):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            source, _ = fixture(duplicate=True)
        with self.assertRaisesRegex(ValueError, "unique"):
            Archive(source_client(source)[0])
        source = Sparse()
        with zipfile.ZipFile(source, "w") as z:
            row = zipfile.ZipInfo("link")
            row.external_attr = 0o120777 << 16
            z.writestr(row, b"elsewhere")
        with self.assertRaisesRegex(ValueError, "regular"):
            Archive(source_client(source)[0]).info("link")

    def test_frozen_size_and_local_path(self):
        source, raw = fixture()
        archive = Archive(source_client(source)[0])
        with tempfile.TemporaryDirectory() as directory:
            for name, size in (("x.npy", len(raw)+1), ("../x", len(raw))):
                with self.assertRaises(ValueError):
                    archive.save("official/data.npy", hashlib.sha256(raw).hexdigest(), directory, name, size)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_budget_refuses_before_another_request(self):
        source, _ = fixture()
        client, _ = source_client(source)
        client.budget.request_limit = 0
        with self.assertRaises(ValueError):
            Archive(client)
        self.assertEqual((client.budget.requests, client.budget.received), (0, 0))


if __name__ == "__main__":
    unittest.main()
