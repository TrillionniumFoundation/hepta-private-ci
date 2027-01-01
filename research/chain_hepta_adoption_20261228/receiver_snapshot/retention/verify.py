"""Controlled positive replay for the two-generation local catalog."""
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from catalog import check, connect, identity, publish, read, reclaim, sha, stats


def fixture(version):
    # Global, per-pair and per-version contents. One large first version leaves
    # free pages after retirement, allowing both forms of reclamation to be seen.
    parts, blocks = [], []
    offset = 0
    for slot, length in enumerate((2048, 1024, 1024, 2048, 4096, 2048)):
        if version == 1 and slot % 2:
            length = 32768
        tag = 0 if slot in (0, 2) else version // 2 if slot == 4 else version
        seed = hashlib.sha256(f"local-fixture/{slot}/{tag}".encode()).digest()
        block = seed * (length // len(seed))
        pin = sha(block)
        parts.append(dict(index=slot, offset=offset, length=length, sha256=pin, member="demo-" + pin))
        offset += length
        blocks.append(block)
    raw = b"".join(blocks)
    plan = dict(receipt=f"fixture-{version}", manifest="synthetic", size=offset,
                frame=sha(raw), parts=parts)
    return plan, raw


def check_view(conn, generation, version, rollback=False):
    plan, raw = fixture(version)
    check(read(conn, rollback=rollback) == (generation, identity(plan), raw), "full frame and generation")


def child(path, generation):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True,
                                 isolation_level=None)) as conn:
        conn.execute("BEGIN")
        output = []
        plan, raw = fixture(generation)
        for group in range(3):
            check(input() == "pair", "pair control")
            gen, key, chunk = read(conn, group)
            begin = plan["parts"][2 * group]["offset"]
            last = plan["parts"][2 * group + 1]
            check((gen, key) == (generation, identity(plan)), "held selection")
            check(chunk == raw[begin:last["offset"] + last["length"]], "held pair bytes")
            output.append(chunk)
            print(sha(chunk), flush=True)
        check(input() == "whole", "whole control")
        check(b"".join(output) == raw, "held frame bytes")
        check_view(conn, generation, generation)
        print(sha(raw), flush=True)
        check(input() == "release", "release control")
        conn.commit()
        check_view(conn, 101, 101)
        print("released", flush=True)


