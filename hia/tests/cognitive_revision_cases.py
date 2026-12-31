"""Deterministic original-value cases; no expected decisions are computed here."""

import itertools
import random


def draft(content="x", valid_from=0, valid_to=None, lifecycle="active", reason=""):
    return {"operation": 0, "content": content, "valid_from": valid_from,
            "valid_to": valid_to, "draft_lifecycle": lifecycle, "reason": reason}


def scope(digest=None):
    return {"kind": "agent"} if digest is None else {"kind": "workspace", "digest": digest}


def transition(current=1, expected=1, current_scope=None, draft_scope=None,
               current_lifecycle="active", draft_lifecycle="active"):
    return {"operation": 1, "current_revision": current, "expected_revision": expected,
            "current_scope": scope() if current_scope is None else current_scope,
            "draft_scope": scope() if draft_scope is None else draft_scope,
            "current_lifecycle": current_lifecycle, "draft_lifecycle": draft_lifecycle}


def cases():
    for length in (0, 1, 2, 65535, 65536, 65537, 1048576):
        for until, reason in ((None, "ok"), (0, "")):
            yield f"content-{length}-{until}", draft("x" * length, valid_to=until,
                                                    lifecycle="tombstoned", reason=reason)
    for text in ("\0", "\0x", "é", "汉字", "😀", "\r\n", " " * 65536):
        yield "content-text-" + text[:8], draft(text)
    times = (-(1 << 63), -(1 << 63) + 1, -4294967296, -1, 0, 1,
             4294967296, (1 << 63) - 2, (1 << 63) - 1)
    for begin, until in itertools.product(times, (None, *times)):
        for lifecycle, reason in (("active", ""), ("tombstoned", " "), ("tombstoned", "ok")):
            yield f"signed-time-{begin}-{until}-{reason}", draft(valid_from=begin, valid_to=until,
                                                                lifecycle=lifecycle, reason=reason)
    whitespace = tuple(chr(n) for n in (*range(9, 14), 32, 133, 160, 5760,
                                        *range(8192, 8203), 8232, 8233, 8239, 8287, 12288))
    points = set(range(256))
    for char in whitespace:
        points.update(range(max(0, ord(char) - 2), ord(char) + 3))
    points.update((0x180E, 0x200B, 0xFEFF, 0x10FFFF, 0x10000, 0xD7FF, 0xE000))
    randomizer = random.Random(0x434F474E49544956)
    while len(points) < 8192:
        value = randomizer.randrange(0x110000)
        if not 0xD800 <= value <= 0xDFFF:
            points.add(value)
    for point in sorted(points):
        char = chr(point)
        for text in (char, " \t" + char + "\u3000"):
            yield f"unicode-reason-{point}-{len(text)}", draft(lifecycle="tombstoned", reason=text)
    for left, right in itertools.product(whitespace, repeat=2):
        yield f"whitespace-pair-{ord(left)}-{ord(right)}", draft(lifecycle="tombstoned", reason=left + right)
    for length in (0, 1, 2, 255, 256, 257, 1024, 1048576):
        for text in (" " * length, "x" * length):
            yield f"reason-size-{length}-{text[:1]}", draft(lifecycle="tombstoned", reason=text)
    for text in ("\u3000" * 85, "\u3000" * 85 + "x", "\u3000" * 85 + "xx",
                 "\0", "\0 " * 128, " " * 255 + "\0", "\u00a0" * 128,
                 "\u00a0" * 128 + "x", "x" + "\u3000" * 85):
        yield f"reason-boundary-{len(text.encode())}-{text[:1]}", draft(lifecycle="tombstoned", reason=text)
    currents = (-(1 << 63), -1, 0, 1, 2, 999, (1 << 63) - 2, (1 << 63) - 1)
    expected = (0, 1, 2, 999, (1 << 63) - 2, (1 << 63) - 1, 1 << 63, (1 << 64) - 1)
    lifecycles = ("active", "tombstoned", "", "tombstone", "tombstonedx", "Tombstoned", "tombstoned\0", "中文状态")
    scope_pairs = [(scope(), scope()), (scope(), scope("a" * 64)),
                   (scope("a" * 64), scope()), (scope("a" * 64), scope("a" * 64))]
    for digest in ("b" * 64, "a" * 63, "a" * 65, "", "a" * 63 + "b", "A" * 64,
                   "a" * 64 + "\0", "é" * 32, "a" * 64 + "x" * 4096):
        scope_pairs.append((scope("a" * 64), scope(digest)))
    for current, wanted, lifecycle, next_lifecycle, (old_scope, new_scope) in itertools.product(
            currents, expected, lifecycles, ("active", "tombstoned"), scope_pairs):
        yield f"transition-{current}-{wanted}-{lifecycle}-{next_lifecycle}", transition(
            current, wanted, old_scope, new_scope, lifecycle, next_lifecycle)
    for lifecycle in ("tombstoned" + "x" * 1048576, "x" * 1048576, "\u3000" * 1024):
        yield "long-current-lifecycle", transition(current_lifecycle=lifecycle)
    for digest in ("a" * 64 + "x" * 1048576, "\u3000" * 1048576):
        yield "long-unchecked-draft-digest", transition(current_scope=scope("a" * 64), draft_scope=scope(digest))
    for index in range(2048):
        current = randomizer.randrange(-(1 << 63), 1 << 63)
        wanted = current if current >= 0 and index % 2 else randomizer.randrange(1 << 64)
        old_scope, new_scope = scope_pairs[randomizer.randrange(len(scope_pairs))]
        yield f"random-revision-{index}", transition(current, wanted, old_scope, new_scope,
                                                     randomizer.choice(lifecycles),
                                                     randomizer.choice(("active", "tombstoned")))
