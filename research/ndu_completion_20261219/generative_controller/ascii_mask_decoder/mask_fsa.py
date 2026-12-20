"""Finite ASCII-mask language over nonempty token-byte strings; no model calls."""
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping, Sequence

MAX_BYTES = 63
HOLE = ord("_")


class ConstraintError(ValueError):
    """The supplied bytes, token path, or completion violate the fixed contract."""


def require(condition, message):
    if not condition:
        raise ConstraintError(message)


def ascii_mask_bytes(damaged: str) -> bytes:
    require(type(damaged) is str and damaged.isascii(), "mask must be an ASCII string")
    raw = damaged.encode("ascii")
    require(len(raw) <= MAX_BYTES, "mask exceeds 63 bytes")
    require(all(32 <= byte <= 126 for byte in raw), "mask contains a control byte")
    return raw


def current_caption_mask(damaged: str) -> bytes:
    """Admit the existing cohort's alternating-character damage convention."""
    raw = ascii_mask_bytes(damaged)
    require(4 <= len(raw), "cohort captions require at least four bytes")
    require(raw[0] != 32 and raw[-1] != 32, "cohort captions have no outer spaces")
    require(all(byte != HOLE if index % 2 == 0 else byte in (HOLE, 32)
                for index, byte in enumerate(raw)), "mask differs from the frozen damage convention")
    return raw


def matches(byte: int, mask_byte: int) -> bool:
    return (33 <= byte <= 126 and byte != HOLE) if mask_byte == HOLE else byte == mask_byte


@dataclass(frozen=True)
class TokenBytes:
    """A copied immutable byte table; tokenizer admission is a separate obligation."""

    payloads: Mapping[int, bytes]
    _children: tuple = field(init=False, repr=False)
    _terminal: tuple = field(init=False, repr=False)

    def __post_init__(self):
        copied = dict(self.payloads)
        require(copied, "empty ordinary-token table")
        children, terminal = [{}], [[]]
        for token_id, payload in sorted(copied.items()):
            require(type(token_id) is int and token_id >= 0, "invalid ordinary token ID")
            require(type(payload) is bytes and 1 <= len(payload) <= MAX_BYTES,
                    "ordinary tokens must advance one through 63 bytes")
            require(all(32 <= byte <= 126 for byte in payload), "ordinary token is not printable ASCII")
            node = 0
            for byte in payload:
                if byte not in children[node]:
                    children[node][byte] = len(children)
                    children.append({})
                    terminal.append([])
                node = children[node][byte]
            terminal[node].append(token_id)
        object.__setattr__(self, "payloads", MappingProxyType(copied))
        object.__setattr__(self, "_children", tuple(MappingProxyType(row) for row in children))
        object.__setattr__(self, "_terminal", tuple(tuple(row) for row in terminal))


@dataclass(frozen=True)
class Cursor:
    position: int = 0
    ended: bool = False


class MaskFSA:
    """Only offer transitions whose successor has a finite path to terminal EOS."""

    def __init__(self, damaged: str, tokens: TokenBytes, eos_token_ids: Sequence[int]):
        self.mask = ascii_mask_bytes(damaged)
        self.tokens = tokens
        eos = tuple(eos_token_ids)
        require(eos and all(type(value) is int and value >= 0 for value in eos), "invalid EOS IDs")
        require(len(set(eos)) == len(eos), "duplicate EOS IDs")
        require(not set(eos).intersection(tokens.payloads), "EOS cannot be an ordinary token")
        self.eos_ids = frozenset(eos)
        self.length = len(self.mask)
        viable = [False]*(self.length+1)
        allowed = [()]*(self.length+1)
        viable[self.length] = True
        allowed[self.length] = tuple(sorted(eos))
        for start in range(self.length-1, -1, -1):
            offered, pending = set(), [(0, start)]
            while pending:
                node, position = pending.pop()
                for byte, child in tokens._children[node].items():
                    if not matches(byte, self.mask[position]):
                        continue
                    end = position+1
                    if viable[end]:
                        offered.update(tokens._terminal[child])
                    if end < self.length and tokens._children[child]:
                        pending.append((child, end))
            allowed[start] = tuple(sorted(offered))
            viable[start] = bool(offered)
        require(viable[0], "mask has no token path to completion")
        self._allowed = tuple(allowed)
        self._membership = tuple(frozenset(row) for row in allowed)

    @property
    def maximum_new_tokens(self) -> int:
        return self.length+1

    def advance(self, cursor: Cursor, token_id: int) -> Cursor:
        require(type(cursor.position) is int and 0 <= cursor.position <= self.length,
                "invalid cursor position")
        require(cursor.ended is False, "tokens after EOS are forbidden")
        require(type(token_id) is int and token_id in self._membership[cursor.position],
                "token is not an allowed completing transition")
        if token_id in self.eos_ids:
            require(cursor.position == self.length, "premature EOS")
            return Cursor(self.length, True)
        return Cursor(cursor.position+len(self.tokens.payloads[token_id]))

    def replay(self, token_ids: Sequence[int]) -> Cursor:
        require(len(token_ids) <= self.maximum_new_tokens, "token bound exceeded")
        cursor = Cursor()
        for token_id in token_ids:
            cursor = self.advance(cursor, token_id)
        return cursor

    def allowed_token_ids(self, committed_prefix: Sequence[int]) -> tuple[int, ...]:
        cursor = self.replay(committed_prefix)
        require(not cursor.ended, "generation already ended")
        return self._allowed[cursor.position]

    def complete(self, committed_ids: Sequence[int]) -> str:
        cursor = self.replay(committed_ids)
        require(cursor == Cursor(self.length, True), "output is incomplete or lacks terminal EOS")
        raw = b"".join(self.tokens.payloads[token_id] for token_id in committed_ids[:-1])
        require(len(raw) == self.length, "token-byte length invariant failed")
        require(all(matches(byte, expected) for byte, expected in zip(raw, self.mask)),
                "token-byte mask invariant failed")
        return raw.decode("ascii")
