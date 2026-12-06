#!/usr/bin/env python3
"""Owned Windows credential files and a bounded, non-detachable child tree.

The wrapper opts into this implementation only during native qualification.
Security checks use opened handles, not localized icacls output or chmod.
"""

from contextlib import contextmanager
import ctypes as C
import os
from pathlib import Path
import signal
import struct
import subprocess
import tempfile
import time
import uuid


DWORD, WORD, HANDLE, POINTER = C.c_uint32, C.c_uint16, C.c_void_p, C.c_void_p
FILE_ALL_ACCESS = 0x001F01FF
READ_CONTROL = 0x00020000
INVALID_HANDLE = C.c_void_p(-1).value


class SecurityAttributes(C.Structure):
    _fields_ = [("length", DWORD), ("descriptor", POINTER), ("inherit", C.c_int)]


class FileInformation(C.Structure):
    _fields_ = [
        ("attributes", DWORD),
        ("times", DWORD * 6),
        ("volume", DWORD),
        ("size_high", DWORD),
        ("size_low", DWORD),
        ("links", DWORD),
        ("index_high", DWORD),
        ("index_low", DWORD),
    ]


class JobLimits(C.Structure):
    _fields_ = [
        ("process_time", C.c_int64),
        ("job_time", C.c_int64),
        ("flags", DWORD),
        ("minimum_working_set", C.c_size_t),
        ("maximum_working_set", C.c_size_t),
        ("active_process_limit", DWORD),
        ("affinity", C.c_size_t),
        ("priority", DWORD),
        ("scheduling", DWORD),
    ]


class ExtendedJobLimits(C.Structure):
    _fields_ = [
        ("basic", JobLimits),
        ("io", C.c_uint64 * 6),
        ("memory", C.c_size_t * 4),
    ]


class JobAccounting(C.Structure):
    _fields_ = [
        ("times", C.c_int64 * 4),
        ("page_faults", DWORD),
        ("total_processes", DWORD),
        ("active_processes", DWORD),
        ("terminated_processes", DWORD),
    ]


def require(value):
    if not value:
        raise OSError("Windows credential operation failed")
    return value


