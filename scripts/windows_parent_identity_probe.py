#!/usr/bin/env python3
"""Bounded Windows-only diagnostic; no product or owner qualification is granted."""

import argparse
import contextlib
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

SOURCE_HASHES = {
    "codex-rs/state/src/sqlite_windows_handles.rs": "1b76f334860d442ba0c8ba9875c1d59dc3ea6269a4ecf3b4aff9cc46d7c365a4",
    "codex-rs/state/src/sqlite_windows_security.rs": "1141fd9d10d62e49a0a4d87989db9dd2ebd2bea3d0ab557104f4d6906bbcf8f7",
    "codex-rs/state/src/sqlite_recovery_windows.rs": "39b5e31e262ca2f6c108b81e3c65ffa08ab5dc95713e3cf7a80566c93f1ecf5c",
    "codex-rs/state/src/sqlite_bootstrap_windows.rs": "574022d9479e80654f2389f4e41612bb0bacf5c053438220699be1d2cebd8062",
}
TEMP_PROBE = """use std::os::windows::ffi::OsStrExt;
fn main() {
    let units: Vec<u16> = std::env::temp_dir().as_os_str().encode_wide().collect();
    println!("{units:?}");
}
"""
RETAIN_ACCESS = 0x001200A1
CREATE_ACCESS = 0x0012019F
SHARE_READ_WRITE = 3
SYNCHRONOUS_REPARSE = 0x00200020


class Refusal(Exception):
    def __init__(self, stage, kind, code=None, **details):
        self.record = {"stage": stage, "kind": kind, "code": code, **details}
        super().__init__(json.dumps(self.record, sort_keys=True))


class UnicodeString(C.Structure):
    _fields_ = [("Length", W.USHORT), ("MaximumLength", W.USHORT), ("Buffer", W.LPWSTR)]


class ObjectAttributes(C.Structure):
    _fields_ = [
        ("Length", W.ULONG),
        ("RootDirectory", W.HANDLE),
        ("ObjectName", C.POINTER(UnicodeString)),
        ("Attributes", W.ULONG),
        ("SecurityDescriptor", C.c_void_p),
        ("SecurityQualityOfService", C.c_void_p),
    ]


class IoStatusUnion(C.Union):
    _fields_ = [("Status", C.c_int32), ("Pointer", C.c_void_p)]


class IoStatusBlock(C.Structure):
    _fields_ = [("Status", IoStatusUnion), ("Information", C.c_size_t)]


class BasicInfo(C.Structure):
    _fields_ = [
        (name, C.c_int64)
        for name in ("CreationTime", "LastAccessTime", "LastWriteTime", "ChangeTime")
    ] + [("FileAttributes", W.DWORD)]


class StandardInfo(C.Structure):
    _fields_ = [
        ("AllocationSize", C.c_int64),
        ("EndOfFile", C.c_int64),
        ("NumberOfLinks", W.DWORD),
        ("DeletePending", C.c_ubyte),
        ("Directory", C.c_ubyte),
    ]


class IdInfo(C.Structure):
    _fields_ = [("VolumeSerialNumber", C.c_uint64), ("FileId", C.c_ubyte * 16)]


class SecurityDescriptor(C.Structure):
    _fields_ = [
        ("Revision", C.c_ubyte),
        ("Sbz1", C.c_ubyte),
        ("Control", W.USHORT),
        ("Owner", C.c_void_p),
        ("Group", C.c_void_p),
        ("Sacl", C.c_void_p),
        ("Dacl", C.c_void_p),
    ]


class SecurityAttributes(C.Structure):
    _fields_ = [("Length", W.DWORD), ("Descriptor", C.c_void_p), ("Inherit", W.BOOL)]


