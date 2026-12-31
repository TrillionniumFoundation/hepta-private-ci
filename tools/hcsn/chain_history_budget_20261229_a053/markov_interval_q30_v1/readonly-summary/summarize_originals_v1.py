"""Read only sealed rows; no candidate or reference imports or new filter steps."""
import hashlib, json
from pathlib import Path
from fractions import Fraction
from decimal import Decimal, localcontext
Q=Path("/workspace/scratch/a05362eb1284/markov_interval_review_v1")
A=Path("/tmp/a053-markov-interval-first-v1")
O=Path("/tmp/a053-markov-post-v1")
M=1073741824
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def exact(x):
    return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
def approx(x):
    with localcontext() as c:
        c.prec=50
        return str(Decimal(x.numerator)/Decimal(x.denominator))
def blank():
    return dict(rows=0,decision_plus=0,decision_minus=0,ambiguous_fallback=0,
                exact_tie_rows=0,zero_width=0,full_width=0,width_sum=0,width_max=0,
                width_min=M,uniform_bound_checked=0)
def note(s,r):
    _,_,_,_,a,d,lo,hi,k,_,_,_,_,_,ub=r
    s["rows"]+=1
    s[{1:"decision_plus",-1:"decision_minus",0:"ambiguous_fallback"}[k]]+=1
    s["exact_tie_rows"]+=int(2*a==d)
    w=hi-lo
    s["zero_width"]+=int(w==0)
    s["full_width"]+=int(w==M)
    s["width_sum"]+=w
    s["width_max"]=max(s["width_max"],w)
    s["width_min"]=min(s["width_min"],w)
    s["uniform_bound_checked"]+=ub
def finish(s):
    return {**s,"certain_decisions":s["decision_plus"]+s["decision_minus"],
            "width_unit_denominator":M,
            "mean_width_exact":exact(Fraction(s["width_sum"],s["rows"]*M)),
            "mean_width_decimal_approx":approx(Fraction(s["width_sum"],s["rows"]*M)),
            "maximum_width_decimal":approx(Fraction(s["width_max"],M))}
