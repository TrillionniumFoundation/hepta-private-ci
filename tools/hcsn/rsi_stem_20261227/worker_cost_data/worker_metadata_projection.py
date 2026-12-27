"""Selective top-level JSON projection without decoding excluded value bodies.

Excluded strings/arrays/objects are scanned structurally and can be represented
by an opaque SHA256. No excluded value is returned, printed or used as a model
feature. In particular this module never opens stdin/stdout/stderr files.
"""
import hashlib
import json


def whitespace(data, i):
    while i < len(data) and data[i] in b" \t\r\n":
        i += 1
    return i


def string_end(data, i):
    if i >= len(data) or data[i] != 34:
        raise ValueError("expected JSON string")
    i += 1
    while i < len(data):
        ch = data[i]
        if ch == 92:
            i += 2
        elif ch == 34:
            return i + 1
        elif ch < 32:
            raise ValueError("unescaped string control")
        else:
            i += 1
    raise ValueError("unterminated JSON string")


def value_end(data, i):
    i = whitespace(data, i)
    if i >= len(data):
        raise ValueError("missing value")
    if data[i] == 34:
        return string_end(data, i)
    if data[i] in (91, 123):
        stack = [93 if data[i] == 91 else 125]
        i += 1
        while i < len(data) and stack:
            ch = data[i]
            if ch == 34:
                i = string_end(data, i)
                continue
            if ch in (91, 123):
                stack.append(93 if ch == 91 else 125)
                if len(stack) > 128:
                    raise ValueError("JSON nesting limit")
            elif ch in (93, 125):
                if stack.pop() != ch:
                    raise ValueError("mismatched JSON delimiter")
            i += 1
        if stack:
            raise ValueError("unterminated JSON container")
        return i
    end = i
    while end < len(data) and data[end] not in b",]} \t\r\n":
        end += 1
    if end == i:
        raise ValueError("empty JSON primitive")
    return end


def project(data, allowed, opaque_keys=()):
    if len(data) > 1048576:
        raise ValueError("metadata size limit")
    values, hashes, keys = {}, {}, []
    i = whitespace(data, 0)
    if data[i:i + 1] != b"{":
        raise ValueError("expected top-level object")
    i = whitespace(data, i + 1)
    while data[i:i + 1] != b"}":
        end = string_end(data, i)
        if end - i > 256:
            raise ValueError("unexpected metadata key length")
        key = json.loads(data[i:end])
        if key in keys:
            raise ValueError("duplicate metadata key")
        keys.append(key)
        i = whitespace(data, end)
        if data[i:i + 1] != b":":
            raise ValueError("missing colon")
        start = whitespace(data, i + 1)
        end = value_end(data, start)
        if key in allowed:
            values[key] = json.loads(data[start:end])
        if key in opaque_keys:
            hashes[key] = hashlib.sha256(data[start:end]).hexdigest()
        i = whitespace(data, end)
        if data[i:i + 1] == b"}":
            break
        if data[i:i + 1] != b",":
            raise ValueError("missing comma")
        i = whitespace(data, i + 1)
    if whitespace(data, i + 1) != len(data):
        raise ValueError("trailing JSON data")
    return values, hashes, keys


REQUEST_ALLOW = frozenset({"job_id", "launch_nonce", "request_fingerprint", "request_digest", "created_unix_ms", "at_unix_ms", "timeout_seconds", "cpu_quota_percent", "memory_max_bytes", "nice", "executable", "stdin_sha256", "stdin_bytes", "stdin_size"})
REQUEST_OPAQUE = frozenset({"args", "cwd", "default_cwd", "env", "stdin_path", "idempotency_key", "stdin", "executable"})


def executable_class(value):
    if not isinstance(value, str):
        return "unknown"
    name = value.rstrip("/").rsplit("/", 1)[-1].lower()
    if name in {"python", "python3", "python3.10", "python3.11", "python3.12", "python3.13", "python3.14", "pypy3"}:
        return "python"
    if name in {"bash", "sh", "zsh", "dash"}:
        return "shell"
    if name in {"cargo", "rustc", "cmake", "make", "ninja", "gcc", "g++", "cc", "clang", "clang++", "ctest"}:
        return "build_tool"
    if name in {"git", "gh"}:
        return "repository_tool"
    if name in {"rg", "grep", "find", "ls", "stat", "du", "df", "head", "tail", "wc", "cat", "sed", "awk"}:
        return "filesystem_inspection"
    if name in {"ps", "pgrep", "uname", "free", "lscpu", "lspci", "nvidia-smi", "rocm-smi", "systemctl"}:
        return "system_tool"
    if name in {"node", "nodejs", "deno", "julia", "ruby", "perl"}:
        return "other_language_runtime"
    if name.startswith("hepta-"):
        return "hepta_binary"
    return "other_excluded"
