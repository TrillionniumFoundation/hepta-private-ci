"""Reassemble both ACT projections on a frozen two-provider fixture."""

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

# Chain 1277268cb89bce8293c1bc1b8507b3fc53e6b42e
MODULES = {
    "readout.py": "828800d3ad8e0e3501ab084450014b71cacf5f11805eae839aa880f1d683cfd0",
    "member_select.py": "1a46913e3fe41cc69080c40643f1ac11d2c9c28fbd46ed4512af36c0945b0ccc",
    "member_stream.py": "c5dca7cd8240d8dfa753c50211a8546e7e5587e2d48a102f2dad25e535c5ecb7",
    "catalog_view.py": "dfbb7fa947180b18c09ab96b49972fc7d169094cb35bf025319aec76d8b531bd",
    "paged_catalog.py": "8a7aca86612e3bc69d05ecd490bdcbc98f41a21ae9e0377bd1ed796f3264df66",
    "snapshots.py": "f1af239eaa38ab7fb90e69542ae14203fff07a221878289ddf4608fcadf86e9f",
    "durable_readers.py": "fe8103721973aa02c2fb644a014121b103dde3df9b56427bdd0787bf0744d0e0",
}
INDEX = "3224d37b9ef94dabdcc7b0d9ca8827947038382ad471ba00f31208db53a17f71"
TINY = "d850e152b0fd248ee71f69c2c26a3db88035fd976b74f4545cade38a2e68506b"
LARGE = "a9e1e870b29aa94048f65554cf92060b15b229ba95a20354945a3babd66d2098"


def check(condition, label):
    if not condition:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, expected):
    data = path.read_bytes()
    check(sha(data) == expected, path.name)
    return data


def pack_rows(path, pin):
    with np.load(io.BytesIO(read(path, pin)), allow_pickle=False) as f:
        versions = [
            np.column_stack((f[p + "weight"], f[p + "bias"])).astype("<f4").tobytes()
            for p in ("old_", "")
        ]
    width, rest = divmod(len(versions[0]), 4)
    check(not rest and width in (260, 4100), "ACT row size")
    check(len(versions[1]) == 4 * width, "matrix shape")
    check(versions[0][width:] == versions[1][width:] and versions[0] != versions[1], "row 0")
    return versions, width


def descriptor(data, width):
    # The first member is one complete row. Distribute the other rows evenly.
    n, extra = divmod(3 * width, 9)
    at = 0
    values = []
    wire = bytearray(b"HCT1\x00\x0a")
    for i, size in enumerate([width] + [n + (k < extra) for k in range(9)]):
        value = data[at:at + size]
        wire.extend(bytes([i]) + size.to_bytes(2, "big") + hashlib.sha256(value).digest())
        values.append(value)
        at += size
    return bytes(wire), sha(wire), tuple(values)


