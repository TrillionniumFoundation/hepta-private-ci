"""Real public-key file substitutions at the reader's filesystem boundaries.

The existing eleven Ed25519 protocol tests remain unchanged. These cases
exercise only key capture; no production signing authority is created.
"""

import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import hepta_cell_split_observer_crypto as crypto


UNIX_READER_AVAILABLE = os.name == "posix" and all(
    hasattr(os, name) for name in ("O_NOFOLLOW", "O_NONBLOCK", "O_CLOEXEC")
)


@unittest.skipUnless(UNIX_READER_AVAILABLE, "requires Unix descriptor read primitives")
class PinnedPublicKeyReaderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory(prefix="observer-key-reader-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.key = self.root / "public.pem"
        self.contents = b"captured-public-key-test-bytes\n"
        self.key.write_bytes(self.contents)

    def test_public_modes_and_existing_hard_links_remain_allowed(self) -> None:
        linked = self.root / "public-hard-link.pem"
        os.link(self.key, linked)
        for mode in (0o644, 0o666, 0o400):
            with self.subTest(mode=oct(mode)):
                self.key.chmod(mode)
                before = self.key.stat()
                self.assertEqual(crypto._read_pinned_public_key(linked), self.contents)
                after = self.key.stat()
                self.assertEqual(stat.S_IMODE(after.st_mode), mode)
                self.assertEqual(
                    (after.st_dev, after.st_ino, after.st_nlink),
                    (before.st_dev, before.st_ino, 2),
                )

    def test_same_bytes_new_inode_after_precheck_is_rejected(self) -> None:
        real_open = os.open
        prior = self.key.stat()

        def replace_before_open(path, flags):
            self.assertEqual(Path(path), self.key)
            self.key.rename(self.root / "retained-original.pem")
            self.key.write_bytes(self.contents)
            self.assertNotEqual(self.key.stat().st_ino, prior.st_ino)
            return real_open(path, flags)

        with patch.object(crypto.os, "open", side_effect=replace_before_open) as opened:
            with self.assertRaisesRegex(ValueError, "changed while opening"):
                crypto._read_pinned_public_key(self.key)
            self.assertEqual(opened.call_count, 1)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires a real Unix FIFO")
    def test_fifo_swap_after_precheck_opens_nonblocking_and_never_reads(self) -> None:
        real_open = os.open

        def fifo_before_open(path, flags):
            self.assertEqual(Path(path), self.key)
            self.assertTrue(flags & os.O_NOFOLLOW)
            self.assertTrue(flags & os.O_NONBLOCK)
            self.assertTrue(flags & os.O_CLOEXEC)
            self.assertTrue(stat.S_ISREG(self.key.lstat().st_mode))
            self.key.unlink()
            os.mkfifo(self.key, 0o644)
            self.assertTrue(stat.S_ISFIFO(self.key.lstat().st_mode))
            return real_open(path, flags)

        with (
            patch.object(crypto.os, "open", side_effect=fifo_before_open) as opened,
            patch.object(crypto.os, "read") as reader,
        ):
            with self.assertRaisesRegex(ValueError, "not a regular file"):
                crypto._read_pinned_public_key(self.key)
            self.assertEqual(opened.call_count, 1)
            reader.assert_not_called()

    def test_symlink_swap_after_precheck_is_not_followed(self) -> None:
        real_open = os.open
        destination = self.root / "another-public.pem"
        destination.write_bytes(self.contents)

        def symlink_before_open(path, flags):
            self.assertEqual(Path(path), self.key)
            self.assertTrue(flags & os.O_NOFOLLOW)
            self.key.unlink()
            self.key.symlink_to(destination)
            return real_open(path, flags)

        with (
            patch.object(crypto.os, "open", side_effect=symlink_before_open),
            patch.object(crypto.os, "read") as reader,
        ):
            with self.assertRaisesRegex(ValueError, "unable to read pinned"):
                crypto._read_pinned_public_key(self.key)
            reader.assert_not_called()
        self.assertEqual(destination.read_bytes(), self.contents)

    def test_same_byte_hard_link_replacement_after_open_is_rejected(self) -> None:
        real_read = os.read
        substitute = self.root / "other-inode.pem"
        substitute.write_bytes(self.contents)
        prior = self.key.stat()
        changed = False

        def replace_on_read(descriptor, size):
            nonlocal changed
            if not changed:
                changed = True
                self.key.rename(self.root / "retained-opened.pem")
                os.link(substitute, self.key)
                self.assertNotEqual(self.key.stat().st_ino, prior.st_ino)
                self.assertEqual(self.key.stat().st_nlink, 2)
            return real_read(descriptor, size)

        with patch.object(crypto.os, "read", side_effect=replace_on_read):
            with self.assertRaisesRegex(ValueError, "changed while reading"):
                crypto._read_pinned_public_key(self.key)
        self.assertTrue(changed)
        self.assertEqual(self.key.read_bytes(), self.contents)

    def test_same_inode_overwrite_and_truncation_during_read_are_rejected(self) -> None:
        real_read = os.read
        for changed_bytes in (b"x" * len(self.contents), self.contents[:4]):
            with self.subTest(bytes=len(changed_bytes)):
                self.key.write_bytes(self.contents)
                prior = self.key.stat()
                changed = False

                def mutate_on_read(descriptor, size):
                    nonlocal changed
                    block = real_read(descriptor, size)
                    if not changed:
                        changed = True
                        self.key.write_bytes(changed_bytes)
                        os.utime(
                            self.key,
                            ns=(prior.st_atime_ns, prior.st_mtime_ns + 2_000_000_000),
                        )
                        self.assertEqual(self.key.stat().st_ino, prior.st_ino)
                    return block

                with patch.object(crypto.os, "read", side_effect=mutate_on_read):
                    with self.assertRaisesRegex(ValueError, "changed while reading"):
                        crypto._read_pinned_public_key(self.key)
                self.assertTrue(changed)

    def test_oversized_file_is_rejected_before_open(self) -> None:
        self.key.write_bytes(b"x" * (crypto._MAX_PINNED_PUBLIC_KEY_BYTES + 1))
        with patch.object(crypto.os, "open") as opened:
            with self.assertRaisesRegex(ValueError, "16 KiB input bound"):
                crypto._read_pinned_public_key(self.key)
            opened.assert_not_called()

    def test_growth_after_precheck_reads_at_most_the_bound_plus_one(self) -> None:
        self.key.write_bytes(b"x" * crypto._MAX_PINNED_PUBLIC_KEY_BYTES)
        real_read = os.read
        read_bytes = 0
        changed = False

        def grow_on_read(descriptor, size):
            nonlocal read_bytes, changed
            if not changed:
                changed = True
                with self.key.open("ab") as writer:
                    writer.write(b"y" * 4096)
            self.assertGreater(size, 0)
            self.assertLessEqual(size, 4096)
            block = real_read(descriptor, size)
            read_bytes += len(block)
            return block

        with patch.object(crypto.os, "read", side_effect=grow_on_read):
            with self.assertRaisesRegex(ValueError, "16 KiB input bound"):
                crypto._read_pinned_public_key(self.key)
        self.assertTrue(changed)
        self.assertEqual(read_bytes, crypto._MAX_PINNED_PUBLIC_KEY_BYTES + 1)


class PinnedPublicKeyPlatformTests(unittest.TestCase):
    def test_unsupported_platform_fails_before_any_path_access(self) -> None:
        unopened = Path("unopened-public.pem")
        with (
            patch.object(crypto.os, "name", "nt"),
            patch.object(Path, "lstat") as named,
            patch.object(crypto.os, "open") as opened,
        ):
            with self.assertRaisesRegex(ValueError, "unavailable on this platform"):
                crypto._read_pinned_public_key(unopened)
            named.assert_not_called()
            opened.assert_not_called()

    def test_missing_required_primitive_fails_closed(self) -> None:
        unopened = Path("unopened-public.pem")
        with (
            patch.object(crypto.os, "O_NOFOLLOW", None, create=True),
            patch.object(Path, "lstat") as named,
            patch.object(crypto.os, "open") as opened,
        ):
            with self.assertRaisesRegex(ValueError, "unavailable on this platform"):
                crypto._read_pinned_public_key(unopened)
            named.assert_not_called()
            opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
