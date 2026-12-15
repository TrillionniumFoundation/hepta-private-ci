"""Bounded transport and signature verification for external receipt envelopes.

An authenticated envelope does not prove deployment, recovery, rollback, operator
acceptance, provider authorization, or independent control of signing keys.
Typed deployment evidence remains the separate authority for those claims.
"""

import base64
from dataclasses import asdict, dataclass, fields, is_dataclass
import hashlib
import json
import os
from pathlib import Path
import ssl
import stat
import subprocess
import tempfile
from types import MappingProxyType
from typing import Mapping
from urllib.parse import urlparse
from urllib.request import HTTPSHandler, HTTPRedirectHandler, Request, build_opener

from .clock_window_policy import ClockPolicy, validate_signed_window
from .control_plane import (
    EngineeringError,
    canonical_json,
    checked_sha256,
    semantic_digest,
)
from .evidence import HmacTrustStore, SignatureTrustStore

EXTERNAL_RECEIPT_SCHEMA = "hepta.control-engineering-external-receipt.v1"
MAX_EXTERNAL_RECEIPT_BYTES = 1_048_576
MAX_PUBLIC_KEY_BYTES = 65_536
MAX_SIGNATURE_BYTES = 16_384
MAX_SIGNATURE_TEXT_BYTES = 4 * ((MAX_SIGNATURE_BYTES + 2) // 3)
MAX_JSON_DEPTH = 64
MAX_PAYLOAD_NODES = 4096
REQUIRED_EXTERNAL_ROLES = (
    "distributed_lease_fence",
    "immutable_audit_anchor",
    "key_custody:source_authority",
    "key_custody:ci_executor",
    "key_custody:independent_evaluator",
    "key_custody:integration_terminal_observer",
    "independent_ci_completion",
    "integration_terminal_observer",
    "target_deployment_observer",
    "rollback_rehearsal_observer",
    "operator_acceptance",
)


@dataclass(frozen=True)
class ExternalProductionReceipt:
    role: str
    provider: str
    provider_instance: str
    issuer: str
    signing_identity: str
    source_commit: str
    source_tree: str
    target_digest: str
    evidence_digest: str
    evidence_class: str
    observed_unix_ns: int
    expires_unix_ns: int
    nonce: str
    signature: str = ""
    schema: str = EXTERNAL_RECEIPT_SCHEMA


@dataclass(frozen=True)
class PublicKeyBinding:
    public_key_path: str
    algorithm: str


@dataclass(frozen=True)
class ProductionEvidenceDecision:
    source_commit: str
    source_tree: str
    target_digest: str
    verified_roles: tuple[str, ...]
    evidence_digest: str
    production_evidence_complete: bool
    deployment_observed: bool
    rollback_rehearsed: bool
    operator_accepted: bool
    runtime_authority: bool = False
    merge_authority: bool = False
    activation_authority: bool = False
    promotion_authority: bool = False
    release_authority: bool = False
    external_effect_authority: bool = False
    envelope_verified: bool = False
    typed_acceptance_verified: bool = False
    provider_authorization_verified: bool = False
    signing_key_independence_verified: bool = False


def _bounded_text(value: object, code: str, maximum: int = 256) -> str:
    if not isinstance(value, str) or not value or "\x00" in value:
        raise EngineeringError(code)
    try:
        if len(value) > maximum or len(value.encode("utf-8")) > maximum:
            raise EngineeringError(code)
    except UnicodeError:
        raise EngineeringError(code) from None
    return value


def _read_regular_file(path: str | Path, maximum: int, code: str) -> bytes:
    """Bound the read before allocation, using the same regular-file descriptor."""
    try:
        source = Path(path)
        initial = source.lstat()
        if not stat.S_ISREG(initial.st_mode) or initial.st_size > maximum:
            raise EngineeringError(code)
        flags = (
            os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
        )
        descriptor = os.open(source, flags)
        with os.fdopen(descriptor, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if (
                not stat.S_ISREG(opened.st_mode)
                or (opened.st_dev, opened.st_ino) != (initial.st_dev, initial.st_ino)
                or opened.st_size > maximum
            ):
                raise EngineeringError(code)
            raw = stream.read(maximum + 1)
    except (OSError, TypeError, ValueError):
        raise EngineeringError(code) from None
    if not raw or len(raw) > maximum:
        raise EngineeringError(code)
    return raw


def _decode_json(
    raw: bytes, maximum: int, code: str, duplicate_code: str | None = None
) -> object:
    if not isinstance(raw, bytes) or not raw or len(raw) > maximum:
        raise EngineeringError(code)
    try:
        text = raw.decode("utf-8")
        depth = 0
        quoted = False
        escaped = False
        for character in text:
            if quoted:
                if escaped:
                    escaped = False
                elif character == "\\":
                    escaped = True
                elif character == '"':
                    quoted = False
            elif character == '"':
                quoted = True
            elif character in "[{":
                depth += 1
                if depth > MAX_JSON_DEPTH:
                    raise EngineeringError(code)
            elif character in "]}":
                depth -= 1
                if depth < 0:
                    raise EngineeringError(code)

        def unique_pairs(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise EngineeringError(duplicate_code or code)
                result[key] = value
            return result

        def reject_constant(_value):
            raise EngineeringError(code)

        return json.loads(
            text, object_pairs_hook=unique_pairs, parse_constant=reject_constant
        )
    except EngineeringError:
        raise
    except (UnicodeError, ValueError, RecursionError):
        raise EngineeringError(code) from None


def _check_payload_bound(value: object, code: str) -> None:
    """Bound structured inputs before canonical serialization or dataclass copying."""
    nodes = 0
    text_bytes = 0
    active = set()

    def walk(item, depth):
        nonlocal nodes, text_bytes
        nodes += 1
        if nodes > MAX_PAYLOAD_NODES or depth > MAX_JSON_DEPTH:
            raise EngineeringError(code)
        if item is None or type(item) is bool:
            return
        if type(item) is int:
            if item.bit_length() > 128:
                raise EngineeringError(code)
            return
        if isinstance(item, str):
            if len(item) > MAX_EXTERNAL_RECEIPT_BYTES:
                raise EngineeringError(code)
            try:
                text_bytes += len(item.encode("utf-8"))
            except UnicodeError:
                raise EngineeringError(code) from None
            if text_bytes > MAX_EXTERNAL_RECEIPT_BYTES:
                raise EngineeringError(code)
            return
        identity = id(item)
        if identity in active:
            raise EngineeringError(code)
        active.add(identity)
        try:
            if is_dataclass(item) and not isinstance(item, type):
                for field in fields(item):
                    walk(field.name, depth + 1)
                    walk(getattr(item, field.name), depth + 1)
            elif isinstance(item, Mapping):
                for key, child in item.items():
                    if not isinstance(key, str):
                        raise EngineeringError(code)
                    walk(key, depth + 1)
                    walk(child, depth + 1)
            elif isinstance(item, (tuple, list, set, frozenset)):
                for child in item:
                    walk(child, depth + 1)
            else:
                raise EngineeringError(code)
        finally:
            active.remove(identity)

    walk(value, 0)


def _receipt_shape(receipt: ExternalProductionReceipt) -> None:
    if not isinstance(receipt, ExternalProductionReceipt):
        raise EngineeringError("external_evidence_receipt")
    for name in (
        "role",
        "provider",
        "provider_instance",
        "issuer",
        "signing_identity",
        "source_commit",
        "source_tree",
        "target_digest",
        "evidence_digest",
        "evidence_class",
        "nonce",
        "schema",
    ):
        _bounded_text(getattr(receipt, name), "external_evidence_" + name)
    if (
        not isinstance(receipt.signature, str)
        or len(receipt.signature) > MAX_SIGNATURE_TEXT_BYTES
        or "\x00" in receipt.signature
    ):
        raise EngineeringError("external_evidence_signature")
    try:
        receipt.signature.encode("ascii")
    except UnicodeError:
        raise EngineeringError("external_evidence_signature") from None
    for name in ("observed_unix_ns", "expires_unix_ns"):
        value = getattr(receipt, name)
        if type(value) is not int or not 0 <= value <= 2**63 - 1:
            raise EngineeringError("external_evidence_time")


def _receipt_from_json(value: object, code: str) -> ExternalProductionReceipt:
    if not isinstance(value, dict):
        raise EngineeringError(code)
    try:
        receipt = ExternalProductionReceipt(**value)
    except TypeError:
        raise EngineeringError(code) from None
    _receipt_shape(receipt)
    return receipt


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise EngineeringError("external_provider_redirect_rejected")


class HttpsJsonReceiptProvider:
    def __init__(
        self,
        endpoint: str,
        *,
        allowed_hosts: tuple[str, ...],
        timeout_seconds: int = 15,
        authorization_env: str | None = None,
        ssl_context: ssl.SSLContext | None = None,
        maximum_response_bytes: int = MAX_EXTERNAL_RECEIPT_BYTES,
    ):
        try:
            parsed = urlparse(endpoint)
            port = parsed.port
        except (TypeError, ValueError):
            raise EngineeringError("external_provider_endpoint") from None
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.fragment
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise EngineeringError("external_provider_endpoint")
        if (
            not isinstance(allowed_hosts, tuple)
            or not allowed_hosts
            or len(allowed_hosts) > 128
            or any(
                not isinstance(host, str) or not host or len(host) > 253
                for host in allowed_hosts
            )
            or parsed.hostname not in allowed_hosts
        ):
            raise EngineeringError("external_provider_host")
        if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 60:
            raise EngineeringError("external_provider_timeout")
        if (
            type(maximum_response_bytes) is not int
            or not 1 <= maximum_response_bytes <= MAX_EXTERNAL_RECEIPT_BYTES
        ):
            raise EngineeringError("external_provider_response_limit")
        if authorization_env is not None:
            _bounded_text(authorization_env, "external_provider_authorization")
        self.endpoint = endpoint
        self.timeout_seconds = timeout_seconds
        self.authorization_env = authorization_env
        self.maximum_response_bytes = maximum_response_bytes
        self._context = (
            ssl.create_default_context() if ssl_context is None else ssl_context
        )
        self._check_tls_context()
        self._opener = build_opener(_NoRedirect(), HTTPSHandler(context=self._context))

    def _check_tls_context(self) -> None:
        if (
            not isinstance(self._context, ssl.SSLContext)
            or self._context.verify_mode != ssl.CERT_REQUIRED
            or self._context.check_hostname is not True
        ):
            raise EngineeringError("external_provider_tls_authentication")

    def fetch(self, request_body: Mapping[str, object]) -> ExternalProductionReceipt:
        self._check_tls_context()
        if not isinstance(request_body, Mapping):
            raise EngineeringError("external_provider_request")
        _check_payload_bound(request_body, "external_provider_request")
        payload = canonical_json(dict(request_body))
        if len(payload) > MAX_EXTERNAL_RECEIPT_BYTES:
            raise EngineeringError("external_provider_request")
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "hepta-control-engineering/1",
        }
        if self.authorization_env is not None:
            token = os.environ.get(self.authorization_env)
            if (
                not token
                or len(token) > 8192
                or any(
                    ord(character) < 32 or ord(character) > 126 for character in token
                )
            ):
                raise EngineeringError("external_provider_authorization")
            headers["Authorization"] = "Bearer " + token
        request = Request(self.endpoint, data=payload, headers=headers, method="POST")
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
                if type(response.status) is not int or not 200 <= response.status < 300:
                    raise EngineeringError("external_provider_response")
                if response.headers.get_content_type() != "application/json":
                    raise EngineeringError("external_provider_response")
                raw = response.read(self.maximum_response_bytes + 1)
        except EngineeringError:
            raise
        except Exception as error:
            raise EngineeringError("external_provider_unavailable") from error
        value = _decode_json(
            raw, self.maximum_response_bytes, "external_provider_response"
        )
        return _receipt_from_json(value, "external_provider_response")


@dataclass(frozen=True)
class _FrozenPublicKey:
    pem: bytes
    algorithm: str
    fingerprint: str


def _der_item(data: bytes, offset: int) -> tuple[int, bytes, int]:
    if offset + 2 > len(data):
        raise EngineeringError("public_key_encoding")
    tag, first = data[offset], data[offset + 1]
    offset += 2
    if first < 128:
        size = first
    else:
        count = first & 127
        if not 1 <= count <= 4 or offset + count > len(data) or data[offset] == 0:
            raise EngineeringError("public_key_encoding")
        size = int.from_bytes(data[offset : offset + count], "big")
        if size < 128:
            raise EngineeringError("public_key_encoding")
        offset += count
    end = offset + size
    if end > len(data):
        raise EngineeringError("public_key_encoding")
    return tag, data[offset:end], end


def _public_key_algorithm(der: bytes, requested: str) -> None:
    tag, outer, end = _der_item(der, 0)
    if tag != 0x30 or end != len(der):
        raise EngineeringError("public_key_encoding")
    tag, algorithm, _end = _der_item(outer, 0)
    if tag != 0x30:
        raise EngineeringError("public_key_encoding")
    tag, oid, _end = _der_item(algorithm, 0)
    if tag != 0x06:
        raise EngineeringError("public_key_encoding")
    supported = {
        "ed25519": {bytes.fromhex("2b6570")},
        "rsa-pss-sha256": {
            bytes.fromhex("2a864886f70d010101"),
            bytes.fromhex("2a864886f70d01010a"),
        },
        "ecdsa-sha256": {bytes.fromhex("2a8648ce3d0201")},
    }
    if oid not in supported.get(requested, set()):
        raise EngineeringError("public_key_algorithm_type")


class OpenSslPublicKeyTrustStore:
    """Verify using bounded immutable public keys; never access a signing key.

    Fingerprints identify the loaded SPKI keys. They do not independently bind
    a provider role, prove separate key custody, or authorize production actions.
    """

    def __init__(self, bindings: Mapping[tuple[str, str], PublicKeyBinding]):
        if not isinstance(bindings, Mapping) or not 1 <= len(bindings) <= 256:
            raise EngineeringError("public_key_bindings")
        frozen = {}
        for identity, binding in bindings.items():
            if not isinstance(identity, tuple) or len(identity) != 2:
                raise EngineeringError("public_key_identity")
            for item in identity:
                _bounded_text(item, "public_key_identity")
            if not isinstance(binding, PublicKeyBinding):
                raise EngineeringError("public_key_binding")
            if not isinstance(binding.algorithm, str) or binding.algorithm not in {
                "ed25519",
                "rsa-pss-sha256",
                "ecdsa-sha256",
            }:
                raise EngineeringError("public_key_algorithm")
            pem = _read_regular_file(
                binding.public_key_path, MAX_PUBLIC_KEY_BYTES, "public_key_path"
            )
            with tempfile.TemporaryDirectory(prefix="hepta-public-key-") as temporary:
                root = Path(temporary)
                public = root / "public.pem"
                der_file = root / "public.der"
                public.write_bytes(pem)
                try:
                    result = subprocess.run(
                        [
                            "/usr/bin/openssl",
                            "pkey",
                            "-pubin",
                            "-in",
                            str(public),
                            "-pubout",
                            "-outform",
                            "DER",
                            "-out",
                            str(der_file),
                        ],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=10,
                        check=False,
                    )
                except (OSError, subprocess.TimeoutExpired):
                    raise EngineeringError("public_key_unavailable") from None
                if result.returncode != 0:
                    raise EngineeringError("public_key_encoding")
                der = _read_regular_file(
                    der_file, MAX_PUBLIC_KEY_BYTES, "public_key_encoding"
                )
            _public_key_algorithm(der, binding.algorithm)
            frozen[identity] = _FrozenPublicKey(
                pem, binding.algorithm, hashlib.sha256(der).hexdigest()
            )
        self._bindings = MappingProxyType(frozen)
        self._public_key_fingerprints = MappingProxyType(
            {identity: key.fingerprint for identity, key in frozen.items()}
        )

    @property
    def public_key_fingerprints(self) -> Mapping[tuple[str, str], str]:
        return self._public_key_fingerprints

    def sign(self, value: object, issuer: str, signing_identity: str) -> str:
        raise RuntimeError("external_private_key_unavailable")

    def verify(
        self, value: object, issuer: str, signing_identity: str, signature: str
    ) -> bool:
        if not isinstance(issuer, str) or not isinstance(signing_identity, str):
            return False
        binding = self._bindings.get((issuer, signing_identity))
        if (
            binding is None
            or not isinstance(signature, str)
            or not 1 <= len(signature) <= MAX_SIGNATURE_TEXT_BYTES
        ):
            return False
        try:
            signature_bytes = base64.b64decode(signature, validate=True)
            if not signature_bytes or len(signature_bytes) > MAX_SIGNATURE_BYTES:
                return False
            _check_payload_bound(value, "external_signature_payload")
            payload = HmacTrustStore.payload(value)
        except (ValueError, TypeError, UnicodeError, EngineeringError):
            return False
        if len(payload) > MAX_EXTERNAL_RECEIPT_BYTES:
            return False
        with tempfile.TemporaryDirectory(
            prefix="hepta-external-signature-"
        ) as temporary:
            root = Path(temporary)
            public = root / "public.pem"
            payload_path = root / "payload"
            signature_path = root / "signature"
            public.write_bytes(binding.pem)
            payload_path.write_bytes(payload)
            signature_path.write_bytes(signature_bytes)
            if binding.algorithm == "ed25519":
                command = [
                    "/usr/bin/openssl",
                    "pkeyutl",
                    "-verify",
                    "-pubin",
                    "-inkey",
                    str(public),
                    "-rawin",
                    "-in",
                    str(payload_path),
                    "-sigfile",
                    str(signature_path),
                ]
            else:
                command = [
                    "/usr/bin/openssl",
                    "dgst",
                    "-sha256",
                    "-verify",
                    str(public),
                    "-signature",
                    str(signature_path),
                ]
                if binding.algorithm == "rsa-pss-sha256":
                    command.extend(
                        [
                            "-sigopt",
                            "rsa_padding_mode:pss",
                            "-sigopt",
                            "rsa_pss_saltlen:-1",
                        ]
                    )
                command.append(str(payload_path))
            try:
                result = subprocess.run(
                    command,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=10,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                return False
            return result.returncode == 0


def _sha1(value: str, label: str) -> str:
    if (
        not isinstance(value, str)
        or len(value) != 40
        or any(character not in "0123456789abcdef" for character in value)
        or value == "0" * 40
    ):
        raise EngineeringError(label)
    return value


def verify_external_production_bundle(
    receipts: Mapping[str, ExternalProductionReceipt],
    trust_store: SignatureTrustStore,
    *,
    expected_source_commit: str,
    expected_source_tree: str,
    expected_target_digest: str,
    now_ns: int,
    clock_policy: ClockPolicy = ClockPolicy(),
) -> ProductionEvidenceDecision:
    """Authenticate envelope bindings without claiming typed production acceptance."""
    _sha1(expected_source_commit, "external_source_commit")
    _sha1(expected_source_tree, "external_source_tree")
    checked_sha256(expected_target_digest, "external_target_digest")
    if (
        not isinstance(receipts, Mapping)
        or len(receipts) != len(REQUIRED_EXTERNAL_ROLES)
        or set(receipts) != set(REQUIRED_EXTERNAL_ROLES)
    ):
        raise EngineeringError("external_evidence_role_set")
    seen_identities = set()
    verified = []
    for role in REQUIRED_EXTERNAL_ROLES:
        receipt = receipts[role]
        _receipt_shape(receipt)
        if (
            receipt.schema != EXTERNAL_RECEIPT_SCHEMA
            or receipt.role != role
            or receipt.source_commit != expected_source_commit
            or receipt.source_tree != expected_source_tree
            or receipt.target_digest != expected_target_digest
            or receipt.evidence_class != "external_observation"
        ):
            raise EngineeringError("external_evidence_binding")
        folded = " ".join(
            (receipt.provider, receipt.provider_instance, receipt.evidence_class)
        ).casefold()
        if any(
            marker in folded for marker in ("fixture", "reference", "test-only", "mock")
        ):
            raise EngineeringError("external_evidence_fixture")
        checked_sha256(receipt.evidence_digest, "external_evidence_digest")
        validate_signed_window(
            receipt.observed_unix_ns,
            receipt.expires_unix_ns,
            now_ns=now_ns,
            policy=clock_policy,
            label="external_evidence",
        )
        identity = (receipt.provider_instance, receipt.signing_identity)
        if identity in seen_identities:
            raise EngineeringError("external_evidence_role_collision")
        seen_identities.add(identity)
        if (
            trust_store.verify(
                receipt, receipt.issuer, receipt.signing_identity, receipt.signature
            )
            is not True
        ):
            raise EngineeringError("external_evidence_signature")
        verified.append(
            {
                "role": role,
                "provider": receipt.provider,
                "providerInstance": receipt.provider_instance,
                "signingIdentity": receipt.signing_identity,
                "receiptDigest": semantic_digest(asdict(receipt)),
            }
        )
    evidence_digest = semantic_digest(
        {
            "sourceCommit": expected_source_commit,
            "sourceTree": expected_source_tree,
            "targetDigest": expected_target_digest,
            "verified": verified,
        }
    )
    return ProductionEvidenceDecision(
        expected_source_commit,
        expected_source_tree,
        expected_target_digest,
        tuple(REQUIRED_EXTERNAL_ROLES),
        evidence_digest,
        False,
        False,
        False,
        False,
        envelope_verified=True,
    )


def load_external_receipts(path: str | Path) -> dict[str, ExternalProductionReceipt]:
    raw = _read_regular_file(path, MAX_EXTERNAL_RECEIPT_BYTES, "external_evidence_file")
    value = _decode_json(raw, MAX_EXTERNAL_RECEIPT_BYTES, "external_evidence_file")
    if not isinstance(value, dict) or not 1 <= len(value) <= len(
        REQUIRED_EXTERNAL_ROLES
    ):
        raise EngineeringError("external_evidence_file")
    result = {}
    for role, receipt in value.items():
        _bounded_text(role, "external_evidence_file")
        result[role] = _receipt_from_json(receipt, "external_evidence_file")
    return result
