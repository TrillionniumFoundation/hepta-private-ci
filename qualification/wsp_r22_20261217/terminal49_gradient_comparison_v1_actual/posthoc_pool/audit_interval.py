"""Posthoc exact geometry of retained354 words; no sigmoid/model evaluation."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,struct,sys
def need(x,m):
    if not x:raise ValueError(m)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def main():
    need(not sys.flags.optimize,"explicit optimized-mode refusal")
    cfg=json.loads(Path(sys.argv[1]).read_bytes());out=Path(sys.argv[2])
    docs={}
    for n,p in cfg["pins"].items():
        raw=(Path(cfg["pool_directory"])/n).read_bytes()
        need(pin(raw)==p,"full retained source identity:"+n);docs[n]=json.loads(raw)
    complete,manifest,pool=docs["COMPLETE.json"],docs["MANIFEST.json"],docs["CANDIDATE_POOL.json"]
    need(complete["results"]==cfg["pins"]["RESULTS.json"]
         and complete["manifest"]==cfg["pins"]["MANIFEST.json"]
         and manifest["files"]["CANDIDATE_POOL.json"]==cfg["pins"]["CANDIDATE_POOL.json"],
         "original completed pool hash chain")
    base=F(struct.unpack("<d",bytes.fromhex(cfg["source_bias_word_le"]))[0])
    iv=cfg["interval"];L,U=F(iv["lower"]),F(iv["upper"]);g=F(cfg["required_margin"])
    need(iv["lower_open"] and iv["upper_open"]
         and iv["binding_lower_class_indices"] and iv["binding_upper_class_indices"]
         and base-4<L<U<base+4,"actual two endpoints are target bounds inside radius")
    need(len(pool["rows"])==pool["count"]==354,"complete original354 pool")
    rows=[];words=set()
    for r in pool["rows"]:
        b=bytes.fromhex(r["word_le"]);v=struct.unpack("<d",b)[0]
        need(len(b)==8 and math.isfinite(v) and struct.pack("<d",r["bias"])==b,
             "actual F64 word agrees with stored JSON scalar")
        need(b not in words and abs(F(v)-base)<=4 and F(r["delta_exact"])==F(v)-base,
             "unique original word/budget/delta identity")
        words.add(b)
        rows.append({"index":r["index"],"word_le":r["word_le"],"bias":v,
                     "bias_exact":str(F(v)),"sources":r["sources"],
                     "in_strict_real_target_interval":L<F(v)<U,
                     "in_required_real_margin_interval":L+g<=F(v)<=U-g})
    inside=[r for r in rows if r["in_strict_real_target_interval"]]
    robust=[r for r in rows if r["in_required_real_margin_interval"]]
    below=[r for r in rows if F(r["bias_exact"])<=L]
    above=[r for r in rows if F(r["bias_exact"])>=U]
    def near(x,reverse):
        return sorted(x,key=lambda r:F(r["bias_exact"]),reverse=reverse)[:3]
    result={"schema":"terminal354-pool-posthoc-exact-interval-audit-v1",
        "original_pins":cfg["pins"],"source_head":cfg["source_head"],
        "original_scalar_interval":cfg["scalar_interval_original"],
        "source_bias_word_le":cfg["source_bias_word_le"],"source_bias_exact":str(base),
        "strict_real_interval":{"lower":str(L),"upper":str(U),"width_exact":str(U-L)},
        "required_real_margin_interval":{"lower":str(L+g),"upper":str(U-g),"margin":str(g)},
        "retained_words":len(rows),"inside_strict_count":len(inside),"inside_margin_count":len(robust),
        "inside_strict_rows":inside,"inside_margin_rows":robust,
        "nearest_below_strict":near(below,True),"nearest_above_strict":near(above,False),
        "per_source_family":{
          family:{"rows":sum(any(s.startswith(family) for s in r["sources"]) for r in rows),
                  "inside_strict":sum(r["in_strict_real_target_interval"] and any(s.startswith(family) for s in r["sources"]) for r in rows),
                  "inside_margin":sum(r["in_required_real_margin_interval"] and any(s.startswith(family) for s in r["sources"]) for r in rows)}
          for family in ("grid:","threshold:","threshold_minus:","threshold_plus:")},
        "new_model_calls":0,"new_sigmoid_calls":0,"new_candidates_generated":0,"new_fitting_calls":0,
        "interpretation":"Geometry of existing words only. A strict-real interval hit does not itself prove actual F64 GEMV/sigmoid routing. No statement that the finite pool covered the full scalar family."}
    out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ("retained_words","inside_strict_count","inside_margin_count","inside_strict_rows","nearest_below_strict","nearest_above_strict","per_source_family")},sort_keys=True))
if __name__=="__main__":main()
