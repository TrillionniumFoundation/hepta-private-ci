"""Exact saved-value checks for the finite native G+ trace; no native calls."""
from fractions import Fraction as F
import json
import re

class Rejected(ValueError):
    pass

def need(ok,code):
    if ok is not True: raise Rejected(code)

def integer(x):
    need(type(x) is int and x>=0,"INTEGER")
    return x

def word(s):
    need(type(s) is str and re.fullmatch("[0-9a-f]{16}",s) is not None,"WORD")
    u=int(s,16);ex=(u>>52)&2047;m=u&((1<<52)-1)
    need(ex!=2047,"NONFINITE_WORD")
    if ex: m|=1<<52
    return (-1 if u>>63 else 1)*F(m)*F(2)**(ex-1075 if ex else -1074)

def unique(items):
    out={}
    for k,v in items:
        need(k not in out,"DUPLICATE_KEY");out[k]=v
    return out

def no_float(s):
    raise Rejected("JSON_NONINTEGER")

def parse(raw):
    need(len(raw)<=16<<20 and raw.endswith(b"\n"),"TRACE_BYTES")
    rows=[]
    for line in raw.splitlines():
        need(len(line)<=16384,"LINE_BYTES")
        row=json.loads(line,object_pairs_hook=unique,parse_float=no_float,parse_constant=no_float)
        need(type(row) is dict,"RECORD_OBJECT");rows.append(row)
    need(1<=len(rows)<=200256,"TRACE_RECORDS")
    return rows

def keys(row,names):
    need(type(row) is dict and set(row)==set(names),"FIELDS")

def moments(case,side):
    active=[a for a in case["atoms"] if a["count"]]
    mass=sum(a["count"] for a in active)
    vs=[word(a[side]) for a in active];ps=[F(a["count"],mass) for a in active]
    mean=sum((p*v for p,v in zip(ps,vs,strict=True)),F(0))
    variance=sum((ps[i]*ps[j]*(vs[i]-vs[j])**2 for i in range(len(vs))
                  for j in range(i+1,len(vs))),F(0))
    return mean,variance

def lower_bound(lo,m,v,h,beta,fee):
    d=m+beta*h-fee-lo;z=beta*beta*h*(h+v)
    need(d>=0 and d*d>=z,"G_LOWER")

def upper_bound(hi,m,v,h,beta,fee):
    d=m+beta*h-fee-hi;z=beta*beta*h*(h+v)
    need(d<=0 or d*d<=z,"G_UPPER")

def node(row,nodes,counts):
    keys(row,["kind","case","id","op","a","b","lo","hi"])
    need(row["kind"]=="node","NODE_KIND")
    idx=integer(row["id"]);need(idx==len(nodes)+1,"NODE_SEQUENCE")
    a,b=integer(row["a"]),integer(row["b"])
    out=word(row["lo"]),word(row["hi"]);need(out[0]<=out[1],"NODE_INTERVAL")
    op=row["op"]
    need(type(op) is str and op in
         ("literal","add","sub","mul","div","square","sqrt","intersect"),"UNKNOWN_OP")
    counts[op]=counts.get(op,0)+1
    if op=="literal": need(a==0 and b==0,"LITERAL_EDGES")
    else:
        need(a in nodes,"OPERAND_A");aa=nodes[a]
        if op in ("square","sqrt"):
            need(b==0,"UNARY_EDGE")
            if op=="square":
                low=F(0) if aa[0]<=0<=aa[1] else min(aa[0]**2,aa[1]**2)
                high=max(aa[0]**2,aa[1]**2)
            else:
                need(aa[0]>=0 and out[0]>=0 and out[0]**2<=aa[0]
                     and out[1]>=0 and out[1]**2>=aa[1],"SQRT_SQUARED")
                low=high=None
        else:
            need(b in nodes,"OPERAND_B");bb=nodes[b]
            if op=="add":low,high=aa[0]+bb[0],aa[1]+bb[1]
            elif op=="sub":low,high=aa[0]-bb[1],aa[1]-bb[0]
            elif op in ("mul","div"):
                if op=="div":
                    need(bb[0]>0,"DIV_DOMAIN");values=[x/y for x in aa for y in bb]
                else:values=[x*y for x in aa for y in bb]
                low,high=min(values),max(values)
            elif op=="intersect":
                low,high=max(aa[0],bb[0]),min(aa[1],bb[1])
                need(low<=high and out==(low,high),"INTERSECTION")
        if low is not None:need(out[0]<=low and out[1]>=high,"OUTWARD_OPERATION")
    nodes[idx]=out