def main():
    raw=(A/"child/TRANSITIONS.original.jsonl").read_bytes()
    assert pin(raw)=={"bytes":2952693,"sha256":"ed6010f3460d3e763f77f2284f3bbe1c5ca8ece844f7e3a9c30d97ad6c377766"}
    inputs=(Q/"QUALIFICATION_INPUTS_V1.json").read_bytes()
    assert pin(inputs)=={"bytes":26788,"sha256":"8ff0f7b0911d94cd378e1eac84567bca92e33d06b682fef2e40d068b45aee570"}
    spec=json.loads(inputs)
    tracks={t["id"]:t for t in spec["grid_tracks"]+spec["diagnostic_tracks"]}
    by={i:blank() for i in tracks};total=blank();grid=blank();diag=blank();last={};maximum=None
    for line in raw.splitlines():
        r=json.loads(line);assert len(r)==15
        i,pos,n,ob,a,d,lo,hi,k,bm,dm,bp,dp,codec,ub=r
        assert d>0 and 0<=a<=d and 0<=lo<=hi<=M
        assert lo*d<=a*M<=hi*d
        assert k==(1 if lo>M//2 else -1 if hi<=M//2 else 0)
        assert bm==(k or -1) and bp==(k or 1)
        risk=lambda x:d-a if x==1 else a
        assert dm==risk(bm)-a<=0 and dp==risk(bp)-(d-a)<=0
        expected=b"MIQ1"+b"".join(x.to_bytes(4,"little") for x in (tracks[i]["p"],tracks[i]["h"],n,lo,hi))
        assert bytes.fromhex(codec)==expected
        for s in (total,grid if i<42 else diag,by[i]):note(s,r)
        last[i]=r
        if maximum is None or hi-lo>maximum["width"]:
            maximum=dict(track_id=i,position=pos,cursor=n,lower=lo,upper=hi,width=hi-lo)
    assert total["rows"]==22062 and grid["rows"]==21420 and diag["rows"]==642
    ends=[]
    for i in range(42,48):
        r=last[i];_,pos,n,ob,a,d,lo,hi,k,bm,dm,bp,dp,codec,ub=r
        ends.append(dict(track_id=i,name=tracks[i]["name"],p_q16=tracks[i]["p"],h_q16=tracks[i]["h"],
            length=len(tracks[i]["observations"]),cursor=n,last_observation=ob,
            q_exact=exact(Fraction(a,d)),q_decimal_approx=approx(Fraction(a,d)),
            lower_q30=lo,upper_q30=hi,width_q30=hi-lo,
            lower_decimal=approx(Fraction(lo,M)),upper_decimal=approx(Fraction(hi,M)),
            width_decimal=approx(Fraction(hi-lo,M)),decision=k,
            choice_baseline_minus=bm,choice_baseline_plus=bp,
            risk_delta_minus=exact(Fraction(dm,d)),risk_delta_plus=exact(Fraction(dp,d)),
            codec_hex=codec,uniform_bound_checked=bool(ub),track_counts=finish(by[i])))
    result=dict(schema="a053.markov-sealed-row-summary.v1",source_pin=pin(raw),
        read_only=True,candidate_imports=0,reference_imports=0,additional_filter_updates=0,
        interpretation="Designed finite rows, not empirical accuracy or probability-weighted samples.",
        certain_scope="Bayes-optimal action certified under the declared law, not latent-state certainty.",
        mean_scope="Unweighted mean over this frozen finite design.",
        total=finish(total),grid=finish(grid),diagnostics=finish(diag),first_maximum_width=maximum,
        tracks=[dict(track_id=i,p=tracks[i]["p"],h=tracks[i]["h"],**finish(by[i])) for i in tracks],
        diagnostic_endings=ends)
    p=O/"READ_ONLY_RESULT_SUMMARY_V1.json"
    with p.open("x") as f:json.dump(result,f,ensure_ascii=False,sort_keys=True,indent=2);f.write("\n")
    lines=["# Markov Q30 固定资格实际结果与只读汇总 V1","",
        "唯一实际 child 和 supervisor 均退出0；本汇总只读原件，不导入候选/参考或新增轨迹。",
        "21,420网格 + 642诊断 = 22,062转移；另12 ratio边界及42个精确预期拒绝。",
        "“确定”只表示声明生成律下区间能判定 Bayes 最优动作，不表示隐状态概率为1。","",
        "| 范围 | 行数 | 确定+1 | 确定−1（含平局） | 回退 | 最大宽度（Q30单位） |",
        "|---|---:|---:|---:|---:|---:|"]
    for label,key in [("全部","total"),("深度8网格","grid"),("六诊断","diagnostics")]:
        s=result[key];lines.append(f'| {label} | {s["rows"]} | {s["decision_plus"]} | {s["decision_minus"]} | {s["ambiguous_fallback"]} | {s["width_max"]} |')
    lines+=["","Q30单位分母为1,073,741,824。整体不加权平均宽度约 "+result["total"]["mean_width_decimal_approx"]+"；不是自然分布期望。",
        "","## 六个末步","",
        "| 诊断 | p/h Q16整数 | q近似 | 下/上端点Q30整数 | 宽度单位 | 决策 |",
        "|---|---|---:|---|---:|---:|"]
    for e in ends:
        lines.append(f'| {e["name"]} | {e["p_q16"]}/{e["h_q16"]} | {e["q_decimal_approx"][:22]} | {e["lower_q30"]} / {e["upper_q30"]} | {e["width_q30"]} | {e["decision"]} |')
    lines+=["","精确q分子分母、两个基线风险差、codec hex及48组计数均在JSON。",
        "h=0的长同号再反向诊断没有uniform width简式保证；区间变宽不违反包含，未能判定时原基线保留。不能把全部谓词通过写成所有区间都紧。",
        "13,644步满足并通过有条件宽界；其他步只用包含/决策保证。参数不确定区间尚未实现或运行，不能继承固定p/h的logit宽界。",
        "完整原JSONL 2,952,693B / ed6010f3460d3e763f77f2284f3bbe1c5ca8ece844f7e3a9c30d97ad6c377766。",
        "结果不是模型效果、参数校准、任意恢复历史或普通Owner/B05/native资格。"]
    (O/"READ_ONLY_RESULT_SUMMARY_V1_ZH.md").write_text("\n".join(lines)+"\n")
    print(json.dumps({"total":result["total"],"grid":result["grid"],"diagnostics":result["diagnostics"],
        "endings":[{k:e[k] for k in ["name","q_decimal_approx","lower_q30","upper_q30","width_q30","decision"]} for e in ends],
        "summary_pin":pin(p.read_bytes())},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
