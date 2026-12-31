"""Bounded metadata-only filtering. No SDK/provider imports or execution."""
import hashlib
import json
import re

TRACE_LIMIT = 8 * 1024 * 1024
LINE_LIMIT = 16 * 1024
CANDIDATE_LIMIT = 128
SYSCALLS = ("open", "openat", "openat2", "newfstatat", "stat", "lstat",
            "statx", "access", "faccessat", "faccessat2")
ERRNOS = frozenset(("ENOENT", "ENOTDIR", "EACCES", "EPERM", "ELOOP",
                   "ENOEXEC", "ENAMETOOLONG", "EIO", "ESTALE", "ENOMEM",
                   "EMFILE", "ENFILE", "EINVAL", "EFAULT", "ENOSYS",
                   "EINTR", "EAGAIN", "EROFS", "EBADF", "ETXTBSY"))
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
CALL = re.compile(
    rb"^(?:(?:\[pid +[0-9]+\]|[0-9]+) +)?"
    rb"([a-z0-9_]+)\((.*)\)\s*=\s*-1\s+(E[A-Z0-9_]+)(?:\s|$)")
HEX_STRING = re.compile(rb'"((?:\\x[0-9a-fA-F]{2})*)"')
EXTENSION = re.compile(
    r"([A-Za-z_][A-Za-z0-9_]*)(?:\.cpython-[A-Za-z0-9_-]+|\.abi3)?\.so\Z")
CACHE = re.compile(
    r"([A-Za-z_][A-Za-z0-9_]*)\.cpython-[0-9]+(?:\.opt-[0-9]+)?\.pyc\Z")