def verify(rows,plan):
    need(plan["schema"]=="hepta-native-cash-gplus-cases-v1","PLAN")
    cases=plan["cases"];keys(rows[0],["kind","schema","cases","mantissa_bits","evaluation_method"])
    for f in ("cases","mantissa_bits","evaluation_method"):integer(rows[0][f])
    need(rows[0]=={"kind":"begin","schema":"hepta.native-cash-gplus.trace.v1",
                  "cases":len(cases),"mantissa_bits":53,"evaluation_method":0},"BEGIN")
    cur=1;count=0;positive={};negative={};op_counts={}
    for c in cases:
        need(cur<len(rows),"CASE_EOF");r=rows[cur];cur+=1
        keys(r,["kind","case","atoms"]);integer(r["atoms"])
        need(r=={"kind":"case","case":c["id"],"atoms":len(c["atoms"])},"CASE_BINDING")
        if c["expected"]!="ACCEPT":
            r=rows[cur];cur+=1;keys(r,["kind","case","code"])
            need(r=={"kind":"reject","case":c["id"],"code":c["expected"]},"REJECTION")
            negative[c["id"]]=r["code"];continue
        h,beta=word(c["h"]),word(c["beta"]);dl,du=word(c["lower"]),word(c["upper"])
        fl,fu=word(c["fee_lo"]),word(c["fee_hi"])
        mass=sum(integer(a["count"]) for a in c["atoms"])
        need(1<=len(c["atoms"])<=16 and 1<=mass<=10**9,"INPUT_MASS")
        need(h>0 and beta>=0 and dl<du and 0<=fl<=fu,"INPUT_DOMAIN")
        for a in c["atoms"]:
            need(dl<=word(a["lo"])<=word(a["hi"])<=du,"INPUT_BOX")
            source_lo,source_hi=(F(int(x[0]),int(x[1])) for x in a["source_interval"])
            need(word(a["lo"])<=source_lo<=source_hi<=word(a["hi"]),"RATIONAL_INPUT_CONVERSION")
        source_fl,source_fu=(F(int(x[0]),int(x[1])) for x in c["source_fee"])
        need(fl<=source_fl<=source_fu<=fu,"RATIONAL_FEE_CONVERSION")
        g=rows[cur];cur+=1
        keys(g,["kind","case","total","width_upper","product_upper","margin_lower"])
        need(g["kind"]=="guard" and g["case"]==c["id"] and
             type(g["total"]) is int and g["total"]==mass,"GUARD_BINDING")
        w,p,m=(word(g[k]) for k in ("width_upper","product_upper","margin_lower"))
        need(w>=du-dl and p>=beta*w and 0<m<=1-p,"STRICT_FULL_SUPPORT")
        nodes={};ends={}
        while cur<len(rows) and rows[cur].get("kind")!="result":
            r=rows[cur];cur+=1;need(r.get("case")==c["id"],"NODE_CASE")
            if r.get("kind")!="endpoint":
                node(r,nodes,op_counts);count+=1;continue
            keys(r,["kind","case","side","mean","variance","radicand",
                    "denominator","penalty","raw","value"])
            side=r["side"];need(side in ("lower","upper") and side not in ends,"ENDPOINT_SIDE")
            for k in ("mean","variance","radicand","denominator","penalty","raw","value"):
                need(type(r[k]) is int and r[k] in nodes,"ENDPOINT_NODE")
            mean,var=moments(c,"lo" if side=="lower" else "hi")
            for k,x in (("mean",mean),("variance",var),("radicand",1+var/h)):
                need(nodes[r[k]][0]<=x<=nodes[r[k]][1],"EXACT_CONTAINMENT")
            box=nodes[r["value"]]
            lower_bound(box[0],mean,var,h,beta,F(0));upper_bound(box[1],mean,var,h,beta,F(0))
            ends[side]=(r,mean,var)
        need(set(ends)=={"lower","upper"} and cur<len(rows),"ENDPOINTS")
        r=rows[cur];cur+=1
        keys(r,["kind","case","lower_endpoint","upper_endpoint","value","nodes","lo","hi"])
        need(r["kind"]=="result" and r["case"]==c["id"],"RESULT_CASE")
        need(type(r["nodes"]) is int and r["nodes"]==len(nodes),"RESULT_COUNT")
        for k in ("lower_endpoint","upper_endpoint","value"):
            need(type(r[k]) is int and r[k] in nodes,"RESULT_NODE")
        need(r["lower_endpoint"]==ends["lower"][0]["value"] and
             r["upper_endpoint"]==ends["upper"][0]["value"],"ENDPOINT_BINDING")
        final=word(r["lo"]),word(r["hi"]);need(final==nodes[r["value"]],"RESULT_WORDS")
        lower_bound(final[0],ends["lower"][1],ends["lower"][2],h,beta,fu)
        upper_bound(final[1],ends["upper"][1],ends["upper"][2],h,beta,fl)
        allowed=max(word(a["hi"])-word(a["lo"]) for a in c["atoms"])+fu-fl
        need(final[1]-final[0]<=allowed+F(1,10**10),"NUMERICAL_WIDTH")
        positive[c["id"]]={"lo":str(final[0]),"hi":str(final[1]),
                           "width":str(final[1]-final[0]),"nodes":len(nodes)}
    need(cur==len(rows)-1,"COMPLETE_EOF");keys(rows[cur],["kind","cases","nodes"])
    need(rows[cur]=={"kind":"complete","cases":len(cases),"nodes":count},"COMPLETE")
    need(len(positive)==29 and len(negative)==15,"REGISTERED_COUNTS")
    def bound(name):return F(positive[name]["lo"]),F(positive[name]["hi"])
    constant=bound("P00_constant");paid=bound("P01_paid_noop");free=bound("P02_free_noop")
    need(constant[0]<=F(-1,2)<=constant[1] and free[0]<=F(-1,2)<=free[1],"CONSTANT")
    need(paid[1]<constant[0],"PAID_NOOP_STRICTLY_WORSE")
    base=bound("P03_origin_base");shift=bound("P04_origin_shift");c=F(5,4)
    need(max(base[0]+c,shift[0])<=min(base[1]+c,shift[1]),"ORIGIN_EQUIVARIANCE")
    return {"schema":"hepta-native-cash-gplus-reader-result-v1","passed":True,
            "positive":positive,"negative":negative,"native_nodes":count,
            "operation_counts":op_counts,"paid_noop_strictly_worse":True,
            "origin_shift_overlap":True,"new_roots":0,"native_execution_calls":0,
            "max_extra_width_bound":"1/10000000000"}
