"""Real ELF tests, one fresh process per case; no owner registry is reset.

Result JSON/log files use exclusive creation. Select a new --record-prefix for
each new attempt so earlier failures remain intact. No task data or random
kernel qualification is rerun.
"""
import argparse
import errno
import gc
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import weakref

import pinned_image as loader
from adapter import Q

ROOT = Path(__file__).resolve().parent
IMAGE_PATHS = {
    "readout": Path("/tmp/c484-vector/readout.so"),
    "readout_signed": Path("/tmp/c484-vector/readout_signed.so"),
    "readout_simplex": Path("/tmp/c484-vector/simplex_native_v1/readout_simplex.so"),
}
IMAGE_PINS = {
    "readout": "0cd05109aa5f86e6d9f06eafa7787146c69262e6b2dd3965b29274a434e0d202",
    "readout_signed": "6a027739c749d3fef0309a09c9fbd59ef9e06e27361c9e9632ad359070cb40e0",
    "readout_simplex": "2c30b1acf9b4bb37366ecad98bd3d11e1ee50a687f25a717c548ec855c56d1c0",
}
# Linux x86-64 UAPI, independently verified from installed fcntl.h by the host.
ADD_SEALS, GET_SEALS, REQUIRED_SEALS = 1033, 1034, 1 | 2 | 4 | 8


def process_pin():
    return sha256(Path("/proc/self/exe").read_bytes()).hexdigest()


def flipped(value):
    return ("0" if value[0] != "0" else "1") + value[1:]