class WindowsSecurity:
    def __init__(self):
        if os.name != "nt":
            raise ValueError("native Windows credential security is required")
        self.kernel = C.WinDLL("kernel32", use_last_error=True)
        self.security = C.WinDLL("advapi32", use_last_error=True)
        signatures = {
            "GetCurrentProcess": (HANDLE, []),
            "CloseHandle": (C.c_int, [HANDLE]),
            "LocalFree": (POINTER, [POINTER]),
            "CreateDirectoryW": (C.c_int, [C.c_wchar_p, POINTER]),
            "CreateFileW": (
                HANDLE,
                [C.c_wchar_p, DWORD, DWORD, POINTER, DWORD, DWORD, HANDLE],
            ),
            "GetFileInformationByHandle": (C.c_int, [HANDLE, POINTER]),
            "GetFileType": (DWORD, [HANDLE]),
            "WriteFile": (C.c_int, [HANDLE, POINTER, DWORD, POINTER, POINTER]),
            "ReadFile": (C.c_int, [HANDLE, POINTER, DWORD, POINTER, POINTER]),
            "CreateJobObjectW": (HANDLE, [POINTER, C.c_wchar_p]),
            "SetInformationJobObject": (C.c_int, [HANDLE, C.c_int, POINTER, DWORD]),
            "AssignProcessToJobObject": (C.c_int, [HANDLE, HANDLE]),
            "QueryInformationJobObject": (
                C.c_int,
                [HANDLE, C.c_int, POINTER, DWORD, POINTER],
            ),
            "TerminateJobObject": (C.c_int, [HANDLE, DWORD]),
            "ResumeThread": (DWORD, [HANDLE]),
        }
        for name, (result, arguments) in signatures.items():
            function = getattr(self.kernel, name)
            function.restype, function.argtypes = result, arguments
        signatures = {
            "OpenProcessToken": (C.c_int, [HANDLE, DWORD, POINTER]),
            "GetTokenInformation": (
                C.c_int,
                [HANDLE, C.c_int, POINTER, DWORD, POINTER],
            ),
            "ConvertSidToStringSidW": (C.c_int, [POINTER, POINTER]),
            "ConvertStringSecurityDescriptorToSecurityDescriptorW": (
                C.c_int,
                [C.c_wchar_p, DWORD, POINTER, POINTER],
            ),
            "GetSecurityInfo": (
                DWORD,
                [HANDLE, C.c_int, DWORD, POINTER, POINTER, POINTER, POINTER, POINTER],
            ),
            "GetSecurityDescriptorControl": (C.c_int, [POINTER, POINTER, POINTER]),
            "GetAclInformation": (C.c_int, [POINTER, POINTER, DWORD, C.c_int]),
            "GetAce": (C.c_int, [POINTER, DWORD, POINTER]),
            "IsValidSid": (C.c_int, [POINTER]),
            "GetLengthSid": (DWORD, [POINTER]),
            "EqualSid": (C.c_int, [POINTER, POINTER]),
        }
        for name, (result, arguments) in signatures.items():
            function = getattr(self.security, name)
            function.restype, function.argtypes = result, arguments
        self.owner = self.current_owner()

    def sid_string(self, sid):
        text = POINTER()
        require(self.security.ConvertSidToStringSidW(sid, C.byref(text)))
        try:
            return C.wstring_at(text)
        finally:
            self.kernel.LocalFree(text)

    def current_owner(self):
        token, size = HANDLE(), DWORD()
        require(
            self.security.OpenProcessToken(
                self.kernel.GetCurrentProcess(), 8, C.byref(token)
            )
        )
        try:
            self.security.GetTokenInformation(token, 1, None, 0, C.byref(size))
            require(size.value)
            data = C.create_string_buffer(size.value)
            require(
                self.security.GetTokenInformation(token, 1, data, size, C.byref(size))
            )
            return self.sid_string(C.cast(data, C.POINTER(POINTER))[0])
        finally:
            self.kernel.CloseHandle(token)

    @contextmanager
    def descriptor(self):
        descriptor = POINTER()
        require(
            self.security.ConvertStringSecurityDescriptorToSecurityDescriptorW(
                f"O:{self.owner}D:P(A;;FA;;;{self.owner})", 1, C.byref(descriptor), None
            )
        )
        try:
            yield SecurityAttributes(C.sizeof(SecurityAttributes), descriptor, False)
        finally:
            self.kernel.LocalFree(descriptor)

    @contextmanager
    def handle(self, path, *, directory=False, create=None):
        access = (
            READ_CONTROL
            | 0x80
            | (0 if directory else (0x40010000 if create else 0x80000000))
        )
        flags = (
            0x00200000
            | (0x02000000 if directory else 0x100)
            | (0x04000000 if create else 0)
        )
        handle = self.kernel.CreateFileW(
            str(path),
            access,
            3 if directory else 7,
            C.byref(create) if create else None,
            1 if create else 3,
            flags,
            None,
        )
        if handle in (None, INVALID_HANDLE):
            raise OSError("Windows credential file could not be opened")
        try:
            self.validate_handle(handle, directory=directory)
            yield handle
        finally:
            self.kernel.CloseHandle(handle)

    def validate_handle(self, handle, *, directory):
        info = FileInformation()
        require(self.kernel.GetFileInformationByHandle(handle, C.byref(info)))
        if (
            self.kernel.GetFileType(handle) != 1
            or info.attributes & 0x400
            or bool(info.attributes & 0x10) != directory
            or (
                not directory
                and (info.links != 1 or info.size_high or info.size_low > 16384)
            )
        ):
            raise ValueError("credential object is not a private regular object")
        owner, acl, descriptor = POINTER(), POINTER(), POINTER()
        require(
            self.security.GetSecurityInfo(
                handle,
                1,
                5,
                C.byref(owner),
                None,
                C.byref(acl),
                None,
                C.byref(descriptor),
            )
            == 0
        )
        try:
            control, revision, acl_info, ace = WORD(), DWORD(), (DWORD * 3)(), POINTER()
            require(
                self.security.GetSecurityDescriptorControl(
                    descriptor, C.byref(control), C.byref(revision)
                )
            )
            if (
                not owner
                or self.sid_string(owner) != self.owner
                or not acl
                or not control.value & 0x1000
            ):
                raise ValueError("credential owner or protected DACL is invalid")
            require(
                self.security.GetAclInformation(acl, acl_info, C.sizeof(acl_info), 2)
            )
            if acl_info[0] != 1:
                raise ValueError("credential DACL grants additional principals")
            require(self.security.GetAce(acl, 0, C.byref(ace)))
            kind, flags, size, mask = struct.unpack("<BBHI", C.string_at(ace, 8))
            sid = ace.value + 8
            if (
                kind != 0
                or flags != 0
                or mask != FILE_ALL_ACCESS
                or size < 16
                or not self.security.IsValidSid(sid)
                or size != 8 + self.security.GetLengthSid(sid)
                or not self.security.EqualSid(owner, sid)
            ):
                raise ValueError("credential DACL is not exclusive to its owner")
        finally:
            self.kernel.LocalFree(descriptor)

    @contextmanager
    def credential_file(self, contents):
        if len(contents) > 16384:
            raise ValueError("credential file exceeds bound")
        directory = Path(tempfile.gettempdir()) / (
            "hepta-bazel-api-" + uuid.uuid4().hex
        )
        path = directory / "credentials.json"
        with self.descriptor() as descriptor:
            require(self.kernel.CreateDirectoryW(str(directory), C.byref(descriptor)))
            try:
                # Excluding FILE_SHARE_DELETE keeps the validated directory stable.
                with self.handle(directory, directory=True):
                    try:
                        with self.handle(path, create=descriptor) as handle:
                            written = DWORD()
                            require(
                                self.kernel.WriteFile(
                                    handle,
                                    contents,
                                    len(contents),
                                    C.byref(written),
                                    None,
                                )
                            )
                            require(written.value == len(contents))
                            # DELETE_ON_CLOSE also retires the secret if the
                            # owning wrapper is terminated without Python finally.
                            yield path
                    finally:
                        path.unlink(missing_ok=True)
            finally:
                directory.rmdir()

    def read_file(self, path):
        path = Path(path)
        if not path.is_absolute():
            raise ValueError("credential path must be absolute")
        with self.handle(path.parent, directory=True), self.handle(path) as handle:
            buffer, count = C.create_string_buffer(16385), DWORD()
            require(
                self.kernel.ReadFile(handle, buffer, len(buffer), C.byref(count), None)
            )
            if count.value > 16384:
                raise ValueError("credential file exceeds bound")
            return buffer.raw[: count.value]

    def run_bazel(self, command, environment):
        # CPython's native adapter preserves its normal Windows argv/environment
        # conversion while exposing the suspended process and primary thread.
        import _winapi

        job = require(self.kernel.CreateJobObjectW(None, None))
        process = thread = None
        duplicated = []
        previous = {}
        interrupted = None
        assigned = False
        try:
            limits = ExtendedJobLimits()
            limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            require(
                self.kernel.SetInformationJobObject(
                    job, 9, C.byref(limits), C.sizeof(limits)
                )
            )
            current = _winapi.GetCurrentProcess()
            for stream in (-10, -11, -12):
                handle = _winapi.GetStdHandle(stream)
                descriptor = None
                try:
                    if handle in (None, -1, INVALID_HANDLE):
                        import msvcrt

                        descriptor = os.open(
                            os.devnull, os.O_RDONLY if stream == -10 else os.O_WRONLY
                        )
                        handle = msvcrt.get_osfhandle(descriptor)
                    duplicated.append(
                        _winapi.DuplicateHandle(current, handle, current, 0, True, 2)
                    )
                finally:
                    if descriptor is not None:
                        os.close(descriptor)
            startup = subprocess.STARTUPINFO()
            startup.dwFlags = subprocess.STARTF_USESTDHANDLES
            startup.hStdInput, startup.hStdOutput, startup.hStdError = duplicated
            startup.lpAttributeList = {"handle_list": duplicated}
            process, thread, _, _ = _winapi.CreateProcess(
                None,
                subprocess.list2cmdline(command),
                None,
                None,
                True,
                4 | subprocess.CREATE_NEW_PROCESS_GROUP,
                environment,
                None,
                startup,
            )
            # No child instruction executes before the entire descendant tree
            # belongs to this non-breakaway, kill-on-close job.
            require(self.kernel.AssignProcessToJobObject(job, process))
            assigned = True

            def stop(signum, frame):
                nonlocal interrupted
                interrupted = 128 + signum
                require(self.kernel.TerminateJobObject(job, interrupted))

            for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGBREAK):
                previous[signum] = signal.signal(signum, stop)
            require(self.kernel.ResumeThread(thread) != 0xFFFFFFFF)
            while True:
                state = _winapi.WaitForSingleObject(process, 100)
                require(state in (0, 258))
                if state == 0:
                    break
            return (
                interrupted
                if interrupted is not None
                else _winapi.GetExitCodeProcess(process)
            )
        finally:
            try:
                if process is not None:
                    # Retire descendants even if the direct child exited first.
                    require(self.kernel.TerminateJobObject(job, interrupted or 1))
                    if not assigned:
                        _winapi.TerminateProcess(process, 1)
                    if _winapi.WaitForSingleObject(process, 10000) != 0:
                        _winapi.TerminateProcess(process, 1)
                        require(_winapi.WaitForSingleObject(process, 10000) == 0)
                    deadline = time.monotonic() + 10
                    while True:
                        accounting = JobAccounting()
                        require(
                            self.kernel.QueryInformationJobObject(
                                job, 1, C.byref(accounting), C.sizeof(accounting), None
                            )
                        )
                        if accounting.active_processes == 0:
                            break
                        if time.monotonic() >= deadline:
                            raise OSError(
                                "Windows credential child tree did not retire"
                            )
                        time.sleep(0.05)
            finally:
                for signum, handler in previous.items():
                    signal.signal(signum, handler)
                self.kernel.CloseHandle(job)
                for handle in [thread, process, *duplicated]:
                    if handle is not None:
                        _winapi.CloseHandle(handle)
