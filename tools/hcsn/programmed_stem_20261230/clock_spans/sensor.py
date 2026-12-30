"""Offset-only proposal sensor. Never resolves a wall clock or emits a draft."""
from dataclasses import dataclass
from bilingual_slots import TASKS
from bilingual_slots.parser import QUOTE, IDENTIFIER
from . import patterns as p
from .weights import load, THRESHOLD


@dataclass(frozen=True, order=True)
class Hit:
    left: int
    right: int
    slot: str
    weight: int
    row: str


def decode(length, hits):
    """Maximum additive utility over any subset of non-overlapping intervals."""
    end_at = [[] for _ in range(length + 1)]
    for h in hits:
        end_at[h.right].append(h)
    # Prefer fewer intervals at equal utility. Stable order breaks remaining ties.
    best = [(0, 0)]
    prev = [None] * (length + 1)
    for j in range(1, length + 1):
        best.append(best[-1])
        for h in end_at[j]:
            u, n = best[h.left]
            pair = (u + h.weight - THRESHOLD + 1 + j - h.left, n - 1)
            if pair > best[j]:
                best[j] = pair
                prev[j] = h
    result, j = [], length
    while j:
        h = prev[j]
        if h is None:
            j -= 1
        else:
            result.append(h)
            j = h.left
    return result[::-1]


def greedy(length, hits):
    """Longest first control using identical evidence and filters."""
    mask = bytearray(length)
    keep = []
    for h in sorted(hits, key=lambda h: (h.left - h.right, -h.weight, h.left)):
        if not any(mask[h.left:h.right]):
            mask[h.left:h.right] = bytes([1]) * (h.right - h.left)
            keep.append(h)
    return sorted(keep)


def mask(length, text, patterns):
    m = [0] * (length + 1)
    for pattern in patterns:
        for match in pattern.finditer(text):
            m[match.start()] += 1
            m[match.end()] -= 1
    total = 0
    count = [0]
    for x in m[:-1]:
        total += x
        count.append(count[-1] + int(total > 0))
    return count


class Sensor:
    """Instantiate a new sensor for a local weight edit."""
    def __init__(self, edits=None, *, mode='full'):
        if mode not in ('atoms', 'composed', 'full', 'greedy', 'flat'):
            raise ValueError('unknown ablation')
        self.rows, self.mode = load(edits), mode

    def _hits(self, task, text):
        use_context = self.mode not in ('atoms', 'composed')
        protected = mask(len(text), text, (QUOTE, IDENTIFIER))
        recurrent = mask(len(text), text, (p.RECURRENT_LIST,))
        keep = {}
        def add(row, a, b):
            w = self.rows[row]
            if not w[0] and not w[1]:
                return
            slot = 'date' if w[0] else 'time'
            left, right = text[max(0,a-32):a], text[b:b+32]
            if slot == 'date':
                anchor = bool(p.DATE_CONTEXT.search(left))
            else:
                anchor = bool(p.TIME_CONTEXT.search(left) or p.CLOCK_AFTER.match(right))
            alarm = task.startswith('alarm_') and bool(p.ALARM_CONTEXT.search(left))
            if p.NEGATIVE_NUMBER.match(right):
                if row == 'bare_hour':
                    alarm = anchor = False
                if row == 'relative_time' and text.startswith(('before ', 'after '), a):
                    return
            recurring = (recurrent[b] != recurrent[a] or bool(p.RECURRENT.search(left)))
            blocked = protected[b] != protected[a]
            score = w[0]+w[1] + anchor*w[2] + alarm*w[3]
            if use_context:
                score += recurring*w[4] + blocked*w[5]
            if score < THRESHOLD:
                return
            h = Hit(a, b, slot, min(16, score), row)
            key = a, b, slot
            if key not in keep or keep[key].weight < h.weight:
                keep[key] = h
        for row, pattern in p.ATOMS + (() if self.mode == 'atoms' else p.COMPOSITIONS):
            for m in pattern.finditer(text):
                # Positive lookahead exposes overlaps, e.g. 星期二十二点.
                add(row, *m.span(1 if m.start() == m.end() else 0))
        if self.mode != 'atoms':
            clocks = [h for h in keep.values() if h.row in ('clock','bare_hour','spoken_clock')]
            starts = {}
            for h in clocks:
                starts.setdefault(h.left, []).append(h.right)
            for h in clocks:
                m = p.RANGE.match(text, h.right)
                if m:
                    for end in starts.get(m.end(), ()):
                        add('clock_range', h.left, end)
        return sorted(keep.values())

    def extract(self, task, text):
        if type(task) is not str or task not in TASKS or type(text) is not str:
            return []
        if not 1 <= len(text) <= 1024 or not text.strip() or not text.isprintable():
            return []
        folded, pos = p.fold(text)
        hits = self._hits(task, folded)
        if self.mode == 'flat':
            hits = [Hit(h.left,h.right,h.slot,THRESHOLD,h.row) for h in hits]
        chosen = (greedy if self.mode == 'greedy' else decode)(len(folded), hits)
        spans = []
        for h in chosen:
            a, b = pos[h.left], pos[h.right-1] + 1
            spans.append(dict(slot=h.slot, start=a, end=b, value=text[a:b], weight=h.weight))
        return spans


extract = Sensor().extract
