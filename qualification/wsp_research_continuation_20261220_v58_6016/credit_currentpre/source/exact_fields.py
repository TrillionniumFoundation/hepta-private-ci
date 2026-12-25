"""SOURCE_ONLY exact field/word description; no scientific import or calls."""
import hashlib
import json
import math
import struct

MAX_NODES = 1024
MAX_DEPTH = 16
MAX_PATH = 256
MAX_STRING = 256
MISSING = object()

def need(ok, message):
    if not ok:
        raise ValueError(message)

def canonical_pre(pre):
    return json.dumps(pre, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False, default=float).encode()

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def word(value):
    value = float(value)
    need(math.isfinite(value), "finite F64 comparison scalar")
    raw = struct.pack("<d", value)
    bits = int.from_bytes(raw, "little")
    ordered = ((~bits) & ((1 << 64)-1)) if bits >> 63 else bits | (1 << 63)
    return {"value": value, "f64le_hex": raw.hex(), "ordered_word_rank": ordered}

def description(value):
    if value is MISSING:
        return {"present": False}
    if value is None or type(value) in (bool, int, float, str):
        if type(value) is str:
            need(len(value) <= MAX_STRING, "bounded complete string value")
        if type(value) is float:
            need(math.isfinite(value), "finite JSON float")
        out = {"present": True, "kind": type(value).__name__, "value": value}
        if type(value) is float or (type(value) is int and abs(value) <= (1 << 53)):
            out["binary64"] = word(value)
        return out
    if type(value) is list:
        return {"present": True, "kind": "list", "length": len(value)}
    if type(value) is dict:
        need(all(type(k) is str and len(k) <= MAX_STRING for k in value),
             "bounded string keys")
        return {"present": True, "kind": "dict", "keys": sorted(value)}
    raise ValueError("canonical JSON types only")

def pre_fields(left_raw, right_raw):
    """Describe all paired JSON nodes. This is not a prediction/quality gate."""
    need(len(left_raw) <= 32768 and len(right_raw) <= 32768, "pre JSON byte bound")
    left, right = json.loads(left_raw), json.loads(right_raw)
    rows, mismatches = [], []
    stack = [("", left, right, 0)]
    while stack:
        path, a, b, depth = stack.pop()
        need(len(rows) < MAX_NODES and depth <= MAX_DEPTH and len(path) <= MAX_PATH,
             "pre field traversal bound")
        da, db = description(a), description(b)
        row = {"path": path, "left": da, "right": db}
        same_type = a is not MISSING and b is not MISSING and type(a) is type(b)
        if same_type and type(a) is dict:
            equal_here = set(a) == set(b)
        elif same_type and type(a) is list:
            equal_here = len(a) == len(b)
        elif same_type:
            equal_here = canonical_pre(a) == canonical_pre(b)
        else:
            equal_here = False
        row["this_node_shape_or_scalar_equal"] = equal_here
        if "binary64" in da and "binary64" in db:
            aw, bw = da["binary64"], db["binary64"]
            row["f64_words_equal"] = aw["f64le_hex"] == bw["f64le_hex"]
            row["ordered_word_distance"] = abs(aw["ordered_word_rank"]-bw["ordered_word_rank"])
            row["signed_zero_words_are_distinct"] = True
        rows.append(row)
        if not equal_here:
            mismatches.append(path)
        # Different container kinds have distinct whole subtrees. Keep both;
        # synthetic side components are diagnostic paths, not JSON pointers.
        if type(a) in (dict, list) and type(b) in (dict, list) and type(a) is not type(b):
            stack.append((path+"/@right_subtree", MISSING, b, depth+1))
            stack.append((path+"/@left_subtree", a, MISSING, depth+1))
            continue
        if type(a) is dict or type(b) is dict:
            amap = a if type(a) is dict else {}
            bmap = b if type(b) is dict else {}
            keys = sorted(set(amap) | set(bmap), reverse=True)
            for key in keys:
                escaped = key.replace("~","~0").replace("/","~1")
                stack.append((path+"/"+escaped,amap.get(key,MISSING),
                              bmap.get(key,MISSING),depth+1))
        elif type(a) is list or type(b) is list:
            aa = a if type(a) is list else []
            bb = b if type(b) is list else []
            for i in range(max(len(aa),len(bb))-1,-1,-1):
                stack.append((path+"/"+str(i),aa[i] if i<len(aa) else MISSING,
                              bb[i] if i<len(bb) else MISSING,depth+1))
    return {"schema":"credit-fold1-complete-pre-field-comparison-v1",
            "left_pin":pin(left_raw),"right_pin":pin(right_raw),
            "original_canonical_pre_gate_equal":left_raw == right_raw,
            "nodes_compared":len(rows),"different_node_paths":mismatches,
            "path_scheme":"escaped keys/indices; mixed containers use @left_subtree/@right_subtree",
            "rows":rows,"new_quality_gate":False,
            "ordered_word_distance_is_encoding_distance_not_relative_error":True}

def weight_words(np, network, net):
    """Normalize the same official F64 storage view; no dot product."""
    rows, total = [], 0
    for i, (w, b) in enumerate(network.layers(net)):
        for kind, array in (("W", w), ("b", b)):
            arr = np.ascontiguousarray(array, dtype=np.float64)
            need(arr.dtype == np.dtype("<f8"), "little-endian F64 storage")
            raw = arr.tobytes(order="C")
            total += len(raw)//8
            need(total <= 128 and len(raw) % 8 == 0, "fixed small model storage bound")
            words = []
            for offset in range(0,len(raw),8):
                words.append(word(struct.unpack("<d",raw[offset:offset+8])[0]))
            rows.append({"layer":i,"kind":kind,"shape":list(arr.shape),
                         "dtype":arr.dtype.str,**pin(raw),"words":words})
    return {"schema":"credit-fold1-complete-stored-weight-words-v1",
            "total_F64_words":total,"arrays":rows,"forward_calls":0}

def compare_weight_words(left, right):
    lm={(a["layer"],a["kind"]):a for a in left["arrays"]}
    rm={(a["layer"],a["kind"]):a for a in right["arrays"]}
    out, comparisons = [], 0
    for key in sorted(set(lm)|set(rm)):
        a,b=lm.get(key),rm.get(key)
        row={"layer":key[0],"kind":key[1],"left_present":a is not None,
             "right_present":b is not None,"all_words_equal":False}
        if a is not None and b is not None:
            row["shape_equal"]=a["shape"]==b["shape"]
            row["left_shape"],row["right_shape"]=a["shape"],b["shape"]
            differences=[]
            for i in range(max(len(a["words"]),len(b["words"]))):
                aa=a["words"][i] if i<len(a["words"]) else None
                bb=b["words"][i] if i<len(b["words"]) else None
                comparisons+=1
                if aa is None or bb is None or aa["f64le_hex"]!=bb["f64le_hex"]:
                    d={"index":i,"left":aa,"right":bb}
                    if aa is not None and bb is not None:
                        d["ordered_word_distance"]=abs(aa["ordered_word_rank"]-bb["ordered_word_rank"])
                    differences.append(d)
            row["word_differences"]=differences
            row["all_words_equal"]=row["shape_equal"] and not differences
        out.append(row)
    return {"schema":"credit-fold1-complete-weight-comparison-v1",
            "compared_slots":comparisons,"arrays":out,
            "all_array_shapes_and_words_equal":all(r["all_words_equal"] for r in out),
            "new_optimizer_or_forward_calls":0}