def transport(versions, width):
    from catalog_view import CacheLimits, describe
    from member_select import serve
    from member_stream import FrozenSources
    from paged_catalog import PageBook, paginate
    from readout import RowUpdate, update_rows

    children = [descriptor(value, width) for value in versions]
    wire = describe((i, w, key) for i, (w, key, _) in enumerate(children))
    root, pages = paginate(wire, sha(wire), 1)
    pin = sha(root)

    def approved(key, page, part):
        if key != pin:
            return False
        if page is None:
            return part is None
        i = page.index
        if i not in (0, 1) or page.pin != sha(pages[i]):
            return False
        return part is None or (part.index, part.release, part.pin) == (0, i, children[i][1])

    def fetch(key, page):
        check(approved(key, page, None), "directory")
        return pages[page.index]

    def allowed(domain, index, key):
        return domain in (0, 1) and index in (0, 1) and key == children[index][1]

    sources = [
        FrozenSources(domain=d, chunk=2048, capacity=8 * width, handles=2, authorize=allowed)
        for d in (0, 1)
    ]
    handles = {}
    frames = []

    def exchange(key, page, part, requests):
        check(approved(key, page, part), "supply")
        i = page.index
        manifest, child, values = children[i]
        replies = []
        for domain, request in requests:
            if request[:4] == b"TRQ1":
                reply = serve(request, domain=domain, release=i, pin=child,
                              wire=manifest, read=values.__getitem__)
            else:
                if (domain, i) not in handles:
                    handles[domain, i] = sources[domain].open(
                        release=i, pin=child, wire=manifest, members=values
                    )
                reply = handles[domain, i].serve(request)
            frames.append(len(request) + len(reply))
            replies.append(reply)
        return replies

    try:
        book = PageBook(authorize=approved, max_pages=2, max_parts=1, keep_pages=2,
                        cache=CacheLimits(4 * width, 10, 1))
        book.select(root, pin)
        view = book.capture()
        current = versions[0]
        received = []
        costs = []
        for turn, i in enumerate((1, 0, 1)):
            frames.clear()
            update = RowUpdate(pin, sha(versions[1 - i]), sha(versions[i]), width,
                               ((0, 4 * width * i),))
            result = update_rows(
                view, current, update, approve=lambda e, s: e == 1 and s == update,
                limit=4 * width, fetch_page=fetch, pair=(0, 1),
                serial=turn, chunk=2048, exchange=exchange,
            )
            receipt, = result.receipts
            check(receipt.calls == len(frames) and sum(frames) == receipt.binary, "messages")
            current = result.model
            check(versions[i] == current, "reassembled matrix")
            if turn == 2:
                check(receipt.calls == receipt.page_loads == receipt.verified == 0, "cache hit")
            received.append(current)
            costs.append(receipt.binary + receipt.page_bytes + (0 if turn else len(root)))
        return [received[1], received[0]], costs
    finally:
        for source in sources:
            source.close()


def publish(folder, case, restored, output):
    frame = case["frame_path"]
    (output / frame).write_bytes(read(folder / frame, case["frame_sha256"]))
    for ref, data in zip(case["projections"], restored, strict=True):
        source = read(folder / ref["path"], ref["sha256"])
        meta = json.loads(source)
        rows = np.frombuffer(data, dtype="<u4").reshape(4, -1)
        meta["weights"] = rows[:, :-1].flatten().tolist()
        meta["bias"] = rows[:, -1].tolist()
        packed = json.dumps(meta, sort_keys=True, separators=(",", ":")).encode()
        if source.endswith(b"\n"):
            packed += b"\n"
        check(packed == source, "projection identity")
        (output / ref["path"]).write_bytes(packed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chain", type=Path, help="Chain scripts/cell_transition directory")
    parser.add_argument("editing", type=Path, help="Hepta editing research directory")
    parser.add_argument("output", type=Path, help="new empty destination to create")
    args = parser.parse_args()
    for name, pin in MODULES.items():
        read(args.chain / name, pin)
    sys.path.insert(0, str(args.chain.resolve()))
    folder = args.editing / "native_bridge/fixtures"
    index = read(folder / "CASES.json", INDEX)
    paths = {
        "fresh_tiny": (folder / "fresh_adoption/head_edit.npz", TINY),
        "saved_0p1b": (
            args.editing / "results/pocket4_v1/results_0p1b/baseline/patch/head_edit.npz",
            LARGE,
        ),
    }
    args.output.mkdir()
    costs = {}
    for case in json.loads(index)["cases"]:
        name = case["name"]
        restored, costs[name] = transport(*pack_rows(*paths[name]))
        publish(folder, case, restored, args.output)
    check(costs == {"fresh_tiny": [1041, 945, 0], "saved_0p1b": [5257, 5161, 0]}, "costs")
    (args.output / "CASES.json").write_bytes(index)
    print(json.dumps(costs, sort_keys=True))


if __name__ == "__main__":
    main()
