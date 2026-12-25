"""Admit the pinned fast ByteLevel tokenizer before any constrained model call."""
from dataclasses import dataclass, field
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path

from mask_fsa import MAX_BYTES, MaskFSA, TokenBytes, require

EOS_IDS = (151643, 151645)
FILE_IDENTITIES = {
    "tokenizer.json": (11422654, "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"),
    "tokenizer_config.json": (9732, "d5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101"),
}
LIBRARY_VERSIONS = {"transformers": "4.51.3", "tokenizers": "0.21.4"}
PRINTABLE = frozenset(range(32, 127))-{95}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def byte_alphabet() -> tuple[str, ...]:
    """The canonical, bijective GPT-2/ByteLevel byte alphabet, indexed by byte."""
    direct = list(range(33, 127))+list(range(161, 173))+list(range(174, 256))
    result = {byte: chr(byte) for byte in direct}
    for offset, byte in enumerate(value for value in range(256) if value not in result):
        result[byte] = chr(256+offset)
    return tuple(result[byte] for byte in range(256))


def output_contract(definition, special_ids):
    """Exclude encode-only padding/truncation state; retain all decode-relevant data."""
    return {"decoder": definition.get("decoder"), "normalizer": definition.get("normalizer"),
            "model_type": definition["model"]["type"], "vocab": definition["model"]["vocab"],
            "added_tokens": sorted(definition["added_tokens"], key=lambda row: row["id"]),
            "special_ids": sorted(special_ids)}


