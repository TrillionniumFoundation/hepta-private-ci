#!/usr/bin/env python3
"""Read aggregate sizing metadata on stdin and check public protocol count/byte bounds.
The result is arithmetic, not an admission, a wire encoder, or a provider record.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

PIN = "ee67ac3f21d68d3ce9609c99b0f456d636710e9beaec1711c244eeba87c670c5"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def bindings(source):
    raw = Path(__file__).with_name("bindings63.json").read_bytes()
    check(hashlib.sha256(raw).hexdigest() == PIN, "reference data digest")
    b = json.loads(raw)
    if source is not None:
        base = Path(source).resolve(strict=True)
        for name, item in b["files"].items():
            path = base / name
            check(path.resolve(strict=True) == path and base in path.parents, name)
            data = path.read_bytes()
            check(hashlib.sha256(data).hexdigest() == item["sha256"], name)
            wire = b"blob " + str(len(data)).encode() + b"\0" + data
            check(hashlib.sha1(wire).hexdigest() == item["git"], name)
    for key, (path, line, expr) in b["locations"].items():
        check(b["limits"][key] == math.prod(int(x) for x in expr.split("*")), key)
        if source is not None:
            row = (base / path).read_text(encoding="utf-8").splitlines()[line - 1]
            check("const " + key + ":" in row and "= " + expr + ";" in row, key)
    return b


def ceil(n, d):
    return (n + d - 1) // d


def aligned(n):
    return ceil(n, L["ALIGNMENT"]) * L["ALIGNMENT"]


def add_cost(rows, piece):
    """Rows are pairs of per-file length and multiplicity. No chunk data or simulation."""
    n = files = payload = provider = wire = source = leaves = 0
    for size, copies in rows:
        full, tail = divmod(size, piece)
        frame = L["SHARD_HEADER_BYTES"] + ceil(piece, K)
        last = L["SHARD_HEADER_BYTES"] + ceil(tail, K) if tail else 0
        payload += copies * size
        n += copies * (full + bool(tail))
        leaves += copies * ceil(size, B)
        source += copies * aligned(size)
        wire += copies * (full * frame + last)
        provider += copies * (full * aligned(frame) + aligned(last))
        files += copies
    return dict(files=files, payload=payload, chunks=n, leaves=leaves,
                cbm2_bytes=files * L["MAPPING_HEADER_BYTES"] + 32 * n,
                original_arena=source, provider_arena_each=provider, provider_wire_each=wire,
                restore_reservation=dict(provider_reads=S * n, input=S * wire,
                     reconstruction=payload + S * wire, cache=2 * payload,
                     readback=payload, readback_chunks=n))


def catalog(m, n, roots=1):
    """Assume disjoint canonical members, one TCA3 duty per root and no prior history.
    Bound variable widths by the 64-byte family name and distinct operation identities.
    """
    m, n = m * roots, n * roots
    # TCM1 namespace/family, five context fields, size, payload hash, width/count.
    tcm = 4 + 1 + 64 + 5 * 32 + 8 + 32 + 4 + 4
    members = m * (4 + tcm) + 36 * n
    # Linear CRC1 and the physical, single-chunk CRS1 manifest inside each CSP1.
    crc = 76 + S * 32
    csp = 4 + 3 * 32 + 4 * 8 + 1 + crc + S * 6 * 32 + 4 + tcm + 36
    check(csp <= L["MAX_CELL_RS46_PROVIDER_DESCRIPTOR_BYTES_V1"], "CSP1")
    group = 32 + 4 + S * (32 + 4 + csp)
    common = 4 + 32 + 32 + 44 + 64 + 8 + 8 + 2 + 128 * roots + 2 + members
    crp = common + 2 + n * group
    pages = ceil(n, W)
    page = 4 + 32 + 4 + 4 + 2 + min(W, n) * group
    # CRR2 extends the common fields by repair count, width, original identity table,
    # complete provider roster, six funding digests per group and immutable page pins.
    ids = 2 * (roots + m)
    crr = (common + 4 + 2 + 4 + 32 * ids + S * (6 * 32 + 8 + 8 + 4)
           + 4 + S * 32 * n + 2 + 42 * pages)
    cap = L["MAX_CELL_RETAINED_SHARD_PLAN_BYTES_V1"]
    root_ok = (roots <= min(L["MAX_PROTECTED_VERSIONS"], L["MAX_CELL_RETAINED_SHARD_ROOTS_V1"])
               and n <= L["MAX_RECORDS"] and m <= L["MAX_RECORDS"])
    ok1 = root_ok and n <= W and m <= W and crp <= cap
    ok2 = (root_ok and n <= L["MAX_CELL_PAGED_RETAINED_CHUNKS_V2"]
           and pages <= L["MAX_CELL_RETAINED_SHARD_PAGES_V2"] and page <= cap
           and crr <= L["MAX_CELL_RETAINED_SHARD_ROOT_BYTES_V2"])
    return dict(members=m, groups=n, slot_claims=S * n, each_provider_records=n,
                direct_count_and_wire=ok1, crp1_upper_if_encodable=crp if ok1 else None,
                paged_count_and_wire=ok2, width=W, pages=pages if ok2 else None,
                crr2_upper_if_encodable=crr if ok2 else None,
                crg2_max_upper_if_encodable=page if ok2 else None)


def size_envelope(rows, piece):
    c = add_cost(rows, piece)
    m, n = c["files"], c["chunks"]
    largest = max(b for b, _ in rows)
    # This does not certify membership, metadata, role bindings or actual loader inputs.
    ok = (largest <= L["MAX_CELL_BYTES"] and ceil(largest, piece)
          <= min(L["MAX_CELL_BEP52_STORAGE_PIECES_V2"], L["MAX_CHUNKS"])
          and m <= L["MAX_CELL_VERSION_MANIFESTS_V1"]
          and n <= L["MAX_CELL_BEP52_RELEASE_CHUNKS_V2"]
          and c["payload"] <= L["MAX_CELL_BEP52_RELEASE_PAYLOAD_V2"])
    return dict(c, piece=piece, bep52_size_only=ok, single=catalog(m, n),
                two_disjoint=catalog(m, n, 2))


def analyze(args):
    check(type(args) is dict and set(args) == {"bins", "header", "sidecar"}, "shape")
    bins, head, side = args["bins"], args["header"], args["sidecar"]
    check(type(bins) is list and bins and len(bins) <= L["MAX_TENSORS"], "bins")
    check(all(type(x) is int and 1 <= x <= L["MAX_CELL_BYTES"] for x in [head, side]),
          "header and sidecar byte counts")
    check(all(type(row) is list and len(row) == 2 and
              all(type(x) is int and x > 0 for x in row) for row in bins), "frequencies")
    check(len(set(x[0] for x in bins)) == len(bins), "duplicate bin")
    count = sum(m for _, m in bins)
    check(count <= L["MAX_TENSORS"], "input records exceed this calculator profile")
    elements = sum(e * m for e, m in bins)
    raw = [(4 * e + head, m) for e, m in bins]
    extra = [(side, 1)]
    source = add_cost(raw, P)
    one = size_envelope(raw + extra, P)
    table = []
    p = B
    while p <= P:
        t = size_envelope(raw + extra, p)
        table.append([p, t["chunks"], t["bep52_size_only"], t["single"]["pages"],
                      t["two_disjoint"]["pages"]])
        p *= 2
    # Conditional layout only. Full-width F32 tensors stay whole. Put the other
    # tensors into one container with the last full-width batch, if bounded.
    big = sum(m for e, m in bins if 4 * e == P)
    small_bytes = 4 * elements - big * P
    header = 8 + L["MAX_CELL_TENSOR_HEADER_BYTES_V1"]
    plans = []
    if big and small_bytes + header <= P and side <= P:
        for width in sorted({1, 2, 3, 4, 8, 16, big}):
            if width > big:
                continue
            groups = ceil(big, width)
            last = big - (groups - 1) * width
            # One separate composition Configuration file, two environment members
            # (worker + runtime snapshot), all positive and <= one storage piece.
            rows = [(width * P + header, groups - 1),
                    (last * P + small_bytes + header, 1)] + extra + [(P, 3)]
            rows = [(size, copies) for size, copies in rows if copies]
            c = size_envelope(rows, P)
            check(c["chunks"] == big + groups + 4, "container piece count")
            m = c["files"]
            tmt = 40 + 4 * groups + count * (4 + L["MAX_TENSOR_NAME_BYTES"] + 8 * L["MAX_RANK"])
            metadata_ok = (tmt <= L["MAX_CELL_TENSOR_CONTRACT_BYTES_V1"]
                           and groups + 2 <= L["MAX_CELL_CLOSURE_FILES_V1"])
            plans.append(dict(large_per_container=width, containers=groups, files=m,
                              max_tensors_in_one=max(width, last + count - big),
                              max_container_bytes_upper=max(b for b, _ in rows),
                              payload_upper=c["payload"], two_payload_upper=2 * c["payload"],
                              chunks=c["chunks"], two_chunk_refs=2 * c["chunks"],
                              tmt1_upper=tmt, count_and_tmt1_size_only=metadata_ok,
                              fd_count_and_payload_only=(m <= L["MAX_CELL_RESEARCH_FD_FILES_V1"]
                                                         and c["payload"] <= 1024**3),
                              one=c["single"], two=c["two_disjoint"],
                              restore_upper=c["restore_reservation"],
                              provider_arena_each_upper=c["provider_arena_each"]))
    return dict(elements=elements, f32_bytes=4 * elements, headers=count * head,
                original_arrays_only=source, original_plus_sidecar=one,
                columns=["piece_bytes", "chunks", "bep52_size_only", "pages", "pages_two_disjoint"],
                size_table=table, conditional_layouts=plans)


def public_reference():
    # Public witness in CELL_STORAGE_CAPACITY_V2.md, lines 17–24.
    sample = add_cost([(269060552, 1)], P)
    check((sample["chunks"], sample["leaves"]) == (65, 16423), "public witness")
    check(catalog(1, W)["direct_count_and_wire"]
          and not catalog(1, W + 1)["direct_count_and_wire"], "CRP1 width")
    m = L["MAX_CELL_PAGED_RETAINED_CHUNKS_V2"]
    check(catalog(1, m)["paged_count_and_wire"]
          and not catalog(1, m + 1)["paged_count_and_wire"], "CRR2 width")
    return dict(witness=sample, public_wire_at_128=catalog(1, W))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", help="optional local public Chain root")
    parser.add_argument("--public-check", action="store_true", help="use only the public size example")
    opts = parser.parse_args()
    refs = bindings(opts.source)
    L = refs["limits"]
    P, B = L["MAX_CHUNK_BYTES"], L["CELL_BEP52_LEAF_BYTES_V2"]
    S, K = L["CELL_RS46_TOTAL_SHARDS_V1"], L["CELL_RS46_DATA_SHARDS_V1"]
    W = L["MAX_CELL_RETAINED_SHARD_CHUNKS_V1"]
    check((S, K) == (6, 4) and P % B == 0, "unsupported source profile")
    witness = public_reference()
    result = witness if opts.public_check else analyze(json.load(sys.stdin))
    print(json.dumps(dict(tree=refs["tree87"], source_files_checked=len(refs["files"])
                          if opts.source else 0, result=result), sort_keys=True, indent=2))
