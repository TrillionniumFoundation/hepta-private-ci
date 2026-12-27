"""Count repeated, already completed product requests. No read of the product database."""
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
from mmap import mmap, ACCESS_READ
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns

from .spans import NUMBER, approved_item, array, fields, ensure, match, same, start

IDENTITY = (b'"find_user_id_by_name_zip"', b'"find_user_id_by_email"')
OTHER = (b'"get_user_details"', b'"get_order_details"', b'"get_item_details"',
         b'"list_all_product_types"', b'"calculate"')
PRODUCT = b'"get_product_details"'


def limits(path):
    # Keys below are local stage ordinals. The alternative retained after a miss can
    # be an earlier resident or the just-completed item, never an unfetched item.
    best = {None: 0}
    for item in path:
        scores = {held: prior+int(held == item) for held, prior in best.items()}
        scores[item] = max(scores.values())
        best = scores
    recent = sum(a == b for a, b in zip(path, path[1:]))
    ceiling = max(best.values())
    full = len(path)-len(set(path))
    ensure(recent <= ceiling <= full)
    return recent, ceiling, full


def project(raw, messages, counts):
    positions = []
    gated = False
    n = 0
    counts["trials"] += 1

    def finish():
        if positions:
            recent, ceiling, full = limits([k for _, k in positions])
            counts.update(stages=1, multiple=int(len(positions) >= 2), calls=len(positions),
                          recent=recent, slot=ceiling, unbounded=full)
            positions.clear()

    def classify(method):
        if any(same(raw, method, v) for v in IDENTITY):
            return 1
        if same(raw, method, PRODUCT):
            return 2
        return 3 if any(same(raw, method, v) for v in OTHER) else 0

    stream = iter(array(raw, messages))
    for pos in stream:
        head = fields(raw, pos, b'"role"', b'"tool_calls"')
        if not same(raw, head.get(b'"role"'), b'"assistant"'):
            finish()
            continue
        invocations = list(array(raw, head.get(b'"tool_calls"')))
        if not invocations:
            finish()
            continue
        if len(invocations) != 1:
            counts["parallel_stop"] += 1
            break
        call = fields(raw, invocations[0], b'"name"', b'"id"')
        kind = classify(call.get(b'"name"'))
        if not kind or gated and kind == 1 or not gated and kind != 1:
            counts["boundary_stop"] += 1
            break
        reply = next(stream, None)
        tail = {} if reply is None else fields(raw, reply, b'"role"', b'"id"', b'"error"')
        if not (same(raw, tail.get(b'"role"'), b'"tool"') and
                same(raw, tail.get(b'"error"'), b'false') and
                match(raw, call.get(b'"id"'), tail.get(b'"id"'))):
            counts["unconfirmed_stop"] += 1
            break
        if kind == 1:
            gated = True
            counts["matched_opening"] += 1
        elif kind == 3:
            finish()
        else:
            args = fields(raw, invocations[0], b'"arguments"').get(b'"arguments"')
            item = approved_item(raw, args)
            if not item:
                counts["format_stop"] += 1
                break
            number = next((i for span, i in positions if match(raw, span, item)), len(positions))
            positions.append((item, number))
            n += 1
    finish()
    counts["active"] += int(n > 0)


def gather(raw):
    inventory = {}
    root = fields(raw, start(raw, 0), b'"simulations"')
    for section in array(raw, root[b'"simulations"']):
        record = fields(raw, section, b'"task_id"', b'"trial"', b'"messages"')
        key, number = record[b'"task_id"'], record[b'"trial"']
        ensure(NUMBER.fullmatch(raw, *number))
        # Only the public trial number is converted to an integer.
        index = int(raw[slice(*number)])
        ensure(index >= 0)
        group = memoryview(raw)[slice(*key)]
        slots = inventory.setdefault(group, {})
        ensure(index not in slots)
        slots[index] = record[b'"messages"']
    ensure(len(inventory) == 114 and all(len(row) == 4 for row in inventory.values()))
    return inventory


def collect(archives):
    report = {}
    known = None
    for name, data in archives:
        roster = gather(data)
        ensure(known is None or known == set(roster))
        known = set(roster)
        for label, count in (("first", 1), ("repeat", 3)):
            stats = Counter()
            for episodes in roster.values():
                for trial in (sorted(episodes)[:1] if count == 1 else sorted(episodes)[1:]):
                    project(data, episodes[trial], stats)
            ensure(stats["trials"] == count*114 and
                   stats["trials"] >= stats["matched_opening"] >= stats["active"])
            report[name+"_"+label] = dict(stats)
    return report


def run(root, *, approved):
    ensure(approved is True)
    from prefix import PINS
    start_wall, start_cpu = perf_counter_ns(), process_time_ns()
    with ExitStack() as scope:
        archives = []
        for source in ("gpt", "claude", "o4"):
            file, = [p for p in PINS if p.startswith(source+"-") and "_retail_" in p]
            handle = scope.enter_context((Path(root)/"data/tau2/results/final"/file).open("rb"))
            raw = scope.enter_context(mmap(handle.fileno(), 0, access=ACCESS_READ))
            ensure(sha256(raw).hexdigest() == PINS[file])
            archives.append((source, raw))
        summary = collect(archives)
    return dict(layers=summary, wall=perf_counter_ns()-start_wall, cpu=process_time_ns()-start_cpu)


if __name__ == "__main__":
    ensure(len(sys.argv) == 3 and sys.argv[1] == "--approved-public-metadata-only")
    print(json.dumps(run(Path(sys.argv[2]), approved=True)))