class Rejected(Exception):
    """The code is a fixed local enum, never an external exception message."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise Rejected("duplicate_json_key")
        result[key] = value
    return result


def json_bytes(raw, limit):
    if type(raw) is not bytes or len(raw) > limit:
        raise Rejected("json_byte_limit")
    def bad_constant(_):
        raise Rejected("nonfinite_json_number")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=bad_constant)


def module_candidate(path, roots):
    """roots is an already frozen tuple of (scope, exact absolute prefix)."""
    for scope, prefix in roots:
        if not path.startswith(prefix):
            continue
        relative = path[len(prefix):]
        parts = relative.split("/")
        if not parts or any(x in ("", ".", "..") for x in parts):
            return None
        leaf = parts.pop()
        if parts and parts[-1] == "__pycache__":
            parts.pop()
            match = CACHE.fullmatch(leaf)
            if not match:
                return None
            leaf = match.group(1)
        elif leaf.endswith(".py"):
            leaf = leaf[:-3]
        else:
            match = EXTENSION.fullmatch(leaf)
            if not match:
                return None
            leaf = match.group(1)
        if leaf != "__init__":
            parts.append(leaf)
        if not parts or any(not NAME.fullmatch(x) for x in parts):
            return None
        name = ".".join(parts)
        if len(name) > 192:
            return None
        return scope, name
    return None


class TraceFilter:
    def __init__(self, roots):
        self.roots = tuple(sorted(roots, key=lambda x: -len(x[1])))
        if (not self.roots or len(self.roots) > 4 or
                any(type(a) is not str or type(b) is not str or
                    not b.startswith("/") or not b.endswith("/")
                    for a, b in self.roots)):
            raise Rejected("root_contract")
        self.buffer = bytearray()
        self.finished = False
        self.digest = hashlib.sha256()
        self.rows = {}
        self.work = dict(bytes_observed=0, complete_lines=0,
                         failed_call_lines=0, parse_skipped=0,
                         nonmodule_or_outside_scope=0,
                         candidate_attempts=0, candidate_events=0, unique_candidates=0,
                         final_partial_line_bytes=0)

    def feed(self, data):
        if self.finished:
            raise Rejected("trace_already_finished")
        if type(data) is not bytes:
            raise Rejected("trace_chunk_type")
        self.work["bytes_observed"] += len(data)
        self.digest.update(data)
        if self.work["bytes_observed"] > TRACE_LIMIT:
            raise Rejected("trace_byte_limit")
        self.buffer.extend(data)
        while True:
            pos = self.buffer.find(b"\n")
            if pos < 0:
                if len(self.buffer) > LINE_LIMIT:
                    raise Rejected("trace_line_limit")
                return
            if pos > LINE_LIMIT:
                raise Rejected("trace_line_limit")
            line = bytes(self.buffer[:pos])
            del self.buffer[:pos + 1]
            self.work["complete_lines"] += 1
            self._line(line)

    def _line(self, line):
        # Unfinished/resumed calls are intentionally not stitched or inferred.
        match = CALL.match(line)
        if not match or match.group(1).decode("ascii") not in SYSCALLS:
            self.work["parse_skipped"] += 1
            return
        self.work["failed_call_lines"] += 1
        errno = match.group(3).decode("ascii")
        if errno not in ERRNOS:
            self.work["parse_skipped"] += 1
            return
        args = match.group(2)
        strings = list(HEX_STRING.finditer(args))
        if len(strings) != 1 or args.count(b'"') != 2:
            self.work["parse_skipped"] += 1
            return
        encoded = strings[0].group(1)
        try:
            path = bytes.fromhex(encoded.replace(b"\\x", b"").decode("ascii"))
            path = path.decode("ascii")
        except (ValueError, UnicodeError):
            self.work["parse_skipped"] += 1
            return
        if "\x00" in path:
            self.work["parse_skipped"] += 1
            return
        candidate = module_candidate(path, self.roots)
        if candidate is None:
            self.work["nonmodule_or_outside_scope"] += 1
            return
        self.work["candidate_attempts"] += 1
        key = candidate + (errno,)
        if key not in self.rows:
            if len(self.rows) >= CANDIDATE_LIMIT:
                raise Rejected("candidate_limit")
            self.rows[key] = 0
        self.rows[key] += 1
        self.work["candidate_events"] += 1
        self.work["unique_candidates"] = len(self.rows)

    def finish(self):
        if not self.finished:
            self.work["final_partial_line_bytes"] = len(self.buffer)
            self.buffer.clear()
            self.finished = True

    def public(self):
        return {
            "kind": "failed_file_lookup_candidates_not_exception_names",
            "actual_exception_type": None, "actual_missing_module": None,
            "lookup_coverage_complete": False,
            "trace_bytes_observed_sha256": self.digest.hexdigest(),
            "work": dict(self.work),
            "candidates": [
                {"scope": scope, "module": module, "errno": errno, "events": n}
                for (scope, module, errno), n in sorted(self.rows.items())
            ],
        }


KINDS = frozenset(("network_timeout", "network_connection", "tls_failure",
    "tls_certificate", "dependency_missing", "interrupted",
    "cached_authorization", "account_identity", "dns_failure", "os_error",
    "json_decode", "url_error", "unclassified"))
SAFE_CODES = frozenset(("AUTH_KEYRING_PLATFORM_UNVERIFIED",
    "AUTH_KEYRING_BACKEND_UNVERIFIED", "AUTH_KEYRING_PROBE_TIMEOUT",
    "AUTH_KEYRING_UNAVAILABLE", "AUTH_KEYRING_LOCKED",
    "AUTH_USER_INTERACTION_REQUIRED", "AUTH_REFRESH_TOKEN_REQUIRED",
    "AUTH_VALID_CACHED_CREDENTIALS_REQUIRED",
    "account_identity_non_success_response", "account_identity_response_too_large",
    "account_identity_request_failed", "account_identity_unavailable"))
ERROR_CODES = frozenset(("NO_READY_ACCOUNT", "PROVIDER_RESPONSE_INVALID",
    "PROVIDER_OBSERVATION_TIMEOUT", "PROVIDER_LAUNCH_FAILED",
    "PROVIDER_RESPONSE_TOO_LARGE", "BOOTSTRAP_OPERATION_FAILED",
    "COLAB_SOURCE_LIMIT_EXCEEDED", "ACCOUNT_OR_REQUEST_BUSY"))


def plan_projection(raw):
    result = {"json_parsed": False, "top_ok": None, "error_code": None,
              "other_error_code": False, "readiness_failures": [],
              "traversal_complete": False}
    value = json_bytes(raw, 4 * 1024 * 1024)
    if type(value) is not dict:
        raise Rejected("plan_json_object")
    result["json_parsed"] = True
    if type(value.get("ok")) is bool:
        result["top_ok"] = value["ok"]
    error = value.get("error")
    if type(error) is dict and type(error.get("code")) is str:
        if error["code"] in ERROR_CODES:
            result["error_code"] = error["code"]
        else:
            result["other_error_code"] = True
    stack, visited = [(value, 0)], 0
    while stack:
        item, depth = stack.pop()
        visited += 1
        if visited > 2048 or depth > 16:
            raise Rejected("plan_projection_structure_limit")
        if type(item) is dict:
            common = {"schema", "provider", "stage", "kind"}
            if item.get("schema") == "hepta.readiness.failure.v1":
                if (not common <= set(item) or set(item) - common - {"safe_code"}
                        or item.get("provider") != "colab"
                        or item.get("stage") not in
                           {"backend_construction", "inventory", "readiness"}
                        or type(item.get("kind")) is not str
                        or item["kind"] not in KINDS
                        or ("safe_code" in item and
                            (type(item["safe_code"]) is not str or
                             item["safe_code"] not in SAFE_CODES))):
                    raise Rejected("plan_readiness_schema")
                if len(result["readiness_failures"]) >= 16:
                    raise Rejected("plan_diagnostic_limit")
                result["readiness_failures"].append(dict(item))
            stack.extend((x, depth + 1) for x in item.values()
                         if type(x) in (dict, list))
        elif type(item) is list:
            stack.extend((x, depth + 1) for x in item
                         if type(x) in (dict, list))
    result["traversal_complete"] = True
    return result