class PinnedImageCases(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hepta-held-image-test-")
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.raw = {name: path.read_bytes() for name, path in IMAGE_PATHS.items()}
        for name, raw in self.raw.items():
            self.assertEqual(sha256(raw).hexdigest(), IMAGE_PINS[name])
        self.process = process_pin()  # Independent test-host observer.
        self.assertEqual(loader._LOADED_IMAGES, {})
        self.assertEqual(loader._IMAGE_RESERVATIONS, {})

    def test_failure_before_dlopen_closes_only_new_fd(self):
        retained = self.load()
        old = retained._image_owner
        real_memfd, created = os.memfd_create, []
        real_fcntl = loader.fcntl.fcntl

        def capture(*args, **kwargs):
            fd = real_memfd(*args, **kwargs)
            created.append(fd)
            return fd

        def fail_seal(fd, command, *args):
            if command == ADD_SEALS:
                raise OSError(errno.EPERM, "injected pre-dlopen seal failure")
            return real_fcntl(fd, command, *args)

        with patch.object(loader.os, "memfd_create", side_effect=capture), \
                patch.object(loader.fcntl, "fcntl", side_effect=fail_seal), \
                patch.object(loader.ct, "CDLL", side_effect=AssertionError("unexpected dlopen")):
            with self.assertRaisesRegex(OSError, "pre-dlopen seal failure"):
                self.load("readout_signed")
        self.assertEqual(len(created), 1)
        with self.assertRaises(OSError) as closed:
            os.fstat(created[0])
        self.assertEqual(closed.exception.errno, errno.EBADF)
        self.assertEqual(loader._LOADED_IMAGES, {IMAGE_PINS["readout"]: old})
        self.assertEqual(set(loader._IMAGE_RESERVATIONS), {old.descriptor})
        self.assert_live(retained)

    def test_dlopen_failure_retains_attempted_fd_and_consumes_capacity(self):
        retained = self.load()
        old = retained._image_owner
        outsider = os.open(self.copied("unrelated"), os.O_RDONLY)
        self.addCleanup(os.close, outsider)
        outsider_inode = os.fstat(outsider).st_ino
        real_memfd, created = os.memfd_create, []

        def capture(*args, **kwargs):
            fd = real_memfd(*args, **kwargs)
            created.append(fd)
            return fd

        with patch.object(loader.os, "memfd_create", side_effect=capture), \
                patch.object(loader.ct, "CDLL", side_effect=OSError("injected dlopen failure")):
            with self.assertRaisesRegex(OSError, "injected dlopen failure"):
                self.load("readout_signed")
        self.assertEqual(len(created), 1)
        failed_fd = created[0]
        self.assertEqual(os.fstat(failed_fd).st_size, len(self.raw["readout_signed"]))
        self.assertEqual(loader.fcntl.fcntl(failed_fd, GET_SEALS) & REQUIRED_SEALS, REQUIRED_SEALS)
        self.assertEqual(sha256(os.pread(failed_fd, len(self.raw["readout_signed"]), 0)).hexdigest(),
                         IMAGE_PINS["readout_signed"])
        self.assertEqual(os.fstat(outsider).st_ino, outsider_inode)
        self.assertEqual(loader._LOADED_IMAGES, {IMAGE_PINS["readout"]: old})
        self.assertEqual(len(loader._IMAGE_RESERVATIONS), 2)
        self.assert_live(retained)
        for index in range(6):
            path = self.copied(f"extra-{index}.so", trailer=f"\nextra-{index}".encode())
            self.assert_live(self.load(path=path, image_pin=sha256(path.read_bytes()).hexdigest()))
        self.assertEqual(len(loader._IMAGE_RESERVATIONS), 8)
        with patch.object(loader.os, "memfd_create", side_effect=AssertionError("unexpected memfd")):
            with self.assertRaisesRegex(RuntimeError, "capacity exhausted"):
                self.load("readout_simplex")
        os.fstat(failed_fd)
        self.assert_live(retained)

    def test_capacity_rejects_ninth_image_without_eviction_or_reload(self):
        self.assertEqual(loader.MAX_LOADED_IMAGES, 8)
        retained, paths, digests = [], [], []
        for index in range(8):
            path = self.copied(f"image-{index}.so", trailer=f"\nqualification-{index}".encode())
            digest = sha256(path.read_bytes()).hexdigest()
            reader = self.load(path=path, image_pin=digest)
            self.assert_live(reader)
            retained.append(reader)
            paths.append(path)
            digests.append(digest)
        owners = dict(loader._LOADED_IMAGES)
        self.assertEqual(len(owners), 8)
        self.assertEqual(len({o.descriptor for o in owners.values()}), 8)
        ninth = self.copied("ninth.so", trailer=b"\nqualification-ninth")
        with patch.object(loader.os, "memfd_create", side_effect=AssertionError("unexpected memfd")), \
                patch.object(loader.ct, "CDLL", side_effect=AssertionError("unexpected dlopen")):
            with self.assertRaisesRegex(RuntimeError, "capacity exhausted"):
                self.load(path=ninth, image_pin=sha256(ninth.read_bytes()).hexdigest())
            repeat = self.load(path=paths[0], image_pin=digests[0])
        self.assertIs(repeat._image_owner, retained[0]._image_owner)
        self.assertEqual(set(loader._LOADED_IMAGES), set(owners))
        for digest, owner in owners.items():
            self.assertIs(loader._LOADED_IMAGES[digest], owner)
            os.fstat(owner.descriptor)
        for reader in retained:
            self.assert_live(reader)

    def test_allowed_but_absent_symbol_retains_loaded_owner(self):
        with self.assertRaises(AttributeError):
            self.load("readout_signed", path=IMAGE_PATHS["readout"], image_pin=IMAGE_PINS["readout"])
        self.assertEqual(set(loader._LOADED_IMAGES), {IMAGE_PINS["readout"]})
        owner = loader._LOADED_IMAGES[IMAGE_PINS["readout"]]
        os.fstat(owner.descriptor)
        retained = self.load()
        self.assertIs(retained._image_owner, owner)
        self.assert_live(retained)

    def test_external_old_fd_dlopen_alias_is_rejected_by_actual_mapping(self):
        fd = os.memfd_create("external-unowned-qualification", os.MFD_CLOEXEC)
        os.write(fd, self.raw["readout"])
        external = loader.ct.CDLL(f"/proc/self/fd/{fd}", mode=os.RTLD_NOW | os.RTLD_LOCAL)
        external_function = external.readout
        old_address = loader.ct.cast(external_function, loader.ct.c_void_p).value
        os.close(fd)  # Deliberately reproduce a non-owner caller's stale linker name.
        candidate = self.copied("candidate.so", trailer=b"\nnew-owner-bytes")
        real_memfd, real_cdll = os.memfd_create, loader.ct.CDLL
        created, handles = [], []

        def capture_fd(*args, **kwargs):
            new_fd = real_memfd(*args, **kwargs)
            created.append(new_fd)
            return new_fd

        def capture_library(*args, **kwargs):
            library = real_cdll(*args, **kwargs)
            handles.append(library._handle)
            return library

        with patch.object(loader.os, "memfd_create", side_effect=capture_fd), \
                patch.object(loader.ct, "CDLL", side_effect=capture_library):
            with self.assertRaisesRegex(RuntimeError, "not mapped from the owned"):
                self.load(path=candidate, image_pin=sha256(candidate.read_bytes()).hexdigest())
        self.assertEqual(created, [fd])
        self.assertEqual(handles, [external._handle])
        self.assertEqual(loader.ct.cast(external_function, loader.ct.c_void_p).value, old_address)
        self.assertIn(fd, loader._IMAGE_RESERVATIONS)
        os.fstat(fd)  # Failed alias admission still retains the attempted name.

    def test_snapshot_change_is_rejected_before_loading(self):
        path = self.copied()
        real_read, changed = os.read, []

        def mutate_after_read(fd, size):
            block = real_read(fd, size)
            if block and not changed:
                with path.open("r+b") as writer:
                    writer.seek(-1, os.SEEK_END)
                    writer.write(bytes([self.raw["readout"][-1] ^ 1]))
                changed.append(True)
            return block

        with patch.object(loader.os, "read", side_effect=mutate_after_read), \
                patch.object(loader.ct, "CDLL", side_effect=AssertionError("unexpected dlopen")):
            with self.assertRaisesRegex(ValueError, "changed while being read"):
                self.load(path=path)
        self.assertEqual(changed, [True])
        self.assertEqual(loader._LOADED_IMAGES, {})
        self.assertEqual(loader._IMAGE_RESERVATIONS, {})

    def test_fifo_rejects_without_waiting_for_a_writer(self):
        path = self.directory / "image.fifo"
        os.mkfifo(path)
        with self.assertRaisesRegex(ValueError, "regular file"):
            self.load(path=path)
        self.assertEqual(loader._LOADED_IMAGES, {})
        self.assertEqual(loader._IMAGE_RESERVATIONS, {})

    def load(self, export="readout", path=None, image_pin=None, process=None):
        return loader.load_pinned_readout(
            IMAGE_PATHS[export] if path is None else path,
            selected_image_sha256=IMAGE_PINS[export] if image_pin is None else image_pin,
            selected_process_image_sha256=self.process if process is None else process,
            export=export,
        )

    def copied(self, name="image.so", export="readout", trailer=b""):
        path = self.directory / name
        path.write_bytes(self.raw[export] + trailer)
        return path

    def assert_live(self, reader):
        self.assertEqual(reader.scores([[0, Q]], [[0]]), [[Q]])
        owner = reader._image_owner
        self.assertEqual(sha256(os.pread(owner.descriptor, owner.image_bytes, 0)).hexdigest(),
                         owner.image_sha256)

    def test_three_real_exports_preserve_distinct_numeric_contracts(self):
        unit, signed, simplex = [self.load(name) for name in IMAGE_PATHS]
        weights, rows = [[0, -Q], [0, 2 * Q]], [[0]]
        self.assertEqual(unit.scores(weights, rows), [[0, Q]])
        self.assertEqual(signed.scores(weights, rows), [[-Q, 2 * Q]])
        tied = [[1, Q // 2], [-1, Q // 2]]
        self.assertEqual(unit.scores(tied, [[Q // 2]]), [[Q // 2, Q // 2]])
        self.assertEqual(simplex.scores(tied, [[Q // 2]]), [[Q // 2 + 1, Q // 2 - 1]])
        with self.assertRaisesRegex(RuntimeError, "Core=5"):
            simplex.scores([[0, 0], [0, 0]], rows)
        for export, reader in zip(IMAGE_PATHS, (unit, signed, simplex), strict=True):
            observation = reader.image_observation
            self.assertEqual(observation["primary_image_sha256"], IMAGE_PINS[export])
            self.assertEqual(observation["process_image_sha256"], self.process)
            self.assertEqual(observation["export"], export)
            self.assertTrue(observation["primary_image_loaded_from_owned_sealed_fd"])
            self.assertTrue(observation["selected_export_mapping_matches_owned_image"])
            self.assertGreaterEqual(observation["export_file_offset"], 0)
            self.assertLess(observation["export_file_offset"], reader._image_owner.image_bytes)
            self.assertFalse(observation["whole_runtime_attested"])
            self.assertFalse(observation["ordinary_source_or_final_use_granted"])
        self.assertEqual(len({r._image_owner.descriptor for r in (unit, signed, simplex)}), 3)

    def test_path_replacement_and_deletion_leave_live_bytes_fixed(self):
        path = self.copied()
        reader = self.load(path=path)
        owner = reader._image_owner
        os.replace(self.copied("replacement.so", "readout_signed"), path)
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), IMAGE_PINS["readout_signed"])
        self.assert_live(reader)
        path.unlink()
        self.assert_live(reader)
        self.assertIs(reader._image_owner, owner)
        self.assertEqual(reader.path, Path(f"/proc/self/fd/{owner.descriptor}"))
        with self.assertRaises(FileNotFoundError):
            self.load(path=path)
        self.assert_live(reader)

    def test_seals_deny_write_shrink_grow_and_new_seals(self):
        reader = self.load()
        owner = reader._image_owner
        self.assertEqual(loader.fcntl.fcntl(owner.descriptor, GET_SEALS) & REQUIRED_SEALS, REQUIRED_SEALS)
        os.lseek(owner.descriptor, 0, os.SEEK_SET)
        actions = [lambda: os.write(owner.descriptor, b"X"),
                   lambda: os.ftruncate(owner.descriptor, owner.image_bytes - 1),
                   lambda: os.ftruncate(owner.descriptor, owner.image_bytes + 1),
                   lambda: loader.fcntl.fcntl(owner.descriptor, ADD_SEALS, 8)]
        for index, action in enumerate(actions):
            with self.subTest(operation=index):
                with self.assertRaises(OSError) as raised:
                    action()
                self.assertEqual(raised.exception.errno, errno.EPERM)
        self.assert_live(reader)

    def test_repeated_load_reuses_owner_and_gc_keeps_descriptor(self):
        reader = self.load()
        duplicate = self.load(path=self.copied())
        owner = reader._image_owner
        self.assertIs(duplicate._image_owner, owner)
        self.assertIs(duplicate._library, reader._library)
        self.assertEqual(len(loader._LOADED_IMAGES), 1)
        self.assertEqual(len(loader._IMAGE_RESERVATIONS), 1)
        fd, reference = owner.descriptor, weakref.ref(owner)
        inode = os.fstat(fd).st_ino
        del owner, reader, duplicate
        gc.collect()
        self.assertIsNotNone(reference())
        self.assertEqual(os.fstat(fd).st_ino, inode)
        retained = self.load()
        self.assertIs(retained._image_owner, reference())
        self.assert_live(retained)

    def test_wrong_pins_and_unknown_export_never_allocate_or_dlopen(self):
        with patch.object(loader.os, "memfd_create", side_effect=AssertionError("unexpected memfd")), \
                patch.object(loader.ct, "CDLL", side_effect=AssertionError("unexpected dlopen")):
            cases = [(flipped(IMAGE_PINS["readout"]), self.process),
                     (IMAGE_PINS["readout"], flipped(self.process)),
                     ("0" * 64, self.process), ("A" * 64, self.process),
                     (IMAGE_PINS["readout"], "bad")]
            for image, process in cases:
                with self.subTest(image=image, process=process):
                    with self.assertRaises(ValueError):
                        self.load(image_pin=image, process=process)
            with self.assertRaisesRegex(ValueError, "unsupported readout export"):
                loader.load_pinned_readout(IMAGE_PATHS["readout"],
                                          selected_image_sha256=IMAGE_PINS["readout"],
                                          selected_process_image_sha256=self.process, export="unknown")
        self.assertEqual(loader._LOADED_IMAGES, {})
        self.assertEqual(loader._IMAGE_RESERVATIONS, {})

    def test_empty_directory_symlink_oversize_and_invalid_elf_reject(self):
        empty = self.directory / "empty"
        empty.touch()
        link = self.directory / "link"
        link.symlink_to(self.copied())
        oversized = self.directory / "oversized"
        with oversized.open("wb") as file:
            file.truncate(loader.MAX_IMAGE_BYTES + 1)
        malformed = self.directory / "not-an-elf"
        malformed.write_bytes(b"x" * 64)
        wrong_machine = self.directory / "wrong-machine.so"
        data = bytearray(self.raw["readout"])
        data[18:20] = b"\x00\x00"
        wrong_machine.write_bytes(data)
        cases = [(empty, sha256(b"").hexdigest()), (self.directory, IMAGE_PINS["readout"]),
                 (link, IMAGE_PINS["readout"]), (oversized, sha256(oversized.read_bytes()).hexdigest()),
                 (malformed, sha256(malformed.read_bytes()).hexdigest()),
                 (wrong_machine, sha256(data).hexdigest())]
        with patch.object(loader.os, "memfd_create", side_effect=AssertionError("unexpected memfd")), \
                patch.object(loader.ct, "CDLL", side_effect=AssertionError("unexpected dlopen")):
            for path, digest in cases:
                with self.subTest(path=path.name):
                    with self.assertRaises((ValueError, OSError)):
                        self.load(path=path, image_pin=digest)
        self.assertEqual(loader._LOADED_IMAGES, {})
        self.assertEqual(loader._IMAGE_RESERVATIONS, {})


def file_identity(path):
    data = path.read_bytes()
    return {"file": str(path), "bytes": len(data), "sha256": sha256(data).hexdigest()}


def execute_isolated(args):
    source_names = ("pinned_image.py", "test_pinned_image.py", "adapter.py",
                    "signed_adapter.py", "simplex_adapter.py")
    sources = {name: (ROOT / name).read_bytes() for name in source_names}
    images = {name: file_identity(path) for name, path in IMAGE_PATHS.items()}
    for name, record in images.items():
        if record["sha256"] != IMAGE_PINS[name]:
            raise ValueError(f"Frozen test ELF differs: {name}")
    prefix = args.record_prefix
    log_path, json_path = Path(str(prefix) + ".log"), Path(str(prefix) + ".json")
    if log_path.exists() or json_path.exists():
        raise FileExistsError("Use a new record prefix; previous attempts are never overwritten")
    prefix.parent.mkdir(parents=True, exist_ok=True)
    cases, started = [], time.monotonic()
    with log_path.open("x", encoding="utf-8") as log:
        for name in unittest.defaultTestLoader.getTestCaseNames(PinnedImageCases):
            command = [sys.executable, str(Path(__file__).resolve()), "--case", name]
            for flag, export in (("--unit", "readout"), ("--signed", "readout_signed"),
                                 ("--simplex", "readout_simplex")):
                command += [flag, str(IMAGE_PATHS[export])]
            before = time.monotonic()
            try:
                run = subprocess.run(command, text=True, capture_output=True, timeout=10)
                result = {"name": name, "exit_code": run.returncode, "timed_out": False,
                          "stdout": run.stdout, "stderr": run.stderr}
            except subprocess.TimeoutExpired as failure:
                decode = lambda value: value.decode(errors="replace") if isinstance(value, bytes) else value or ""
                result = {"name": name, "exit_code": None, "timed_out": True,
                          "stdout": decode(failure.stdout), "stderr": decode(failure.stderr)}
            result["seconds"] = time.monotonic() - before
            cases.append(result)
            log.write(f"\n{name}: exit={result['exit_code']} timeout={result['timed_out']}\n")
            log.write(result["stdout"] + result["stderr"])
            log.flush()
    stable = all((ROOT / name).read_bytes() == raw for name, raw in sources.items())
    passed = sum(c["exit_code"] == 0 and not c["timed_out"] for c in cases)
    record = {
        "schema": "hepta-held-primary-image-tests-v1", "seconds": time.monotonic() - started,
        "tests_run": len(cases), "passed": passed, "failed": len(cases) - passed,
        "sources_stable": stable, "qualified": stable and passed == len(cases),
        "sources": [{"file": name, "bytes": len(raw), "sha256": sha256(raw).hexdigest()}
                    for name, raw in sources.items()],
        "images": images, "process_image_sha256": process_pin(),
        "python": sys.version, "platform": platform.platform(), "cases": cases,
        "log": file_identity(log_path), "raw_task_data_used": False,
        "kernel_random_suites_rerun": False, "whole_runtime_attested": False,
        "ordinary_source_or_final_use_granted": False,
        "scope": "Linux x86-64 research primary-ELF ownership; each case is a fresh process",
    }
    with json_path.open("x", encoding="utf-8") as output:
        json.dump(record, output, indent=2)
        output.write("\n")
    print(json.dumps({key: record[key] for key in ("tests_run", "passed", "failed", "sources_stable", "qualified")}, indent=2))
    return 0 if record["qualified"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unit", type=Path, default=IMAGE_PATHS["readout"])
    parser.add_argument("--signed", type=Path, default=IMAGE_PATHS["readout_signed"])
    parser.add_argument("--simplex", type=Path, default=IMAGE_PATHS["readout_simplex"])
    parser.add_argument("--case", choices=unittest.defaultTestLoader.getTestCaseNames(PinnedImageCases))
    parser.add_argument("--record-prefix", type=Path, default=ROOT / "results/held_image_tests_v1")
    args = parser.parse_args()
    IMAGE_PATHS.update(readout=args.unit, readout_signed=args.signed, readout_simplex=args.simplex)
    if args.case:
        suite = unittest.TestSuite([PinnedImageCases(args.case)])
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        sys.exit(0 if result.wasSuccessful() else 1)
    sys.exit(execute_isolated(args))