@contextmanager
def held(path, generation):
    with subprocess.Popen([sys.executable, "-ISBO", __file__, "--child", path, str(generation)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as process:
        def command(action):
            print(action, file=process.stdin, flush=True)
            value = process.stdout.readline().strip()
            check(bool(value), "child reply")
            return value

        yield command
        check(command("release") == "released", "reader refresh")
        check(process.wait() == 0, "reader close")


def inventory(conn, versions):
    live = [fixture(v)[0] for v in versions]
    actual = dict(conn.execute("SELECT digest,length(data) FROM content"))
    expected = {p["sha256"]: p["length"] for frame in live for p in frame["parts"]}
    check(actual == expected, "exact remaining content")
    rows = set(conn.execute("SELECT plan,slot,digest FROM refs"))
    refs = {(identity(frame), i, p["sha256"]) for frame in live for i, p in enumerate(frame["parts"])}
    check(rows == refs, "retained references")
    check({k for k, in conn.execute("SELECT plan FROM frames")} ==
          {identity(frame) for frame in live}, "retained plans")
    return actual


def measure(conn):
    busy, frames, copied = conn.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
    check(busy == 0 and 0 <= copied <= frames, "passive accounting")
    result = stats(conn)
    result.update(wal_frames=frames, checkpointed_frames=copied)
    if frames:
        check(result["wal_bytes"] >= 32 + frames * (24 + result["page_size"]), "WAL coverage")
    return result


def initial(conn):
    plan, raw = fixture(1)
    check(publish(conn, 0, plan, "v1", raw) == (1, True), "initial generation")
    check_view(conn, 1, 1)
    check(conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() == (0, 0, 0), "baseline")
    return inventory(conn, [1])


def observe(path):
    physical = {}
    held_frames = {}
    reclaimed = new_rows = shared = 0
    first_plan = fixture(1)[0]
    with closing(connect(path, True)) as writer:
        previous = initial(writer)
        physical["initial"] = stats(writer)
        # Begin A on generation 1, then B on generation 51. Release A first.
        with ExitStack() as outer:
            with ExitStack() as inner:
                a = inner.enter_context(held(path, 1))
                a("pair")
                for generation in range(2, 102):
                    plan, raw = fixture(generation)
                    def before_commit():
                        check_view(writer, generation, generation)
                        if generation == 51:
                            a("pair")
                        if generation == 76:
                            b("pair")
                    inserted = publish(writer, generation - 1, plan, f"v{generation}", raw, before_commit)
                    check(inserted == (generation, True), "update")
                    if generation == 51:
                        b = outer.enter_context(held(path, 51))
                        b("pair")
                    check(publish(writer, 0, first_plan, "v1") == (1, False), "immutable receipt")
                    check_view(writer, generation, generation)
                    check_view(writer, generation - 1, generation - 1, True)
                    current = inventory(writer, [generation, generation - 1])
                    reclaimed += len(previous.keys() - current.keys())
                    new_rows += len(current.keys() - previous.keys())
                    shared += 12 - len(current)
                    previous = current
                a("pair")
                b("pair")
                held_frames["generation_1"] = a("whole")
                held_frames["generation_51"] = b("whole")
                physical["both_held"] = measure(writer)
            physical["only_51_held"] = measure(writer)
        physical["released"] = measure(writer)
        before, middle, after = (physical[k] for k in ("both_held", "only_51_held", "released"))
        check(before["checkpointed_frames"] < middle["checkpointed_frames"] <
              after["checkpointed_frames"] == after["wal_frames"], "checkpoint progress")
        check(writer.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() == (0, 0, 0), "trim WAL")
        physical["truncated"] = stats(writer)
        physical["vacuumed"] = reclaim(writer)
        check(physical["vacuumed"]["wal_bytes"] == physical["vacuumed"]["freelist_count"] == 0,
              "trimmed file state")
        check(physical["vacuumed"]["db_bytes"] < physical["truncated"]["db_bytes"], "shrink database")
        check(previous == inventory(writer, [101, 100]), "compaction preserves bytes")
        check_view(writer, 101, 101)
        check_view(writer, 100, 100, True)
    check(held_frames == {f"generation_{g}": fixture(g)[0]["frame"] for g in (1, 51)}, "old frames")
    check(6 + new_rows - reclaimed == len(previous), "unique block flow")
    return physical, dict(held_frames=held_frames, initial_blocks=6, rows_added=new_rows,
                          rows_reclaimed=reclaimed, remaining_blocks=len(previous),
                          repeated_references_across_snapshots=shared)


def independent_reopen(path, generation, active, fallback):
    run = subprocess.run([sys.executable, "-ISBO", __file__, "--reopen", path,
                          str(generation), str(active), str(fallback)], capture_output=True, check=True)
    check(run.stdout == b"ok\n", "independent reopen")


def reselect(path):
    independent_reopen(path, 101, 101, 100)
    log = []
    for gen, active, target, supply in [(102, 101, 100, False), (103, 100, 101, False),
                                        (104, 101, 37, True)]:
        with closing(connect(path)) as db:
            plan, raw = fixture(target)
            count = db.execute("SELECT count(*) FROM frames WHERE plan=?", (identity(plan),)).fetchone()
            check(count == (int(not supply),), "residency before request")
            check(publish(db, gen - 1, plan, f"select{gen}", raw if supply else None) ==
                  (gen, True), "new selection")
            check(publish(db, target - 1, plan, f"v{target}") == (target, False), "old selection inert")
            check_view(db, gen, target)
            check_view(db, gen - 1, active, True)
            inventory(db, [target, active])
            log.append(dict(generation=gen, version=target, supplied_bytes=len(raw) if supply else 0))
        independent_reopen(path, gen, target, active)
    with closing(connect(path)) as db:
        rows = list(db.execute("SELECT generation,request,plan FROM history ORDER BY generation"))
        expected = [(g, f"v{g}", identity(fixture(g)[0])) for g in range(1, 102)]
        expected.extend((e["generation"], "select" + str(e["generation"]), identity(fixture(e["version"])[0]))
                        for e in log)
        check(rows == expected, "all original receipts retained")
        return dict(later_selections=log, immutable_history_rows=len(rows), independent_reopens=4)


def verify():
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        path = Path(tmp) / "catalog.sqlite"
        physical, updates = observe(path)
        final = reselect(path)
    return dict(schema="local-retention-v1", synthetic=True, updates=100, replayed_requests=103,
                logical=updates, final=final, measurements=physical)


def summary(record):
    """Compare facts that remain stable across SQLite versions and block allocators."""
    measurements = record["measurements"]
    held, later, released, trim, clean = (measurements[name] for name in
                                         ("both_held", "only_51_held", "released",
                                          "truncated", "vacuumed"))
    check(held["checkpointed_frames"] < later["checkpointed_frames"] <
          released["checkpointed_frames"] == released["wal_frames"], "passive progress")
    check(held["wal_frames"] == later["wal_frames"] == released["wal_frames"],
          "same committed writer history")
    check(released["wal_bytes"] >= 32 + released["wal_frames"] * (24 + released["page_size"]),
          "WAL length covers log")
    check(released["wal_allocated"] > 0 and trim["wal_allocated"] == 0 and
          trim["wal_bytes"] == clean["wal_bytes"] == 0, "log released")
    check(trim["freelist_count"] > 0 and clean["freelist_count"] == 0, "free pages")
    check(trim["db_bytes"] > clean["db_bytes"] > 0, "compaction")
    for m in (released, trim, clean):
        check(m["page_count"] * m["page_size"] == m["db_bytes"], "main file after checkpoint")
    keys = ("history", "frames", "refs", "content", "payload_bytes")
    counts = {name: clean[name] for name in keys}
    check(all(all(m[name] == counts[name] for name in keys) for m in (held, later, released, trim)),
          "logical rows independent of checkpoint and vacuum")
    result = {name: value for name, value in record.items() if name != "measurements"}
    result["after_100_updates"] = counts
    result["storage_checks"] = dict(passive_progress=True, log_released=True,
                                    database_shrank=True, freelist_cleared=True)
    return result


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--child":
        child(Path(sys.argv[2]), int(sys.argv[3]))
    elif len(sys.argv) == 6 and sys.argv[1] == "--reopen":
        with closing(connect(Path(sys.argv[2]))) as db:
            gen, active, fallback = map(int, sys.argv[3:])
            check_view(db, gen, active)
            check_view(db, gen - 1, fallback, True)
            print("ok")
    else:
        if len(sys.argv) == 3 and sys.argv[1] == "--summarize":
            record = json.loads(Path(sys.argv[2]).read_bytes())
        else:
            check(sys.argv[1:] in ([], ["--measure"]), "expected --measure or --summarize FILE")
            record = verify()
        result = summary(record)
        print(json.dumps(record if sys.argv[1:] == ["--measure"] else result, sort_keys=True, indent=2))
