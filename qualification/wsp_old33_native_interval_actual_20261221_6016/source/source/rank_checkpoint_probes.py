"""At most 28 complete checkpoint probes for one fixed old33 rank search.
Source only: no parameter, serializer, native, model or DP call on import.
The original iid17 request is not reused or restarted.
"""
import copy
import gzip
import hashlib
import json
import struct
import zlib
from exact_words import need, finite, u64, exact_f32_lift, model_numeric_words

LOWER, UPPER, MAX_PROBES = 1134692051, 1134696389, 28
FINITE_MAG_MAX = 0x7f7fffff
COORDINATE=56
MODEL_WORD_INDEX=4128+COORDINATE
MODEL_BYTES=4324*8
PLAIN_LIMIT=8*1024*1024

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")

def parse_unique(raw):
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,"unique original JSON keys")
            out[key]=value
        return out
    def bad(value):
        raise ValueError("nonfinite JSON constant "+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def bounded_gzip(raw):
    need(type(raw) is bytes and 0<len(raw)<=4*1024*1024,"bounded complete checkpoint gzip")
    decoder=zlib.decompressobj(31)
    plain=decoder.decompress(raw,PLAIN_LIMIT+1)
    need(len(plain)<=PLAIN_LIMIT and decoder.eof and not decoder.unconsumed_tail
         and not decoder.unused_data,"exactly one complete bounded gzip member")
    return plain

def _checked_model(model):
    need(type(model) is dict and model.get("schema")=="joint-policy-v1","original model schema")
    need(model.get("head_dimensions")==[85,48,4] and model.get("public_dimensions")==43
         and model.get("n_grid")==31 and model.get("family")!="gru","original analytic Actor family")
    net=model.get("network")
    need(type(net) is dict and set(net)=={"w1","b1","w2","b2"},"complete unchanged four-array network")
    need(type(net["w1"]) is list and len(net["w1"])==48
         and all(type(row) is list and len(row)==85 for row in net["w1"])
         and type(net["b1"]) is list and len(net["b1"])==48
         and type(net["w2"]) is list and len(net["w2"])==4
         and all(type(row) is list and len(row)==48 for row in net["w2"])
         and type(net["b2"]) is list and len(net["b2"])==4,"exact original network shapes")
    values=[x for row in net["w1"] for x in row]+net["b1"]
    values += [x for a in range(4) for x in net["w2"][a]+[net["b2"][a]]]
    need(len(values)==4324 and all(type(x) in (int,float) for x in values),"numeric model words exclude bool")
    words=model_numeric_words(model)
    need(len(words)==MODEL_BYTES,"complete actual model word projection")
    return words

def prepare_base(checkpoint_gzip,q147_original_lift,counters):
    need(type(q147_original_lift) is bytes and len(q147_original_lift)==147*8,"pinned original exact-lift artifact")
    counters["full_model_word_projection_intents"]+=1
    model=parse_unique(bounded_gzip(checkpoint_gzip))
    words=_checked_model(model)
    counters["full_model_word_projections_completed"]+=1
    counters["model_F64_words_projected_completed"]+=4324
    need(words[4128*8:(4128+147)*8]==q147_original_lift,
         "all current Q147 words equal the preexisting upstream exact lift")
    return {"model":model,"canonical":canonical(model),"words":words,
            "gzip_sha256":hashlib.sha256(checkpoint_gzip).hexdigest()}

def rank_word(rank):
    need(type(rank) is int and LOWER <= rank <= UPPER < FINITE_MAG_MAX,
         "original negative finite numeric rank encoding")
    return 0x80000000 | (FINITE_MAG_MAX-rank)

def write_probe(base,rank,ordinal,out,counters):
    need(type(ordinal) is int and 0 <= ordinal < MAX_PROBES,"fixed bounded query ordinal")
    f32_word=rank_word(rank)
    label=f"{ordinal:02d}_rank_{rank:010d}"
    need(counters["query_model_artifacts_written"]<MAX_PROBES,
         "at most 28 actual query checkpoint files")
    counters["query_exact_F32_lift_intents"]+=1
    f64_word=exact_f32_lift(f32_word)
    counters["query_exact_F32_lifts_completed"]+=1
    raw_word=f64_word.to_bytes(8,"little")
    value=struct.unpack("<d",raw_word)[0]
    need(struct.pack("<d",value)==raw_word and finite(f64_word),"literal rank word survives Python scalar construction")
    model=copy.deepcopy(base["model"])
    model["network"]["w2"][1][7]=value
    encoded=canonical(model)+b"\n"
    packed=gzip.compress(encoded,compresslevel=9,mtime=0)
    prefix="query_probes/"+label
    if len(packed)>262144:
        out.json(prefix+".SERIALIZER_REFUSAL.json",{
            "packed_bytes":len(packed),"sha256":hashlib.sha256(packed).hexdigest(),
            "fixed_cap":262144,"complete_model_file_written":False})
        raise ValueError("query gzip exceeds frozen 256 KiB cap; no retry")
    pin=out.save(prefix+".model.json.gz",packed)
    counters["query_model_artifacts_written"]+=1
    # Reopen the actual file, rather than validating only the in-memory serializer.
    readback=(out.root/(prefix+".model.json.gz")).read_bytes()
    need(len(readback)==pin["bytes"] and hashlib.sha256(readback).hexdigest()==pin["sha256"],
         "complete probe gzip actual readback")
    counters["full_model_word_projection_intents"]+=1
    restored=parse_unique(bounded_gzip(readback))
    words=_checked_model(restored)
    counters["full_model_word_projections_completed"]+=1
    counters["model_F64_words_projected_completed"]+=4324
    changed=[i for i in range(4324) if words[8*i:8*i+8]!=base["words"][8*i:8*i+8]]
    need(changed in ([],[MODEL_WORD_INDEX]),"only fixed Q147 coordinate56 may change")
    need(words[8*MODEL_WORD_INDEX:8*MODEL_WORD_INDEX+8]==raw_word,"requested query exact word")
    counters["model_noncoordinate_word_comparisons_completed"]+=4323
    restored["network"]["w2"][1][7]=base["model"]["network"]["w2"][1][7]
    need(canonical(restored)==base["canonical"],"all other JSON fields, structure and canonical literals unchanged")
    q=words[4128*8:(4128+147)*8]
    head=words[4128*8:]
    need(len(head)==196*8 and head[147*8:]==base["words"][(4128+147)*8:],"all49 Belief original words unchanged")
    qpin=out.save(prefix+".Q147.f64le",q)
    hpin=out.save(prefix+".HEAD196.f64le",head)
    report={"label":label,"rank":rank,"ordinal":ordinal,"fixed_coordinate":COORDINATE,
            "query_F32_word":f"{f32_word:08x}",
            "exact_lift_F64_word":f"{f64_word:016x}","complete_checkpoint":pin,
            "Q147":qpin,"HEAD196":hpin,"actual_changed_model_word_indices":changed,
            "noncoordinate_model_words_equal":4323,"noncoordinate_head_words_equal":195,
            "nonQ_fields_semantically_and_numerically_equal":True,
            "original_raw_JSON_spelling_claimed_unchanged":False,
            "serializer":{"json":"sort_keys=True,separators=(comma,colon),ensure_ascii=False,allow_nan=False,LF",
                          "gzip_compresslevel":9,"gzip_mtime":0},
            "optimized_candidate":False,"deployment_candidate":False}
    out.json(prefix+".READBACK.json",report)
    return q,report