class Native:
    def __init__(self):
        self.kernel = C.WinDLL("kernel32", use_last_error=True)
        self.security_api = C.WinDLL("advapi32", use_last_error=True)
        self.ntdll = C.WinDLL("ntdll", use_last_error=True)
        self.handles = contextlib.ExitStack()
        self.facts = []
        self.cleanup_errors = []
        self.context = "initialization"
        self.created_paths = []

        def bind(dll, name, args, result):
            function = getattr(dll, name)
            function.argtypes = args
            function.restype = result
            setattr(self, name, function)

        P = C.c_void_p
        U = W.DWORD
        H = W.HANDLE
        B = W.BOOL
        bind(self.kernel, "GetCurrentProcess", [], H)
        bind(self.kernel, "GetCurrentThread", [], H)
        bind(self.kernel, "CloseHandle", [H], B)
        bind(self.kernel, "LocalFree", [P], P)
        bind(self.kernel, "GetFileType", [H], U)
        bind(self.kernel, "GetFileAttributesW", [W.LPCWSTR], U)
        bind(self.kernel, "CreateFileW", [W.LPCWSTR, U, U, P, U, U, H], H)
        bind(self.kernel, "GetFinalPathNameByHandleW", [H, W.LPWSTR, U, U], U)
        bind(self.kernel, "GetFileInformationByHandleEx", [H, C.c_int, P, U], B)
        bind(self.kernel, "FlushFileBuffers", [H], B)
        bind(self.kernel, "CreateDirectoryW", [W.LPCWSTR, P], B)
        bind(self.security_api, "OpenThreadToken", [H, U, B, C.POINTER(H)], B)
        bind(self.security_api, "OpenProcessToken", [H, U, C.POINTER(H)], B)
        bind(
            self.security_api,
            "GetTokenInformation",
            [H, C.c_int, P, U, C.POINTER(U)],
            B,
        )
        bind(self.security_api, "IsValidSid", [P], B)
        bind(self.security_api, "GetLengthSid", [P], U)
        bind(self.security_api, "ConvertSidToStringSidW", [P, C.POINTER(W.LPWSTR)], B)
        bind(self.security_api, "CreateWellKnownSid", [C.c_int, P, P, C.POINTER(U)], B)
        bind(
            self.security_api,
            "GetSecurityInfo",
            [
                H,
                C.c_int,
                U,
                C.POINTER(P),
                C.POINTER(P),
                C.POINTER(P),
                C.POINTER(P),
                C.POINTER(P),
            ],
            U,
        )
        bind(self.security_api, "IsValidSecurityDescriptor", [P], B)
        bind(self.security_api, "IsValidAcl", [P], B)
        bind(
            self.security_api,
            "GetSecurityDescriptorControl",
            [P, C.POINTER(W.USHORT), C.POINTER(U)],
            B,
        )
        bind(self.security_api, "GetAclInformation", [P, P, U, C.c_int], B)
        bind(self.security_api, "GetAce", [P, U, C.POINTER(P)], B)
        bind(self.security_api, "InitializeAcl", [P, U, U], B)
        bind(self.security_api, "AddAccessAllowedAceEx", [P, U, U, U, P], B)
        bind(self.security_api, "InitializeSecurityDescriptor", [P, U], B)
        bind(self.security_api, "SetSecurityDescriptorOwner", [P, P, B], B)
        bind(self.security_api, "SetSecurityDescriptorDacl", [P, B, P, B], B)
        bind(
            self.security_api,
            "SetSecurityDescriptorControl",
            [P, W.USHORT, W.USHORT],
            B,
        )
        bind(
            self.ntdll,
            "NtCreateFile",
            [
                C.POINTER(H),
                U,
                C.POINTER(ObjectAttributes),
                C.POINTER(IoStatusBlock),
                P,
                U,
                U,
                U,
                U,
                P,
                U,
            ],
            C.c_int32,
        )
        expected = {
            "pointer": 8,
            "UnicodeString": 16,
            "ObjectAttributes": 48,
            "IoStatusBlock": 16,
            "BasicInfo": 40,
            "StandardInfo": 24,
            "IdInfo": 24,
        }
        actual = {
            "pointer": C.sizeof(P),
            **{
                name: C.sizeof(globals()[name])
                for name in expected
                if name != "pointer"
            },
        }
        if actual != expected:
            raise Refusal(
                "diagnostic_abi_layout", "diagnostic", actual=actual, expected=expected
            )

    def ok(self, name, *args):
        if not getattr(self, name)(*args):
            raise Refusal(name, "win32", C.get_last_error(), context=self.context)

    def own(self, handle):
        if not handle or handle == C.c_void_p(-1).value:
            raise Refusal("owned_handle", "policy")
        self.handles.callback(self.close, handle)
        return handle

    def close(self, handle):
        if not self.CloseHandle(handle):
            self.cleanup_errors.append(
                {"api": "CloseHandle", "win32": C.get_last_error()}
            )

    def sid(self, pointer):
        if not pointer or not self.IsValidSid(pointer):
            raise Refusal("IsValidSid", "policy")
        count = int(self.GetLengthSid(pointer))
        if not 8 <= count <= 68 or count % 4:
            raise Refusal("sid_length", "policy", bytes=count)
        return C.string_at(pointer, count)

    def sid_text(self, data):
        storage = C.create_string_buffer(data)
        text = W.LPWSTR()
        self.ok("ConvertSidToStringSidW", storage, C.byref(text))
        try:
            return text.value
        finally:
            self.LocalFree(C.cast(text, C.c_void_p))

    def current_user(self):
        token = W.HANDLE()
        if not self.OpenThreadToken(self.GetCurrentThread(), 8, 1, C.byref(token)):
            error = C.get_last_error()
            if error != 1008:
                raise Refusal("OpenThreadToken", "win32", error)
            self.ok("OpenProcessToken", self.GetCurrentProcess(), 8, C.byref(token))
        if not token.value:
            raise Refusal("token_handle", "policy")
        try:
            needed = W.DWORD()
            success = self.GetTokenInformation(token, 1, None, 0, C.byref(needed))
            error = C.get_last_error()
            if success:
                raise Refusal("GetTokenInformation.size_unexpected_success", "policy")
            if error != 122:
                raise Refusal("GetTokenInformation.size", "win32", error)
            if not 16 <= needed.value <= 65536:
                raise Refusal(
                    "GetTokenInformation.size_bound", "policy", needed=needed.value
                )
            storage = (C.c_size_t * ((needed.value + 7) // 8))()
            self.ok(
                "GetTokenInformation", token, 1, storage, needed.value, C.byref(needed)
            )
            return self.sid(C.c_void_p.from_buffer(storage).value)
        finally:
            if token.value:
                self.close(token)

    def well_known(self, kind):
        storage = (W.DWORD * 17)()
        count = W.DWORD(68)
        self.ok("CreateWellKnownSid", kind, None, storage, C.byref(count))
        return self.sid(C.addressof(storage))

    def metadata(self, handle):
        C.set_last_error(0)
        kind = self.GetFileType(handle)
        if kind == 0:
            error = C.get_last_error()
            if error:
                raise Refusal("GetFileType", "win32", error, context=self.context)
            raise Refusal("GetFileType.disk", "policy", actual_type=kind, last_error=0)
        if kind != 1:
            raise Refusal("GetFileType.disk", "policy", actual_type=kind)
        basic, identity, standard = BasicInfo(), IdInfo(), StandardInfo()
        for label, kind, value in (
            ("FileBasicInfo", 0, basic),
            ("FileIdInfo", 18, identity),
            ("FileStandardInfo", 1, standard),
        ):
            if not self.GetFileInformationByHandleEx(
                handle, kind, C.byref(value), C.sizeof(value)
            ):
                raise Refusal(
                    "GetFileInformationByHandleEx." + label, "win32", C.get_last_error()
                )
        fields = {
            "volume": identity.VolumeSerialNumber,
            "file_id": bytes(identity.FileId).hex(),
            "creation_time": basic.CreationTime,
            "write_time": basic.LastWriteTime,
            "change_time": basic.ChangeTime,
            "attributes": basic.FileAttributes,
            "length": standard.EndOfFile,
            "links": standard.NumberOfLinks,
            "directory": bool(standard.Directory),
        }
        if (
            standard.DeletePending
            or standard.EndOfFile < 0
            or not any(identity.FileId)
            or basic.FileAttributes & 0x400
            or not standard.Directory
        ):
            raise Refusal(
                "directory_metadata",
                "policy",
                actual=fields,
                delete_pending=bool(standard.DeletePending),
            )
        return fields

    def security(self, handle):
        user = self.current_user()
        system, administrators = self.well_known(22), self.well_known(26)
        owner, group, dacl, descriptor = [C.c_void_p() for _ in range(4)]
        result = self.GetSecurityInfo(
            handle,
            1,
            7,
            C.byref(owner),
            C.byref(group),
            C.byref(dacl),
            None,
            C.byref(descriptor),
        )
        try:
            if result:
                raise Refusal("GetSecurityInfo", "win32", int(result))
            if not descriptor.value or not self.IsValidSecurityDescriptor(descriptor):
                raise Refusal("IsValidSecurityDescriptor", "policy")
            if not dacl.value or not self.IsValidAcl(dacl):
                raise Refusal("IsValidAcl.nonnull", "policy")
            owner_bytes = self.sid(owner.value)
            self.facts.append(
                {
                    "stage": "security.owner",
                    "token_user": self.sid_text(user),
                    "owner": self.sid_text(owner_bytes),
                }
            )
            if owner_bytes != user:
                raise Refusal(
                    "security.owner_equals_TokenUser",
                    "policy",
                    token_user=self.sid_text(user),
                    owner=self.sid_text(owner_bytes),
                )
            group_bytes = self.sid(group.value)
            control, revision = W.USHORT(), W.DWORD()
            self.ok(
                "GetSecurityDescriptorControl",
                descriptor,
                C.byref(control),
                C.byref(revision),
            )
            size_info = (W.DWORD * 3)()
            acl_revision = W.DWORD()
            self.ok("GetAclInformation", dacl, size_info, C.sizeof(size_info), 2)
            self.ok("GetAclInformation", dacl, C.byref(acl_revision), 4, 1)
            ace_count, used, free = [int(x) for x in size_info]
            if used < 8 or used + free > 65535 or acl_revision.value > 255:
                raise Refusal(
                    "acl_size_or_revision",
                    "policy",
                    used=used,
                    free=free,
                    revision=acl_revision.value,
                )
            # The security descriptor remains allocated until every bounded ACE/SID copy completes.
            allowed = {user, system, administrators}
            aces = []
            for index in range(ace_count):
                pointer = C.c_void_p()
                self.ok("GetAce", dacl, index, C.byref(pointer))
                offset = (pointer.value or 0) - dacl.value
                if offset < 8 or offset % 4 or offset + 4 > used:
                    raise Refusal(
                        "ace_header_bounds",
                        "policy",
                        index=index,
                        offset=offset,
                        used=used,
                    )
                ace_header = C.string_at(pointer.value, 4)
                kind, flags = ace_header[:2]
                count = int.from_bytes(ace_header[2:4], "little")
                if count < 16 or offset + count > used or kind not in (0, 1):
                    raise Refusal(
                        "ace_size_or_type",
                        "policy",
                        index=index,
                        offset=offset,
                        size=count,
                        kind=kind,
                        used=used,
                    )
                raw = C.string_at(pointer.value, count)
                sid_count = 8 + 4 * raw[9]
                if sid_count > count - 8 or sid_count > 68:
                    raise Refusal(
                        "ace_sid_bounds",
                        "policy",
                        index=index,
                        sid_bytes=sid_count,
                        ace_bytes=count,
                    )
                ace_sid = self.sid(pointer.value + 8)
                if len(ace_sid) != sid_count:
                    raise Refusal("ace_sid_length", "policy", index=index)
                self.facts.append(
                    {
                        "stage": "security.ace",
                        "index": index,
                        "type": kind,
                        "flags": flags,
                        "mask": int.from_bytes(raw[4:8], "little"),
                        "sid": self.sid_text(ace_sid),
                    }
                )
                if kind == 0 and ace_sid not in allowed:
                    raise Refusal(
                        "security.private_allow_ace",
                        "policy",
                        index=index,
                        flags=flags,
                        sid=self.sid_text(ace_sid),
                    )
                aces.append(raw.hex())
            return {
                "owner": owner_bytes.hex(),
                "group": group_bytes.hex(),
                "control": control.value,
                "revision": revision.value,
                "acl_revision": acl_revision.value,
                "aces": aces,
            }
        finally:
            if descriptor.value:
                self.LocalFree(descriptor)

    def snapshot(self, handle):
        before = self.metadata(handle)
        security = self.security(handle)
        after = self.metadata(handle)
        if before != after:
            raise Refusal(
                "snapshot.metadata_changed", "policy", before=before, after=after
            )
        return {"metadata": after, "security": security}

    @contextlib.contextmanager
    def private_security(self):
        user = C.create_string_buffer(self.current_user())
        acl_bytes = 8 + 8 + len(user.raw) - 1
        acl = (W.DWORD * ((acl_bytes + 3) // 4))()
        descriptor = SecurityDescriptor()
        self.ok("InitializeAcl", acl, acl_bytes, 2)
        self.ok("AddAccessAllowedAceEx", acl, 2, 3, 0x001F01FF, user)
        self.ok("InitializeSecurityDescriptor", C.byref(descriptor), 1)
        self.ok("SetSecurityDescriptorOwner", C.byref(descriptor), user, 0)
        self.ok("SetSecurityDescriptorDacl", C.byref(descriptor), 1, acl, 0)
        self.ok("SetSecurityDescriptorControl", C.byref(descriptor), 0x1000, 0x1000)
        yield C.cast(C.byref(descriptor), C.c_void_p)

    def canonical(self, path):
        # This only observes the canonical path, matching Fixture::new's first operation.
        handle = self.CreateFileW(str(path), 0, 7, None, 3, 0x02000000, None)
        if handle == C.c_void_p(-1).value:
            raise Refusal(
                "CreateFileW.canonicalize", "win32", C.get_last_error(), path=str(path)
            )
        try:
            length = self.GetFinalPathNameByHandleW(handle, None, 0, 0)
            if not length:
                raise Refusal(
                    "GetFinalPathNameByHandleW.size", "win32", C.get_last_error()
                )
            output = C.create_unicode_buffer(length + 1)
            actual = self.GetFinalPathNameByHandleW(handle, output, len(output), 0)
            if not actual:
                raise Refusal(
                    "GetFinalPathNameByHandleW.value", "win32", C.get_last_error()
                )
            if actual >= len(output):
                raise Refusal("canonical_path_changed", "policy")
            return Path(output.value)
        finally:
            self.close(handle)

    def canonical_parent(self, path):
        observed = self.canonical(path)
        if str(observed) != str(path):
            raise Refusal(
                "canonical_parent.path_mismatch",
                "policy",
                requested=str(path),
                observed=str(observed),
            )
        for ancestor in (path, *path.parents):
            attributes = self.GetFileAttributesW(str(ancestor))
            if attributes == 0xFFFFFFFF:
                raise Refusal(
                    "GetFileAttributesW.ancestor",
                    "win32",
                    C.get_last_error(),
                    path=str(ancestor),
                )
            if not attributes & 0x10 or attributes & 0x400:
                raise Refusal(
                    "canonical_parent.ancestor_kind",
                    "policy",
                    path=str(ancestor),
                    attributes=attributes,
                )

    def nt_open(self, path, access, *, parent=None, security=None, create=False):
        name = str(path)
        if parent is None:
            if name.startswith("\\\\?\\UNC\\"):
                name = "\\??\\UNC\\" + name[8:]
            elif name.startswith("\\\\?\\"):
                name = "\\??\\" + name[4:]
            else:
                raise Refusal("native_absolute_name", "policy", path=name)
        elif not name or name in (".", "..") or any(c in name for c in "\\/:"):
            raise Refusal("native_child_name", "policy", name=name)
        encoded = name.encode("utf-16-le")
        if len(encoded) > 65532:
            raise Refusal("native_name_length", "policy")
        buffer = C.create_unicode_buffer(name)
        string = UnicodeString(len(encoded), len(encoded) + 2, C.cast(buffer, W.LPWSTR))
        attributes = ObjectAttributes(
            C.sizeof(ObjectAttributes), parent, C.pointer(string), 0, security, None
        )
        handle, io = W.HANDLE(), IoStatusBlock()
        status = self.NtCreateFile(
            C.byref(handle),
            access,
            C.byref(attributes),
            C.byref(io),
            None,
            0,
            SHARE_READ_WRITE,
            2 if create else 1,
            0x21 if create else SYNCHRONOUS_REPARSE,
            None,
            0,
        )
        if status != 0:
            if handle.value:
                self.close(handle)
            raise Refusal(
                "NtCreateFile." + ("create_directory" if create else "open_parent"),
                "ntstatus",
                f"0x{status & 0xFFFFFFFF:08x}",
                path=str(path),
                access=f"0x{access:08x}",
                io_status=f"0x{io.Status.Status & 0xFFFFFFFF:08x}",
            )
        return self.own(handle.value)

    def bind(self, path):
        self.context = "bind_parent:" + str(path)
        self.canonical_parent(path)
        handle = self.nt_open(path, RETAIN_ACCESS)
        before = self.snapshot(handle)
        binding = (path, handle, before)
        self.revalidate(binding)
        return binding

    def revalidate(self, binding):
        path, handle, expected = binding
        self.canonical_parent(path)
        named = self.nt_open(path, RETAIN_ACCESS)
        for label, current in (("retained", handle), ("named", named)):
            observed = self.snapshot(current)
            if observed != expected:
                raise Refusal(
                    "revalidate." + label,
                    "policy",
                    expected=expected,
                    observed=observed,
                )

    def parent_after_children(self, binding):
        path, handle, expected = binding
        self.canonical_parent(path)
        named = self.nt_open(path, RETAIN_ACCESS)
        stable = (
            "volume",
            "file_id",
            "creation_time",
            "attributes",
            "links",
            "directory",
        )
        for label, current in (("retained", handle), ("named", named)):
            observed = self.snapshot(current)
            if observed["security"] != expected["security"] or any(
                observed["metadata"][k] != expected["metadata"][k] for k in stable
            ):
                raise Refusal(
                    "parent_after_children." + label,
                    "policy",
                    expected=expected,
                    observed=observed,
                )

    def sync_directory(self, path):
        retained = self.bind(path)
        writable = self.nt_open(path, CREATE_ACCESS)
        observed = self.snapshot(writable)
        if observed != retained[2]:
            raise Refusal(
                "sync_directory.writable_identity",
                "policy",
                expected=retained[2],
                observed=observed,
            )
        self.context = "sync_directory.flush:" + str(path)
        self.ok("FlushFileBuffers", writable)
        self.revalidate(retained)

    def create_explicit_private_parent(self, path):
        # Diagnostic fixture construction only. It never repairs existing permissions.
        with self.private_security() as security:
            attributes = SecurityAttributes(C.sizeof(SecurityAttributes), security, 0)
            self.ok("CreateDirectoryW", str(path), C.byref(attributes))
        self.created_paths.append(str(path))
        self.facts.append(
            {
                "stage": "diagnostic_private_parent_created",
                "path": str(path),
                "existing_directory_acl_modified": False,
            }
        )
        return self.canonical(path)

    def prepare_child(self, path):
        parent = path.parent
        self.canonical_parent(parent)
        retained_parent = self.bind(parent)
        with self.private_security() as security:
            directory = self.nt_open(
                path.name,
                CREATE_ACCESS,
                parent=retained_parent[1],
                security=security,
                create=True,
            )
        self.created_paths.append(str(path))
        created = self.snapshot(directory)
        self.context = "created_directory.flush:" + str(path)
        self.ok("FlushFileBuffers", directory)
        self.parent_after_children(retained_parent)
        retained = self.bind(path)
        if self.snapshot(directory) != created or retained[2] != created:
            raise Refusal("created_directory_identity", "policy")
        self.sync_directory(path)
        self.sync_directory(parent)
        self.revalidate(retained)
        self.parent_after_children(retained_parent)
        return {"path": str(path), "snapshot": created}


def file_identity(path, line_endings=False):
    before = path.stat()
    data = path.read_bytes()
    after = path.stat()
    stable = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if stable(before) != stable(after):
        raise RuntimeError(f"input changed while reading: {path}")
    record = {
        "path": str(path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    if line_endings:
        record.update(lf_count=data.count(b"\n"), crlf_count=data.count(b"\r\n"))
    return record


def source_identity(repo, expected_head):
    def git(*args):
        return subprocess.run(
            ["git", "--no-replace-objects", "-C", str(repo), *args],
            check=True,
            capture_output=True,
            timeout=30,
        ).stdout

    head = git("rev-parse", "HEAD").decode().strip()
    if head != expected_head:
        raise RuntimeError(f"expected immutable HEAD {expected_head}, observed {head}")
    if git("status", "--porcelain=v1", "-z", "--untracked-files=all"):
        raise RuntimeError("diagnostic requires a clean actual checkout")
    files = {}
    for relative, expected in SOURCE_HASHES.items():
        record = file_identity(repo / relative, line_endings=True)
        blob = git("cat-file", "blob", f"{head}:{relative}")
        record["git_blob_sha256"] = hashlib.sha256(blob).hexdigest()
        if record["git_blob_sha256"] != expected or record["sha256"] != expected:
            raise RuntimeError(
                f"diagnostic source projection changed: {relative}; "
                f"expected={expected}; git_blob={record['git_blob_sha256']}; "
                f"worktree={record['sha256']}; worktree_bytes={record['bytes']}; "
                f"lf_count={record['lf_count']}; crlf_count={record['crlf_count']}"
            )
        files[relative] = record
    return {
        "head": head,
        "tree": git("rev-parse", "HEAD^{tree}").decode().strip(),
        "files": files,
    }


def worker(temp, output):
    result = {
        "kind": "environment diagnostic, not original product execution",
        "qualification_pass_claimed": False,
        "rust_temp_dir": str(temp),
        "cases": [],
        "no_existing_acl_or_owner_change": True,
        "created_paths_retained": [],
    }

    def save():
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    save()
    for case in ("existing_temp_parent", "explicit_private_parent"):
        native = Native()
        record = {"case": case, "status": "in_progress", "facts": native.facts}
        result["cases"].append(record)
        save()
        try:
            parent = native.canonical(temp)
            record["canonical_temp"] = str(parent)
            if case == "explicit_private_parent":
                selected = parent / (
                    "hia-private-parent-diagnostic-" + uuid.uuid4().hex
                )
                parent = native.create_explicit_private_parent(selected)
            record["selected_parent"] = str(parent)
            destination = parent / ("hia-private-child-diagnostic-" + uuid.uuid4().hex)
            record["requested_child"] = str(destination)
            record["observation"] = native.prepare_child(destination)
            record["status"] = "probe_completed_without_refusal"
        except Refusal as error:
            record["status"] = "refused"
            record["first_refusal"] = error.record
        except Exception as error:
            record["status"] = "diagnostic_error"
            record["exception_type"] = type(error).__name__
            record["error"] = str(error)
        finally:
            native.handles.close()
            record["cleanup_errors"] = native.cleanup_errors
            result["created_paths_retained"].extend(native.created_paths)
            save()
    return 0 if all(x["status"] != "diagnostic_error" for x in result["cases"]) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--expected-head")
    parser.add_argument("--rustc", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker-temp", type=Path)
    args = parser.parse_args()
    if sys.platform != "win32":
        raise RuntimeError(
            "this diagnostic requires actual Windows; no target simulation is supported"
        )
    if args.worker_temp is not None:
        return worker(args.worker_temp, args.output)
    if args.repo is None or args.expected_head is None or args.rustc is None:
        parser.error("--repo, --expected-head, and --rustc are required")
    args.output.mkdir(parents=False, exist_ok=False)
    before = None
    receipt = {
        "expected_head": args.expected_head,
        "commands": [],
        "qualification_pass_claimed": False,
        "diagnostic_status": "starting",
        "native_probe_worker_started": False,
        "scope": "read-only standard TEMP observation plus isolated private fixture construction",
    }
    (args.output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    try:
        before = source_identity(args.repo, args.expected_head)
        receipt["source"] = before
        (args.output / "source-before.json").write_text(
            json.dumps(before, indent=2) + "\n"
        )
        version = subprocess.run(
            [str(args.rustc), "-vV"],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        ).stdout
        if not version.startswith("rustc 1.96.0 ") or "-pc-windows-msvc" not in version:
            raise RuntimeError(f"actual pinned Windows Rust 1.96.0 required: {version}")
        receipt["rustc"] = {**file_identity(args.rustc), "verbose_version": version}
        source = args.output / "actual_std_temp_dir.rs"
        source.write_text(TEMP_PROBE, encoding="utf-8")
        binary = args.output / "actual_std_temp_dir.exe"
        argv = [str(args.rustc), "--edition", "2024", str(source), "-o", str(binary)]
        started = time.monotonic()
        p = subprocess.run(
            argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60
        )
        (args.output / "rustc.stdout").write_bytes(p.stdout)
        (args.output / "rustc.stderr").write_bytes(p.stderr)
        receipt["commands"].append(
            {
                "argv": argv,
                "returncode": p.returncode,
                "seconds": time.monotonic() - started,
            }
        )
        if p.returncode:
            raise RuntimeError("actual std::env::temp_dir probe compilation failed")
        p = subprocess.run([str(binary)], check=True, capture_output=True, timeout=10)
        units = json.loads(p.stdout)
        if (
            not isinstance(units, list)
            or not units
            or not all(type(x) is int and 0 <= x <= 65535 for x in units)
        ):
            raise RuntimeError("invalid pinned Rust TEMP output")
        temp = Path(
            b"".join(x.to_bytes(2, "little") for x in units).decode("utf-16-le")
        )
        receipt["temp_probe"] = {
            "source": file_identity(source),
            "binary": file_identity(binary),
            "stdout": p.stdout.decode(),
            "temp": str(temp),
        }
        argv = [
            sys.executable,
            "-I",
            "-S",
            "-B",
            str(Path(__file__).resolve()),
            "--worker-temp",
            str(temp),
            "--output",
            str(args.output / "probe.json"),
        ]
        started = time.monotonic()
        with (
            (args.output / "probe.stdout").open("wb") as stdout,
            (args.output / "probe.stderr").open("wb") as stderr,
        ):
            child = subprocess.Popen(argv, stdout=stdout, stderr=stderr)
            receipt["native_probe_worker_started"] = True
            try:
                returncode = child.wait(timeout=60)
                timed_out = False
            except subprocess.TimeoutExpired:
                child.kill()
                returncode = child.wait(timeout=3)
                timed_out = True
        receipt["commands"].append(
            {
                "argv": argv,
                "returncode": returncode,
                "timed_out": timed_out,
                "seconds": time.monotonic() - started,
            }
        )
        receipt["diagnostic_status"] = (
            "timed_out" if timed_out else "completed" if returncode == 0 else "failed"
        )
        return 1 if timed_out else returncode
    except BaseException as error:
        receipt["diagnostic_status"] = "failed"
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        after_error = None
        try:
            after = source_identity(args.repo, args.expected_head)
            (args.output / "source-after.json").write_text(
                json.dumps(after, indent=2) + "\n"
            )
            receipt["source_unchanged"] = before is not None and after == before
            if before is not None and after != before:
                raise RuntimeError(
                    "diagnostic source identity changed during execution"
                )
        except Exception as error:
            after_error = error
            receipt["diagnostic_status"] = "failed"
            receipt["source_unchanged"] = False
            receipt["source_after_error"] = {
                "type": type(error).__name__,
                "message": str(error),
            }
        receipt["python"] = {"executable": sys.executable, "version": sys.version}
        receipt["script"] = file_identity(Path(__file__).resolve())
        (args.output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        if after_error is not None and sys.exception() is None:
            raise after_error


if __name__ == "__main__":
    raise SystemExit(main())
