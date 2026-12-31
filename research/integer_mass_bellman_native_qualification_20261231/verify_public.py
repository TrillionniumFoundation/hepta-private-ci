"""Verify retained public evidence bytes, without executing any model or service."""

import argparse
import hashlib
import json
import zipfile


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive")
    args = parser.parse_args()
    with zipfile.ZipFile(args.archive) as z:
        provenance = json.loads(z.read("PROVENANCE.json"))
        declared = provenance["derivative_members"]
        assert set(z.namelist()) == set(declared) | {"PROVENANCE.json"}
        assert len(z.namelist()) == len(set(z.namelist()))
        for name, expected in declared.items():
            assert identity(z.read(name)) == expected, name
        rows = [json.loads(line) for line in z.read("RECORDS.public.jsonl").splitlines()]
        assert len(rows) == 520
        counts = {}
        counters = dict(nodes=0, massKernelCalls=0, upperBoundStops=0, zeroDiscountShortcuts=0, zeroMassReturns=0)
        for sequence, row in enumerate(rows, 1):
            comparison = row["comparison"]
            receipt = row["receipt_public"]
            intent = row["intent_fields"]
            done = row["done_fields"]
            assert sequence == row["sequence"] == comparison["sequence"] == intent["sequence"] == done["sequence"]
            assert comparison["protocol_sha256"] == intent["protocol_sha256"] == done["protocol_sha256"] == provenance["original_protocol_sha256"]
            assert type(comparison["actual_status"]) is int and type(done["status"]) is int
            assert len(receipt["values"]) == 1 and type(receipt["values"][0]) is int
            assert receipt["values"] == [comparison["actual_status"]] == [done["status"]]
            assert receipt["termination_confirmed"] is True and receipt["status"] == "returned"
            assert receipt["artifact"]["sha256"] == intent["image"]["sha256"]
            buffers = {}
            for name, item in row["buffers"].items():
                raw = z.read(item["member"])
                assert identity(raw) == {k: item[k] for k in ("bytes", "sha256")}
                buffers[name] = raw
            assert buffers["config.bin"] == buffers["returned_0.bin"]
            assert buffers["query.bin"] == buffers["returned_1.bin"]
            for index, name in enumerate(("returned_0.bin", "returned_1.bin", "returned_2.bin")):
                meta = receipt["buffers"][index]
                actual = identity(buffers[name])
                assert type(meta["argument"]) is int and meta["argument"] == index
                assert meta["kind"] == ("mutbuf" if index == 2 else "readbuf")
                assert type(meta["byte_length"]) is int and meta["byte_length"] == actual["bytes"]
                assert meta["sha256"] == meta["artifact"]["sha256"] == actual["sha256"]
            for label, filename in (("config", "config.bin"), ("query", "query.bin"), ("before", "before.bin")):
                assert intent[label] == identity(buffers[filename])
            assert done["after"] == comparison["after"] == identity(buffers["returned_2.bin"])
            assert done["receipt"] == row["originals"]["RECEIPT.json"]
            assert done["intent"] == row["originals"]["INTENT.json"]
            kind = comparison["kind"]
            counts[kind] = counts.get(kind, 0) + 1
            if kind == "rejection":
                assert comparison["actual_status"] in (10, 11)
                assert buffers["before.bin"] == buffers["returned_2.bin"]
            else:
                assert comparison["actual_status"] == 0
                for key in counters:
                    counters[key] += comparison["parsed"]["counters"][key]
        result = json.loads(z.read("RESULT.json"))
        assert counts == result["categories"] == {"retained": 480, "width": 8, "rejection": 32}
        assert counters == result["returned_node_counters"]
        assert result["owned_native_calls"] == 520 and result["admission_native_calls"] == 6 and result["actual_total_native_calls"] == 526
        print(json.dumps({"status": "passed", "members_checked": len(declared), "retained_owned_records_checked": len(rows), "categories": counts, "returned_counters": counters, "new_native_calls": 0, "new_model_or_reference_calls": 0, "scope": "public derivative byte and receipt-field consistency; full independent arithmetic review is separately retained"}, sort_keys=True))


if __name__ == "__main__":
    main()
