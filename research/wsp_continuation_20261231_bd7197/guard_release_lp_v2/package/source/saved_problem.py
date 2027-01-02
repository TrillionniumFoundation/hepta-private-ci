"""Decode exactly three saved decision-cell records; no Stage A/model/readout.
The prior409-row IDEAL record is reconstructed from its saved affine rows only.
"""
import hashlib
import json
import time
from fractions import Fraction

INPUTS = {
 "domain": (771029, "3b075bc9b6d7465d97627c7b191fadef89410ae53649c31b41890a38df74c22e"),
 "truth": (189963, "d1a8c70a8602d5ca262b63b427494da912d712a6489dda40513ee9072948de66"),
 "check": (487837, "edad7019c68a1220762173e4009a4e1a4f3ebdc1155da218c0c2152a1302d3b0"),
}
PAIR_IDS = (24220046,24220047,24220104,24220105)
WRONG_IDS = (24220006,24220007,24220046,24220047,24220064,24220065,
 24220076,24220077,24220090,24220091,24220104,24220105,24220112,24220113,
 24220120,24220121,24420020,24420021,24420042,24420043,24420104,24420105)
ARMS = (("PAIR_RELEASE375",PAIR_IDS),("WRONG22_RELAX357",WRONG_IDS))
TRUTH_INDICES = (26,27,42,43,56,57,64,65,68,69,70,71,84,85,88,89,92,93,
                 102,103,108,109,110,111,114,115,116,117,118,119)

def need(ok, code):
    if not ok:
        raise ValueError(code)

class Decoder:
    def __init__(self, deadline, guard):
        self.deadline,self.guard,self.counts = deadline,guard,{}

    def mark(self,name,n=1):
        self.counts[name] = self.counts.get(name,0)+n

    def due(self):
        self.guard()
        if time.monotonic() >= self.deadline:
            raise TimeoutError("SAVED_DECODER_DEADLINE")

    def q(self,obj):
        self.due()
        need(type(obj) is dict and set(obj)=={"numerator","denominator"},"EXACT_RATIONAL_OBJECT")
        n,d=obj["numerator"],obj["denominator"]
        need(type(n) is str and type(d) is str and 0<len(n)<=10000 and 0<len(d)<=10000,"RATIONAL_TEXT_BOUND")
        a=n[1:] if n.startswith("-") else n
        need(a and a.isascii() and a.isdecimal() and d.isascii() and d.isdecimal(),"RATIONAL_ASCII")
        ni,di=int(n),int(d)
        need(di>0 and str(ni)==n and str(di)==d,"CANONICAL_INTEGER_TEXT")
        need(abs(ni).bit_length()<=32768 and di.bit_length()<=32768,"SAVED_INPUT_BIT_BOUND")
        q=Fraction(ni,di)
        need(str(q.numerator)==n and str(q.denominator)==d,"REDUCED_SAVED_RATIONAL")
        self.mark("saved_rational_cells_decoded")
        return q

    def row(self,item):
        self.due()
        need(type(item) is dict and set(item)=={"name","constant","coefficients","origin"},"SAVED_ROW_SCHEMA")
        need(type(item["name"]) is str and 0<len(item["name"])<=160 and type(item["origin"]) is dict,
             "SAVED_NAME_ORIGIN")
        need(type(item["coefficients"]) is list and len(item["coefficients"])==12,"SAVED_DOMAIN_DIMENSION")
        self.mark("original_domain_rows_decoded")
        return dict(name=item["name"],constant=self.q(item["constant"]),
                    coefficients=tuple(self.q(x) for x in item["coefficients"])+(Fraction(),),
                    origin=dict(item["origin"]))

def _pairs(items):
    out={}
    for k,v in items:
        need(k not in out,"DUPLICATE_JSON_KEY")
        out[k]=v
    return out

def _no_float(x):
    raise ValueError("SAVED_RECORD_UNEXPECTED_FLOAT")

