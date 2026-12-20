"""Read only the fixed public tokenizer archive; no model, network, or target API."""
import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path
import tarfile
import unicodedata

# The generated standalone probe prepends these two exact frozen source payloads.


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def reconstruct_from_source(encoded, digest):
    source = base64.b64decode(encoded, validate=True)
    need(sha(source) == digest, "exact independent reconstruction source")
    parsed = ast.parse(source)
    names = {"EOS_IDS", "PRINTABLE", "TOKENIZER_FILES"}
    selected = [node for node in parsed.body if isinstance(node, ast.FunctionDef) and node.name == "reconstruct_token_bytes"
                or isinstance(node, ast.Assign) and all(isinstance(target, ast.Name) and target.id in names for target in node.targets)]
    need(len(selected) == 4, "exact three constants and reconstruction function")
    namespace = {"need": need}
    exec(compile(ast.Module(body=selected, type_ignores=[]), "<fixed-independent-reconstruction>", "exec"), namespace)
    return namespace["reconstruct_token_bytes"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    raw = args.archive.read_bytes()
    need(len(raw) == 2062324 and sha(raw) == "294383522a6dadbcb0452781383da64d8de0bcce11bf5c3cd72a5cb1c5217335", "fixed failed-run tokenizer archive")
    with tarfile.open(args.archive, "r:gz") as archive:
        member = archive.getmember("TOKENIZER_ORIGINAL.json")
        need(member.isfile() and member.size == 11422654, "fixed tokenizer original member")
        tokenizer_raw = archive.extractfile(member).read()
        config_member = archive.getmember("TOKENIZER_CONFIG_ORIGINAL.json")
        need(config_member.isfile() and config_member.size == 9732, "fixed tokenizer config member")
        config_raw = archive.extractfile(config_member).read()
    need(sha(tokenizer_raw) == "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4", "fixed tokenizer bytes")
    need(sha(config_raw) == "d5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101", "fixed tokenizer config bytes")
    definition = json.loads(tokenizer_raw)
    need(definition["normalizer"] == {"type": "NFC"} and definition["model"]["type"] == "BPE", "actual exact NFC/BPE definition")
    need(definition["decoder"] == {"type": "ByteLevel", "add_prefix_space": False, "trim_offsets": False, "use_regex": False}, "actual fixed ByteLevel decoder")
    previous = reconstruct_from_source(PREVIOUS_SOURCE_B64, PREVIOUS_SOURCE_SHA256)
    current = reconstruct_from_source(CURRENT_SOURCE_B64, CURRENT_SOURCE_SHA256)
    try:
        previous(definition)
    except ValueError as error:
        need(str(error) == "unnormalized BPE", "specific historical guard failure")
    else:
        raise AssertionError("historical guard unexpectedly admitted NFC")
    table = current(definition)
    need(table == previous(dict(definition, normalizer=None)), "byte table unchanged from identity-normalizer reference")
    forbidden = [{"type": "NFD"}, {"type": "NFKC"}, {"type": "NFKD"}, {"type": "Lowercase"},
                 {"type": "Sequence", "normalizers": [{"type": "NFC"}]}, {"type": "NFC", "extra": False}, "NFC", False, []]
    for normalizer in forbidden:
        try:
            current(dict(definition, normalizer=normalizer))
        except ValueError:
            pass
        else:
            raise AssertionError("unapproved normalizer admitted")
    for first in range(128):
        text = chr(first)
        need(unicodedata.normalize("NFC", text) == text and not unicodedata.decomposition(text)
             and unicodedata.combining(text) == 0, "ASCII singleton fixed point")
        for second in range(128):
            pair = text + chr(second)
            need(unicodedata.normalize("NFC", pair) == pair, "ASCII pair fixed point")
    payload = json.dumps([[token, value.decode("ascii")] for token, value in sorted(table.items())], ensure_ascii=False, separators=(",", ":")).encode()
    result = {"schema": "hepta.ndu.independent-real-nfc-tokenizer-verification.v1", "passed": True,
        "archive_bytes": len(raw), "archive_sha256": sha(raw), "tokenizer_bytes": len(tokenizer_raw), "tokenizer_sha256": sha(tokenizer_raw),
        "config_sha256": sha(config_raw), "normalizer": definition["normalizer"], "model_type": definition["model"]["type"],
        "decoder": definition["decoder"], "ordinary_ascii_token_count": len(table), "ordinary_table_canonical_sha256": sha(payload),
        "one_byte_coverage": len({value[0] for value in table.values() if len(value) == 1}),
        "previous_guard_rejected_actual_nfc": True, "byte_table_equal_to_identity_reference": True,
        "unapproved_normalizers_rejected": len(forbidden), "ascii_singletons_checked": 128, "ascii_pairs_checked": 16384,
        "python_unicode_version": unicodedata.unidata_version, "current_source_sha256": CURRENT_SOURCE_SHA256,
        "previous_source_sha256": PREVIOUS_SOURCE_SHA256, "model_calls": 0, "gpu_calls": 0, "scoring_targets_read": False,
        "live_tokenizer_and_processor_checks_still_required": True}
    need(not args.out.exists(), "do not overwrite probe output")
    args.out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
