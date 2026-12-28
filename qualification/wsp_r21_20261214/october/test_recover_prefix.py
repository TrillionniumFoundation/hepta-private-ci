"""Synthetic checks of complete-member recovery; no market data is read."""
import hashlib
import io
import tarfile
import unittest
import zlib

from recover_prefix import complete_members


NAMES = [f"2026/09/05/{h:02}h_ticks.bi5" for h in (5, 6)]
BODIES = [b"first synthetic body", bytes(range(64))]
ROWS = {name: {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
        for name, body in zip(NAMES, BODIES)}


def tar_bytes(entries):
    memory = io.BytesIO()
    with tarfile.open(fileobj=memory, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name, body, kind in entries:
            info = tarfile.TarInfo(name)
            info.type = kind
            if kind == tarfile.SYMTYPE:
                info.linkname = "elsewhere"
            else:
                info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
    return memory.getvalue()


def open_gzip_prefix(body):
    encoder = zlib.compressobj(wbits=16 + zlib.MAX_WBITS)
    return encoder.compress(body) + encoder.flush(zlib.Z_SYNC_FLUSH)


class PrefixTests(unittest.TestCase):
    def test_complete_member_survives_but_truncated_member_is_discarded(self):
        archive = tar_bytes([(n, b, tarfile.REGTYPE) for n, b in zip(NAMES, BODIES)])
        prefix = open_gzip_prefix(archive[:1024 + 512 + 10])
        accepted, evidence = complete_members(prefix, ROWS)
        self.assertEqual(accepted, {NAMES[0]: BODIES[0]})
        self.assertFalse(evidence["gzip_eof_observed"])
        self.assertFalse(evidence["tar_terminator_observed"])
        self.assertEqual(evidence["stop"], {"kind": "truncated_member", "path": NAMES[1],
                         "expected_bytes": 64, "available_bytes": 10, "accepted": False})

    def test_full_known_member_sha_is_required(self):
        altered = b"X" + BODIES[0][1:]
        archive = tar_bytes([(NAMES[0], altered, tarfile.REGTYPE)])
        with self.assertRaisesRegex(ValueError, "complete member SHA"):
            complete_members(open_gzip_prefix(archive), ROWS)

    def test_nonregular_unknown_and_duplicate_members_are_rejected(self):
        cases = [
            [(NAMES[0], b"", tarfile.SYMTYPE)],
            [("../outside.bi5", BODIES[0], tarfile.REGTYPE)],
            [(NAMES[0], BODIES[0], tarfile.REGTYPE)] * 2,
        ]
        for entries in cases:
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                complete_members(open_gzip_prefix(tar_bytes(entries)), ROWS)


if __name__ == "__main__":
    unittest.main()