def prepare(raw_inputs, deadline, guard):
    need(type(raw_inputs) is dict and set(raw_inputs)==set(INPUTS),"EXACT_THREE_RAW_INPUTS")
    decoder=Decoder(deadline,guard);docs={}
    for key,(size,digest) in INPUTS.items():
        decoder.due()
        raw=raw_inputs[key]
        need(type(raw) is bytes and len(raw)==size and hashlib.sha256(raw).hexdigest()==digest,
             "SAVED_INPUT_RAW_IDENTITY_"+key)
        docs[key]=json.loads(raw,object_pairs_hook=_pairs,parse_float=_no_float,parse_constant=_no_float)
        decoder.mark("complete_saved_JSON_documents_parsed")
        decoder.mark("complete_saved_JSON_bytes_parsed",len(raw))
    d,t,c=docs["domain"],docs["truth"],docs["check"]
    need(d["schema"]=="hepta.primary12.domain.v1" and len(d["rows"])==379,"ORIGINAL_DOMAIN_379")
    domain_rows=tuple(decoder.row(row) for row in d["rows"])
    need(len({r["name"] for r in domain_rows})==379,"UNIQUE_ORIGINAL_DOMAIN_NAMES")
    old_words=tuple(d["original_old24_words"])
    need(len(old_words)==48 and all(type(x) is int and 0<=x<2**32 for x in old_words),"ORIGINAL_OLD48_WORDS")
    costs=tuple(decoder.q(x) for x in d["cost"])
    old_cost=decoder.q(d["old_cost"])
    need(len(costs)==12 and all(x>0 for x in costs) and 0<=old_cost<=4,"ORIGINAL_POSITIVE_COSTS")
    a0=tuple(decoder.q(x) for x in d["a0"])
    need(len(a0)==12,"ORIGINAL_CURRENT_A0")
    need(type(t) is list and len(t)==30,"SAVED_THIRTY_TRUTHS")
    truth_rows=[]
    need(tuple(r["original_index"] for r in t)==TRUTH_INDICES,"EXACT_ORIGINAL_UNPROTECTED_INDICES")
    for item in t:
        decoder.due()
        index,rid,y=item["original_index"],item["row_id"],item["label"]
        need(type(index) is int and type(rid) is int and rid==24020000+index and
             type(y) is int and y in (-1,1),"ORIGINAL_TRAIN_TRUTH_ID")
        need(type(item["linear"]) is list and len(item["linear"])==12,"SAVED_TRUTH_DIMENSION")
        b=decoder.q(item["bias"])
        v=tuple(decoder.q(x) for x in item["linear"])
        truth_rows.append(dict(name="truth_"+str(rid),constant=y*b,
              coefficients=tuple(y*x for x in v)+(Fraction(-1),),
              origin={"kind":"UNPROTECTED_TRAIN_TRUTH","model":"IDEAL","row_id":rid,
                      "original_index":index,"label":y}))
        decoder.mark("saved_TRAIN_truth_labels_used")
        decoder.mark("saved_IDEAL_signed_coefficients_constructed",13)
    need(c["status"]=="EXACT_LP_OPTIMUM_VERIFIED" and c["optimality_verified"] is True
         and c["actual_backend_qualified"] is False,"COMPLETED_ORIGINAL_IDEAL_CHECK")
    point=tuple(decoder.q(x) for x in c["point"])
    slack=tuple(decoder.q(x) for x in c["all_slacks"])
    upper=decoder.q(c["dual_upper_bound"])
    need(len(point)==13 and len(slack)==409 and point[-1]==upper and upper<0,
         "ORIGINAL_BASELINE_POINT_AND_SLACKS")
    need(c["dual_upper_bound"]==c["primal_lower_bound"],"ORIGINAL_PRIMAL_DUAL_RECORD_EQUAL")
    support=c["positive_dual_support"]
    need(type(support) is list and len(support)<=13,"ORIGINAL_SPARSE_DUAL")
    seen=set();dual=[]
    for item in support:
        index=item["index"]
        need(type(index) is int and 0<=index<409 and index not in seen,"ORIGINAL_DUAL_INDEX")
        seen.add(index)
        value=decoder.q(item["multiplier"])
        need(value>0,"ORIGINAL_POSITIVE_DUAL")
        dual.append((index,value))
    original_rows=domain_rows+tuple(truth_rows)
    for item in support:
        r=original_rows[item["index"]]
        need(r["name"]==item["name"] and r["origin"]==item["origin"],"ORIGINAL_SUPPORT_ROW_ORIGIN")
    need(set(PAIR_IDS).issubset(WRONG_IDS) and len(set(WRONG_IDS))==22,"FROZEN_NESTED_RELEASE_SETS")
    by_id={row["origin"].get("row_id"):i for i,row in enumerate(domain_rows)
           if row["origin"].get("kind")=="ORIGINAL_PROTECTED_TRAIN_ROW"}
    need(len(by_id)==354 and all(rid in by_id for rid in WRONG_IDS),"RELEASES_ARE_ORIGINAL_PROTECTIONS")
    need(all(domain_rows[by_id[rid]]["origin"]["role"]=="dynamic_old_sign" for rid in WRONG_IDS),
         "NO_STATIC_OR_OTHER_ROLE_RELEASE")
    return {"original_rows":original_rows,"domain_rows":domain_rows,"truth_rows":tuple(truth_rows),
       "original_current_a0":a0,"old48_words":old_words,"old_cost":old_cost,"costs":costs,
       "anchor":point,"original_saved_slacks":slack,"original_upper":upper,
       "original_proposal":{"status":"OPTIMUM_PROPOSED","point":point,"dual":tuple(dual)},
       "counts":dict(decoder.counts),"raw_identity":{k:{"bytes":v[0],"sha256":v[1]} for k,v in INPUTS.items()}}

def build_variant(prepared, arm):
    need(arm in dict(ARMS),"FROZEN_ARM")
    removed=set(dict(ARMS)[arm])
    original=prepared["original_rows"]
    mapping=tuple(i for i,row in enumerate(original)
                  if i>=379 or row["origin"].get("row_id") not in removed)
    rows=tuple(original[i] for i in mapping)
    dropped=tuple(i for i in range(379) if i not in set(mapping))
    need(len(dropped)==len(removed) and len(rows)==409-len(removed),"EXACT_RELEASE_COUNTS")
    return rows,mapping,dropped
