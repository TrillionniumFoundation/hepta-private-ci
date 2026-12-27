"""Single-request count16 inference. No full tree, reference or value labels in this path."""
from dataclasses import dataclass
from functools import lru_cache
from delivery import closest
from saved import check, PRICE


def request(tape, cap):
    if type(tape) is not int or not 0 <= tape < 1024 or type(cap) is not int or cap < 33:
        raise ValueError("10-bit tape and at least 33 fee units required")


@lru_cache(maxsize=8192)
def legal(counts, spent, step, cap):
    if (len(counts) != 5 or sum(counts) != 16 or
            any(type(n) is not int or n <= 0 for n in counts) or
            step not in (0, 1) or spent + 1 > cap):
        raise ValueError("invalid count law or stop reserve")
    allowed = tuple(spent + price + (9 if step == 0 else 0) <= cap
                    for price in PRICE) + (True,)
    return closest(counts, allowed)


def choose(law, rank):
    for action, n in enumerate(law):
        if rank < n:
            return action
        rank -= n
    raise ValueError("uncovered rank")


@dataclass(frozen=True)
class Output:
    path: tuple
    spent: int
    heads: int
    policy: tuple
    physical: bytes
    cache: tuple
    delivery: tuple


def serve(model, body, projection, embedding, mask, tape, cap=72, *, head_filter=None):
    request(tape, cap)
    import torch
    import neural_media_codecs as codec
    from neural_media_tree import integer_policy
    with torch.no_grad():
        state = model.begin(embedding, mask, body)
        path, actors, cache = [], [], []
        spent = 32
        heads = 0
        latest = None

        def emit(m, sign):
            nonlocal heads, latest
            # The first refresh is observed by the carry. Never edit its head here.
            stage = m if sign == 0 else m+4 if state.remaining == 1 else None
            use = None if head_filter is None or stage is None else head_filter[stage]
            if use is None:
                head = model.head(state, m, sign)
            else:
                head = use.head(model.readout32(state), m, sign)
            values = head.argmax(-1).tolist() if m == 0 else head.tolist()
            raw = codec.emit(m, values)
            decoded = codec.decode(m, raw)
            check(decoded[0], "invalid delivery proposal")
            if m == 0 and raw:
                latest = raw
            heads += 1
            return raw, decoded

        for m in range(4):
            cache.append(emit(m, 0)[0])
        for step in range(2):
            p = model.policy(state)
            counts = tuple(integer_policy(p)[0])
            actors.append((p.contiguous().numpy().tobytes(), counts))
            law = legal(counts, spent, step, cap)
            action = choose(law, tape & 15)
            path.append(action)
            if action == 4:
                spent += 1
                state = model.stop(state)
                break
            spent += PRICE[action] + (8 if not step else 0)
            sign = 1 if tape & 16 else -1
            tape >>= 5
            path.append(sign)
            raw, decoded = emit(action, sign)
            cache[action] = raw
            feedback = torch.tensor(codec.feedback(action, decoded), dtype=torch.float64)
            result = model.observe(state, action, feedback, body, projection,
                                   kind="serialized_feedback", payload=raw)
            check(result.phase_advanced == (step == 0), "carry timing")
            state = result.state
        check(state.done and spent <= cap, "incomplete or over budget")
        check(latest is not None, "no nonempty text observed")
        return Output(tuple(path), spent, heads, tuple(actors),
                      state.physical.contiguous().numpy().tobytes(),
                      tuple(cache), (latest, *cache[1:]))