def contract_digest(definition, special_ids):
    raw = json.dumps(output_contract(definition, special_ids), sort_keys=True,
                     ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return digest(raw)


def inspect_bytelevel_definition(definition, special_ids, eos_ids):
    """Inspect data only. This function alone is not a live-tokenizer admission."""
    decoder = definition.get("decoder")
    require(isinstance(decoder, dict) and decoder.get("type") == "ByteLevel",
            "only a sole ByteLevel decoder is supported")
    require(set(decoder) <= {"type", "add_prefix_space", "trim_offsets", "use_regex"},
            "unrecognized ByteLevel decoder configuration")
    require(all(type(value) is bool for key, value in decoder.items() if key != "type"),
            "invalid ByteLevel decoder options")
    require(definition.get("normalizer") in (None, {"type": "NFC"})
            and definition["model"]["type"] == "BPE",
            "only identity or exact NFC BPE contracts are supported")
    special = tuple(special_ids)
    eos = tuple(eos_ids)
    require(all(type(value) is int and value >= 0 for value in (*special, *eos)), "invalid special IDs")
    require(eos and len(set(eos)) == len(eos), "empty or duplicate EOS IDs")
    added = definition["added_tokens"]
    require(all(type(row["id"]) is int and row["id"] >= 0 and type(row["special"]) is bool
                and type(row["content"]) is str and row["content"] for row in added), "invalid added token")
    require(len({row["id"] for row in added}) == len(added), "duplicate added token IDs")
    registered = {row["id"] for row in added if row["special"]}
    require(set(eos) <= registered and set(eos) <= set(special), "EOS must be registered special tokens")
    excluded = set(special) | {row["id"] for row in added}
    inverse = {char: byte for byte, char in enumerate(byte_alphabet())}
    vocab = definition["model"]["vocab"]
    require(isinstance(vocab, dict) and vocab, "missing BPE vocabulary")
    require(all(type(token) is str and type(value) is int and value >= 0
                for token, value in vocab.items()), "invalid base vocabulary entry")
    require(len(set(vocab.values())) == len(vocab), "duplicate base vocabulary IDs")
    payloads, rejected = {}, {"added_or_special": 0, "unmapped_alphabet": 0, "non_ascii_or_length": 0}
    for token, token_id in vocab.items():
        if token_id in excluded:
            rejected["added_or_special"] += 1
            continue
        if any(char not in inverse for char in token):
            rejected["unmapped_alphabet"] += 1
            continue
        raw = bytes(inverse[char] for char in token)
        if not 1 <= len(raw) <= MAX_BYTES or any(byte not in PRINTABLE for byte in raw):
            rejected["non_ascii_or_length"] += 1
            continue
        payloads[token_id] = raw
    one_byte = {raw[0]: token_id for token_id, raw in payloads.items() if len(raw) == 1}
    require(set(one_byte) == PRINTABLE, "missing printable one-byte coverage, including known spaces")
    table = TokenBytes(payloads)
    return table, {"contract_sha256": contract_digest(definition, special),
                   "normalizer": definition.get("normalizer"),
                   "base_vocabulary_entries": len(vocab), "admitted_ascii_tokens": len(payloads),
                   "excluded_base_entries": rejected, "excluded_added_ids": sorted(excluded),
                   "one_byte_coverage_count": len(one_byte)}


def verify_ascii_normalizer(tokenizer):
    """Observe the pinned live NFC backend on ASCII; do not infer Unicode closure."""
    definition = json.loads(tokenizer.backend_tokenizer.to_str())
    require(definition.get("normalizer") == {"type": "NFC"}, "the pinned normalizer must be exact NFC")
    normalizer = tokenizer.backend_tokenizer.normalizer
    require(normalizer is not None, "the pinned NFC backend is missing")
    alphabet = "".join(map(chr, range(128)))
    bounded = (alphabet, alphabet[::-1], ("\"\x00_ '\\\t\n"*8)[:63], "a"*63)
    sequences = [""]+list(alphabet)+[left+right for left in alphabet for right in alphabet]+list(bounded)
    for text in sequences:
        require(normalizer.normalize_str(text) == text, "live NFC changes an admitted ASCII observation")
    return {"configuration": {"type": "NFC"}, "domain": "U+0000..U+007F",
            "empty_string_checks": 1, "ascii_singleton_checks": 128,
            "ascii_ordered_pair_checks": 16384, "bounded_ascii_sequence_checks": len(bounded),
            "maximum_observed_sequence_length": max(map(len, bounded)),
            "general_unicode_concatenation_claim": False}


def verify_decode_observations(tokenizer, table, eos_ids):
    """Exhaust singleton decoding and bounded concatenations on the actual object."""
    ids = sorted(table.payloads)

    def verify_batch(sequences, skip_special=False):
        actual = tokenizer.batch_decode(sequences, skip_special_tokens=skip_special,
                                        clean_up_tokenization_spaces=False)
        expected = [b"".join(table.payloads[token] for token in seq if token not in eos_ids).decode("ascii")
                    for seq in sequences]
        require(actual == expected, "live tokenizer decoding differs from admitted ASCII bytes")

    for offset in range(0, len(ids), 256):
        verify_batch([[token] for token in ids[offset:offset+256]])
    groups, current, byte_count = [], [], 0
    for token in ids:
        size = len(table.payloads[token])
        if current and (len(current) == 256 or byte_count+size > 4096):
            groups.append(current)
            current, byte_count = [], 0
        current.append(token)
        byte_count += size
    if current:
        groups.append(current)
    concatenations = len(groups)
    singles = [token for token in ids if len(table.payloads[token]) == 1]
    groups.extend([[left, right] for left in singles for right in singles])
    for offset in range(0, len(groups), 256):
        verify_batch(groups[offset:offset+256])
    verify_batch([[token] for token in eos_ids], skip_special=True)
    return {"single_token_checks": len(ids), "all_token_concatenation_groups": concatenations,
            "one_byte_ordered_pair_checks": len(singles)**2, "terminal_eos_checks": len(eos_ids)}


@dataclass(frozen=True)
class TokenizerAdmission:
    table: TokenBytes
    eos_ids: tuple[int, ...]
    receipt: dict
    _tokenizer: object = field(repr=False, compare=False)
    _contract_sha256: str = field(init=False, repr=False)

    def __post_init__(self):
        # A mutable report must not become the authority for a later live binding.
        object.__setattr__(self, "_contract_sha256", self.receipt["definition"]["contract_sha256"])

    def verify_binding(self, tokenizer):
        require(tokenizer is self._tokenizer, "tokenizer object changed after admission")
        definition = json.loads(tokenizer.backend_tokenizer.to_str())
        current = contract_digest(definition, tokenizer.all_special_ids)
        require(current == self._contract_sha256, "live tokenizer contract changed")

    def complete(self, tokenizer, machine: MaskFSA, token_ids):
        self.verify_binding(tokenizer)
        require(machine.tokens is self.table and machine.eos_ids == frozenset(self.eos_ids),
                "FSA token/EOS binding differs from admission")
        expected = machine.complete(token_ids)
        plain = tokenizer.decode(list(token_ids[:-1]), skip_special_tokens=False,
                                 clean_up_tokenization_spaces=False)
        terminal = tokenizer.decode(list(token_ids), skip_special_tokens=True,
                                    clean_up_tokenization_spaces=False)
        require(plain == terminal == expected, "whole output decoding violates the raw-byte contract")
        return expected


def admit_fixed_tokenizer(tokenizer, model_directory: Path) -> TokenizerAdmission:
    """Require the real pinned files/libraries and every live observation; no fallback."""
    versions = {name: metadata.version(name) for name in LIBRARY_VERSIONS}
    require(versions == LIBRARY_VERSIONS, "tokenizer libraries differ from the fixed versions")
    require(getattr(tokenizer, "is_fast", False) is True, "a fast tokenizer is required")
    require(type(tokenizer).__module__ == "transformers.models.qwen2.tokenization_qwen2_fast"
            and type(tokenizer).__name__ == "Qwen2TokenizerFast", "unexpected tokenizer implementation")
    files, documents = {}, {}
    for name, (size, expected_sha) in FILE_IDENTITIES.items():
        path = Path(model_directory)/name
        require(path.stat().st_size == size, "pinned tokenizer file length differs: "+name)
        raw = path.read_bytes()
        require(len(raw) == size and digest(raw) == expected_sha, "pinned tokenizer file differs: "+name)
        files[name] = {"bytes": size, "sha256": expected_sha}
        documents[name] = json.loads(raw)
    definition = json.loads(tokenizer.backend_tokenizer.to_str())
    special_ids = tokenizer.all_special_ids
    require(output_contract(definition, special_ids) == output_contract(documents["tokenizer.json"], special_ids),
            "live tokenizer differs from the pinned output contract")
    require(documents["tokenizer.json"].get("normalizer") == {"type": "NFC"},
            "the pinned original normalizer must be exact NFC")
    table, inspection = inspect_bytelevel_definition(definition, special_ids, EOS_IDS)
    normalizer_observations = verify_ascii_normalizer(tokenizer)
    observations = verify_decode_observations(tokenizer, table, EOS_IDS)
    receipt = {"schema": "hepta.ndu.live-ascii-tokenizer-admission.v1", "passed": True,
               "files": files, "libraries": versions, "definition": inspection, "observations": observations,
               "normalizer_observations": normalizer_observations,
               "eos_token_ids": list(EOS_IDS), "model_calls": 0}
    return TokenizerAdmission(table, EOS_IDS, receipt, tokenizer)
