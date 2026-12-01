"""Factor the unchanged checked distance loop into an internal read-only helper."""
import copy

from byte_abi import Block, function
import compile_cauchy as original


def program():
    document = original.program()
    encode = next(fn for fn in document["functions"] if fn["name"] == "encode_batch")
    blocks = {block["id"]: block for block in encode["blocks"]}
    # Keep the exact arithmetic, load ordering and byte-domain checks. Only
    # output/scale/total/at leave the inner loop's explicit block environment.
    fields = ["centers", "pixels", "output", "scale", "total", "at",
              "center_base", "input_base", "column", "distance"]
    keep = [0, 1, 6, 7, 8, 9]
    inner, term = copy.deepcopy(blocks["inner"]), copy.deepcopy(blocks["term"])
    for block in (inner, term):
        if [p["name"] for p in block["params"]] != [block["id"] + "_" + n for n in fields]:
            raise ValueError("frozen distance block parameters changed")
        removed = {p["name"] for i, p in enumerate(block["params"]) if i not in keep}
        if any(value in removed for op in block["ops"] for value in op["args"]):
            raise ValueError("removed loop parameter has an arithmetic use")
        block["params"] = [block["params"][i] for i in keep]
        block["term"]["then"]["args"] = [block["term"]["then"]["args"][i] for i in keep]
    inner["term"]["else"] = {"target": "distance_done", "args": ["inner_distance"]}
    term["term"]["else"] = {"target": "distance_refuse", "args": []}
    entry_fields = [("centers", "readbuf"), ("pixels", "readbuf"),
                    ("center_base", "usize"), ("input_base", "usize")]
    entry = Block("distance_entry", entry_fields)
    entry.jump("inner", entry.values(entry_fields) + [entry.const(0), entry.const(0, "i64")])
    done = Block("distance_done", [("distance", "i64")])
    done.ret(done.v["distance"])
    refuse = Block("distance_refuse")
    refuse.term = {"op": "trap", "code": "bounds"}
    helper = function("squared_distance", ["i64"], ["read", "trap"], [entry, done, refuse])
    helper["blocks"] = [entry.document(), inner, term, done.document(), refuse.document()]

    start = blocks["start"]
    args = start["term"]["args"]
    if start["term"]["target"] != "inner" or len(args) != 10:
        raise ValueError("frozen distance caller changed")
    distance = "start_helper_distance"
    start["ops"].append({"op": "call", "args": [args[0], args[1], args[6], args[7]],
        "out": [{"name": distance, "type": "i64"}], "attrs": {"function": "squared_distance"}})
    start["term"] = {"op": "jump", "target": "finish", "args": args[:6] + [distance]}
    encode["blocks"] = [b for b in encode["blocks"] if b["id"] not in {"inner", "term"}]
    document["functions"].insert(1, helper)
    document["module"] += "_distance_helper"
    return document
