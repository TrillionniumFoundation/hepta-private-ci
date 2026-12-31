"""Physical-prior transport. Decoding alone never verifies raw source."""
from fractions import Fraction
import hashlib,io,json,struct
from cache_codec import _encode_q
from limits_work import MAX_BITS,canonical_bytes
import stream_composition as stream
from protected_reduction import digest_object
from prior_adapter import PROFILE,require_source_completed
from dyadic_gram import PROFILE as CHECKER_PROFILE
MAGIC=b"PFTPRC1\0"
FORMAT="pft.physical-prior-cache.dyadic-binary.v1"
HEADER_LIMIT=32768
MAX_CACHE_BYTES=4*1024*1024
NUMERATOR_BITS=1024
need=stream.need
def _sha_text(x):
    return type(x) is str and len(x)==64 and all(c in "0123456789abcdef" for c in x)
def _layout(c):
    need(c["schema"]==PROFILE and c["stage"] in ("source_batch","global_source_contract"),"Prior purpose")
    groups=tuple(tuple(x) for x in c["groups"]);pairs=tuple(tuple(x) for x in c["pair_order"])
    n=c["coordinates"]
    need(type(n) is int and 1<=n<=224 and tuple(x for g in groups for x in g)==tuple(range(n)),
         "Complete coordinate axis")
    need(all(1<=len(g)<=16 for g in groups)
         and pairs==tuple((i,i) for i in range(len(groups)))+tuple(
             (i,j) for i in range(len(groups)) for j in range(i+1,len(groups))),"Full canonical cross roster")
    return groups,pairs

def header_for(c):
    groups,pairs=_layout(c);batch=c["stage"]=="source_batch"
    return {"schema":FORMAT,"composition_profile":PROFILE,"composition_stage":c["stage"],
        "contract_sha256":digest_object(c),
        "global_contract_sha256":c["global_contract_sha256"] if batch else digest_object(c),
        "source_metadata_sha256":c["source_metadata_sha256"],"source_array_ids":c["source_array_ids"],
        "metric_recipe_sha256":c["metric_recipe_sha256"],
        "row_interval":tuple(c["row_interval"]) if batch else (0,c["physical_rows"]),
        "group_widths":[len(x) for x in groups],"pair_order":pairs,"source_records":c["record_count"],
        "physical_prior_applied":False,"full_physical_L2_solved":False,
        "maximum_numerator_bits":NUMERATOR_BITS,"maximum_denominator_bits":MAX_BITS}
def encode_prior_cache(a,c):
    require_source_completed(a,c);h=header_for(c)
    need(a["global_contract_sha256"]==h["global_contract_sha256"]
         and tuple(a["row_interval"])==tuple(h["row_interval"]),"Prior source coverage")
    raw_header=canonical_bytes(h);need(len(raw_header)<=HEADER_LIMIT,"Prior header cap")
    out=io.BytesIO();out.write(MAGIC);out.write(struct.pack(">I",len(raw_header)));out.write(raw_header)
    count=max_n=max_d=0
    def write_q(v):
        nonlocal count,max_n,max_d
        out.write(_encode_q(v));count+=1
        max_n=max(max_n,v.numerator.bit_length());max_d=max(max_d,v.denominator.bit_length())
        need(out.tell()<=MAX_CACHE_BYTES,"Prior transport cap")
    groups,pairs=_layout(c)
    for pair in pairs:
        for row in a["blocks"][pair]:
            for v in row:write_q(v)
    for i in range(len(groups)):
        for v in a["linear"][i]:write_q(v)
    write_q(a["constant"]);raw=out.getvalue()
    return raw,{"schema":FORMAT,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
        "exact_values":count,"maximum_numerator_bits":max_n,"maximum_denominator_bits":max_d,
        "source_verification_performed_by_encoding":False,"prior_regularizer_applications":0}

def decode_prior_transport(raw,expected_sha256,c):
    need(type(raw) is bytes and len(raw)<=MAX_CACHE_BYTES and _sha_text(expected_sha256)
         and hashlib.sha256(raw).hexdigest()==expected_sha256,"Prior cache byte identity")
    f=io.BytesIO(raw)
    def read(n):
        v=f.read(n);need(len(v)==n,"Truncated prior cache");return v
    need(read(len(MAGIC))==MAGIC,"Prior magic")
    size=struct.unpack(">I",read(4))[0];need(size<=HEADER_LIMIT,"Prior header cap")
    h=header_for(c)
    need(read(size)==canonical_bytes(h),"Prior source/purpose/layout header differs")
    def read_q():
        sign,size,exponent=struct.unpack(">BHH",read(5))
        need(sign in (0,1) and size<=128 and exponent<MAX_BITS,"Bounded prior dyadic")
        value=read(size);need(not value or value[0]!=0,"Nonminimal prior integer")
        numerator=int.from_bytes(value,"big")
        need(numerator.bit_length()<=NUMERATOR_BITS,"Prior numerator cap")
        if numerator==0:need(size==sign==exponent==0,"Canonical zero fraction")
        elif exponent:need(numerator&1==1,"Reduced dyadic fraction")
        return Fraction(-numerator if sign else numerator,1<<exponent)
    groups,pairs=_layout(c)
    a={"groups":groups,"pair_order":pairs,"blocks":{},"linear":{},"constant":None,
        "contract_sha256":h["contract_sha256"],"global_contract_sha256":h["global_contract_sha256"],
        "row_interval":tuple(h["row_interval"]),"records_verified":0,
        "source_records_claimed":h["source_records"],
        "physical_prior_applied":False,"source_verification":"TRANSPORT_ONLY",
        "transport_identity":{"bytes":len(raw),"sha256":expected_sha256}}
    for i,j in pairs:a["blocks"][(i,j)]=tuple(tuple(read_q() for _ in groups[j]) for _ in groups[i])
    for i,g in enumerate(groups):a["linear"][i]=tuple(read_q() for _ in g)
    a["constant"]=read_q();need(f.read(1)==b"","Trailing prior cache bytes")
    stream.validate_assembled(a)
    return a

