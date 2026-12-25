"""Pure request identity from the one published protocol; no tool capability."""
import re
from pathlib import Path

from qualification_io import read_json

TOOLS = {
    "source": "hia_artifact", "workload": "hia_artifact",
    "objective": "hia_artifact", "cost": "hia_artifact",
    "context": "hia_context", "candidate": "hia_candidate",
    "core_verify": "hia_verify", "emit": "hia_emit",
    "encoding": "hia_verify", "lowering": "hia_verify",
    "evaluate": "hia_evaluate",
}
STAGES = tuple(TOOLS)
PREFIX_PATTERN = r"ndu-hia-posterior16-29c21622-20261225-v[1-9][0-9]*"


def identity_from_documents(stage, protocol, profile):
    if stage not in TOOLS:
        raise ValueError("unsupported frozen identity stage")
    prefix = protocol["request_identity"]["prefix"]
    if type(prefix) is not str or re.fullmatch(PREFIX_PATTERN, prefix) is None:
        raise ValueError("invalid protocol request identity prefix")
    if len(prefix.encode("ascii")) + 1 + max(map(len, STAGES)) > 192:
        raise ValueError("protocol request identity exceeds tool key bound")
    catalog = profile["catalog_sha256"]
    if type(catalog) is not str or re.fullmatch("[0-9a-f]{64}", catalog) is None:
        raise ValueError("invalid published catalog identity")
    return {"prefix": prefix, "request_key": prefix + "/" + stage,
            "catalog_sha256": catalog, "tool": "mcp__codex_apps__h_" + TOOLS[stage]}


def expected_identity(stage, source):
    source = Path(source)
    return identity_from_documents(stage, read_json(source / "PROTOCOL.json"),
                                   read_json(source / "CONTEXT_PROFILE.json"))


def validate_request_identity(request, expected):
    if (request.get("tool") != expected["tool"]
            or request.get("arguments", {}).get("request_key") != expected["request_key"]
            or request.get("arguments", {}).get("catalog_sha256") != expected["catalog_sha256"]):
        raise ValueError("request differs from frozen tool/key/catalog")