def make_source_completion(a,c,cache_identity,source_ledger_sha256,
                           external_run_receipt_sha256,upstream_completion_sha256=()):
    """Emit linkage after a supervised complete run; this does not grant admission."""
    require_source_completed(a,c)
    need(type(cache_identity) is dict and set(cache_identity)=={"bytes","sha256"}
         and type(cache_identity["bytes"]) is int and 0<cache_identity["bytes"]<=MAX_CACHE_BYTES
         and _sha_text(cache_identity["sha256"]),"Emitted cache identity")
    need(_sha_text(source_ledger_sha256) and _sha_text(external_run_receipt_sha256),
         "Source ledger and separately observed run receipt required")
    need(type(upstream_completion_sha256) is tuple
         and all(_sha_text(x) for x in upstream_completion_sha256),"Upstream receipt roster")
    stage=c["stage"]
    need((stage=="source_batch" and not upstream_completion_sha256)
         or (stage=="global_source_contract" and len(upstream_completion_sha256)==len(c["batches"])
             and len(set(upstream_completion_sha256))==len(upstream_completion_sha256)),
         "Complete disjoint row-batch receipt roster")
    h=header_for(c)
    value={"schema":"pft.physical-prior-source-completion.v1","status":"COMPLETED_SOURCE_VERIFIED",
        "composition_stage":stage,"contract_sha256":h["contract_sha256"],
        "global_contract_sha256":h["global_contract_sha256"],"row_interval":h["row_interval"],
        "cache":cache_identity,"source_records_verified":c["record_count"],
        "original_checker_profile":CHECKER_PROFILE,"source_ledger_sha256":source_ledger_sha256,
        "external_run_receipt_sha256":external_run_receipt_sha256,
        "upstream_completion_sha256":upstream_completion_sha256,
        "physical_prior_applied":False,"full_physical_L2_solved":False}
    raw=canonical_bytes(value);need(len(raw)<=65536,"Completion receipt byte cap")
    return raw

def bind_external_completion(a,c,raw,external_pin):
    """Caller must admit the supervised receipt before this pure linkage check.

    The pin is never read from the cache. This routine cannot authenticate a
    self-issued worker receipt or establish resource admission. It does not
    rerun original source verification, which remains an explicit prerequisite.
    """
    need(a.get("source_verification")=="TRANSPORT_ONLY","Fresh transport-only cache required")
    need(type(external_pin) is dict and set(external_pin)=={"bytes","sha256"}
         and type(raw) is bytes and len(raw)<=65536
         and external_pin=={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},
         "Externally admitted completion identity differs")
    receipt=json.loads(raw);need(canonical_bytes(receipt)==raw,"Canonical completion receipt")
    h=header_for(c)
    keys={"schema","status","composition_stage","contract_sha256","global_contract_sha256",
          "row_interval","cache","source_records_verified","original_checker_profile",
          "source_ledger_sha256","external_run_receipt_sha256","upstream_completion_sha256",
          "physical_prior_applied","full_physical_L2_solved"}
    need(set(receipt)==keys and receipt["schema"]=="pft.physical-prior-source-completion.v1"
         and receipt["status"]=="COMPLETED_SOURCE_VERIFIED","Completion schema/status")

    for key in ("composition_stage","contract_sha256","global_contract_sha256","row_interval"):
        need(canonical_bytes(receipt[key])==canonical_bytes(h[key]),"Completion source coverage")
    need(receipt["cache"]==a["transport_identity"]
         and receipt["source_records_verified"]==c["record_count"]
         and receipt["original_checker_profile"]==CHECKER_PROFILE
         and receipt["physical_prior_applied"] is False
         and receipt["full_physical_L2_solved"] is False,"Completion mathematical scope")
    need(_sha_text(receipt["source_ledger_sha256"])
         and _sha_text(receipt["external_run_receipt_sha256"]),"Separate source/run evidence required")
    upstream=receipt["upstream_completion_sha256"]
    need(type(upstream) is list and all(_sha_text(x) for x in upstream)
         and len(set(upstream))==len(upstream),"Canonical upstream receipts")
    expected=0 if c["stage"]=="source_batch" else len(c["batches"])
    need(len(upstream)==expected,"Missing upstream physical row batch")
    out=dict(a);out["source_verification"]="EXTERNAL_PINNED_SOURCE_RECEIPT"
    out["records_verified"]=receipt["source_records_verified"]
    out["completion_receipt_sha256"]=external_pin["sha256"]
    out["source_verification_reperformed_by_decoder"]=False
    require_source_completed(out,c)
    return out
