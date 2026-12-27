"""Only reuse the identical exposed exports for one new closed static15 pair.

The returned cache is a live callback, never a typed-retention payload.
All other returned fields are plain values. No original target source, model,
codec, optimizer or native operation is called here.
"""
import hashlib
import json
import supervised_terminal as terminal
from mm4_inputs import file_read
from mm4_target_cache import _immutable_targets
from modal_recording import cost

JOINT_ARCHIVE={"bytes":287466778,"sha256":"694eef8f238212e8aebf9f01ffce19d0bcf838c51f36e9a6d1d83db3691cf75a"}
JOINT_SOURCE="307410482f8a8c8e68383bef110cfd0fd4884e57f74b0d8a898afb0665180a7a"
READER_PIN={"bytes":3212,"sha256":"e6367b163d9a0c0fb2b6ca6cf1470775af299f73bedc62f2c687d193e585b08b"}
TERMINAL_SOURCE="bebda1936a1dca786368a60c256cc8d72ca3a205d96d22edee346e169634c8ff"
DEPENDENCIES=("joint_target_export","joint_terminal_export","joint_readback_result")

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),
        ensure_ascii=True,allow_nan=False).encode()).hexdigest()

def emit(retain,label,value):
    receipt=retain(label,value)
    if type(receipt) is not dict or receipt.get("durable") is not True:
        raise ValueError("Actual durable Direct cache retention required")
    return receipt

def _targets(value):
    if type(value) is not dict or type(value.get("targets")) is not list or len(value["targets"])!=2:
        raise ValueError("Two original exported target rows")
    result=dict(value);rows=[]
    for row in value["targets"]:
        if type(row) is not list or len(row)!=4:raise ValueError("Four original decodes")
        decoded=[]
        for m,item in enumerate(row):
            if (type(item) is not list or len(item)!=3 or item[0] is not True
                or type(item[1]) is not list or type(item[2]) is not str
                or any(type(x) is not int for x in item[1])):
                raise ValueError("Exact JSON integer decoder return")
            codes=tuple(item[1])
            if m==0:
                if len(codes)>63 or any(not 0<=x<=255 for x in codes):raise ValueError("Text domain")
                bytes(codes).decode("utf-8","strict")
            else:
                lo,hi=(-32768,32767) if m==2 else (0,255)
                if len(codes)!=(0,3072,16000,12288)[m] or any(not lo<=x<=hi for x in codes):
                    raise ValueError("Original full numeric domain")
            decoded.append((True,codes,item[2]))
        rows.append(tuple(decoded))
    result["targets"]=tuple(rows);result["observation_identities"]=tuple(value["observation_identities"])
    _immutable_targets(result)
    return result

class Static15TargetCache:
    def __init__(self,value,binding,old_seals,*,retain):
        self._value=value;self._binding=dict(binding);self._old_seals=tuple(old_seals)
        self._binding_digest=digest(binding);self._target_digest=digest(value)
        self._law=value["target_law_identity"];self._retain=retain
        self._attempts=[];self._failed=False
    @property
    def binding_identity(self):return self._binding_digest
    @property
    def target_law_identity(self):return self._law
    def _check(self):
        if digest(self._value)!=self._target_digest or digest(self._binding)!=self._binding_digest:
            raise ValueError("Frozen original target return and binding changed")
        _immutable_targets(self._value)

    def reuse(self,request):
        self._check()
        fields={"cohort_identity","observation_identities","generation_identity","generation_receipt",
                "source_manifest_sha256","kind","binding_identity"}
        if (self._failed or len(self._attempts)>=1 or type(request) is not dict or set(request)!=fields
            or request["kind"]!="fixed_static15" or request["binding_identity"]!=self.binding_identity
            or type(request["generation_receipt"]) is not dict or request["generation_receipt"].get("durable") is not True
            or any(request[k]!=self._binding[k] for k in
                   ("cohort_identity","observation_identities","source_manifest_sha256"))):
            raise ValueError("Exactly one independently closed fixed-static15 pair using the original law")
        identity=request["generation_identity"];terminal.require_digest(identity,"Direct generation")
        if identity in self._old_seals or any(x["generation_identity"]==identity for x in self._attempts):
            raise ValueError("No old joint closure or repeated Direct closure")
        self._attempts.append(dict(request))
        try:
            emit(self._retain,"Direct.cache.reuse_request",{"request":request,
                "ordinal":len(self._attempts),"original_target_return_digest":self._target_digest,
                "caller_must_use_new_fixed_static15_verify_closed_8":True})
            emit(self._retain,"Direct.cache.complete_return",self._value)
            return self._value
        except BaseException:
            self._failed=True
            raise
    def record(self):
        self._check()
        return {"binding_identity":self.binding_identity,"target_law_identity":self.target_law_identity,
            "target_return_digest":self._target_digest,"attempts":tuple(self._attempts),
            "failed":self._failed,"cache_reuses":len(self._attempts),"new_private_target_source_reads":0,
            "original_codec_calls":0,"model_calls":0,"native_calls":0,
            "historically_exposed_development":True,"prospective_or_unseen":False,
            "original_joint_source_reads_not_erased":self._value["new_scientific_source_reads"]}

def _load_exports(frozen_dependencies,public,owner_source_sha,*,retain,recorder):
    if type(frozen_dependencies) is not dict or set(frozen_dependencies)!=set(DEPENDENCIES):
        raise ValueError("Exact three frozen joint export dependencies")
    values={};pins={}
    for name in DEPENDENCIES:
        pin=frozen_dependencies[name]
        if type(pin) is not dict or set(pin)!={"path","bytes","sha256"}:
            raise ValueError("Exact path/bytes/SHA export pin")
        terminal.require_digest(pin["sha256"],"export")
        emit(retain,"Direct.export.request",{"name":name,"pin":pin,"byte_cap":2<<20})
        raw=recorder.call('fixed.exposed_export.read',cost(),file_read,pin,2<<20)
        emit(retain,"Direct.export.raw_return",{"name":name,"pin":pin,"bytes":raw})
        value=recorder.call('fixed.exposed_export.parse',cost(),json.loads,raw)
        emit(retain,"Direct.export.parsed_return",{"name":name,"value":value})
        values[name]=value;pins[name]={k:pin[k] for k in ("bytes","sha256")}
    readback=values["joint_readback_result"]
    if (pins["joint_readback_result"]!=READER_PIN or readback.get("passed") is not True
        or readback["schema"]!="ndu.mm4.actual-SSE-once.independent-readback.v1"
        or readback["archive"]!=JOINT_ARCHIVE
        or readback["unchanged_target_binding_and_return_digest_verified"] is not True
        or readback["new_private_target_source_reads"]!=0):
        raise ValueError("Exact successful independently validated original joint archive")
    for name,file in (("joint_target_export","EXPOSED_TARGET_RETURN.json"),
                      ("joint_terminal_export","FIXED_TERMINAL_DEFINITION.json")):
        if pins[name]!=readback["exports"][file]:raise ValueError("Same readback-export byte identities")
    target=values["joint_target_export"];fixed=values["joint_terminal_export"]
    if (target["schema"]!="ndu.once.validated-exposed-target-export.v1"
        or fixed["schema"]!="ndu.once.validated-terminal-export.v1"
        or target["archive"]!=JOINT_ARCHIVE or fixed["archive"]!=JOINT_ARCHIVE
        or target["source_manifest_sha256"]!=JOINT_SOURCE or fixed["candidate_realign"] is not False):
        raise ValueError("Original joint target and terminal export lineage")
    value=_targets(target["value"])
    binding=dict(target["binding"]);binding["observation_identities"]=tuple(binding["observation_identities"])
    if (digest(value)!=target["target_return_digest"] or digest(binding)!=target["binding_identity"]
        or digest(target["source_pins"])!=target["source_pins_identity"]
        or binding["stage"]!="training" or binding["source_manifest_sha256"]!=owner_source_sha
        or binding["cohort_identity"]!=public["cohort_identity"]
        or binding["observation_identities"]!=tuple(p.identity for p in public["packets"])
        or value["observation_identities"]!=binding["observation_identities"]
        or value["target_manifest_sha256"]!=binding["target_manifest_sha256"]):
        raise ValueError("Identical public cohort, source and already exposed target law")

    definition=fixed["definition"];terminal_id=fixed["terminal_definition_identity"]
    if (definition["implementation_source_sha256"]!=TERMINAL_SOURCE
        or digest(definition)!=terminal_id or len(definition["bindings"])!=2
        or len(public["packets"])!=2):
        raise ValueError("Same frozen two-row supervised terminal")
    binding_values=[];bindings=[]
    for i,original in enumerate(definition["bindings"]):
        b=dict(original)
        for name in ("text_positions","text_labels"):b[name]=tuple(b[name])
        for name in ("numeric_missing","numeric_target_codes"):
            b[name]=tuple(tuple(row) for row in b[name])
        admitted=terminal.TargetBinding(**b).validate()
        packet=public["packets"][i]
        if (b["packet_identity"]!=packet.identity or b["provenance"]!="released-development-target"
            or b["text_positions"]!=packet.memories[0].missing[:4]
            or b["numeric_missing"]!=tuple(item.missing for item in packet.memories[1:])
            or b["numeric_target_codes"]!=tuple(tuple(value["targets"][i][m][1][j]
                for j in b["numeric_missing"][m-1]) for m in (1,2,3))):
            raise ValueError("Original fixed masks, positions and complete target codes")
        bundle={"schema":"ndu.mm4.canonical-decoded-development-target.v1",
            "target_manifest_sha256":value["target_manifest_sha256"],
            "target_law_identity":value["target_law_identity"],
            "observation_identity":packet.identity,"row":i,"targets":value["targets"][i]}
        if digest(bundle)!=b["target_artifact_sha256"]:
            raise ValueError("Same original canonical decoded target artifact")
        binding_values.append(b);bindings.append(admitted)
    check=terminal.SmoothTerminal(TERMINAL_SOURCE,tuple(bindings)).validate()
    if (check.identity!=terminal_id
        or [b.identity for b in bindings]!=fixed["binding_identities"]
        or digest(tuple(binding_values))!=digest(fixed["alignment_return"]["binding_values"])):
        raise ValueError("No label realignment, profile or objective replacement")
    old_seals=target["two_closed_joint_generation_seals"]
    if type(old_seals) is not list or len(old_seals)!=2 or len(set(old_seals))!=2:
        raise ValueError("Two actual earlier joint closure identities")
    for seal in old_seals:terminal.require_digest(seal,"earlier joint closure")
    cache=Static15TargetCache(value,binding,old_seals,retain=retain)
    evidence={"schema":"ndu.Direct.fixed-joint-target-export-admission.v1",
        "dependency_pins":pins,"original_joint_archive":JOINT_ARCHIVE,
        "original_joint_source_manifest_sha256":JOINT_SOURCE,
        "expected_terminal_identity":terminal_id,"target_binding_identities":fixed["binding_identities"],
        "expected_baseline_output_identities":tuple(b["baseline_output_identity"] for b in binding_values),
        "new_export_artifact_reads":3,"new_private_target_source_reads":0,
        "new_model_native_original_codec_calls":0,"alignment_DP_calls":0,"candidate_realign":False,
        "historical_joint_scientific_source_reads":value["new_scientific_source_reads"],
        "source_request_is_already_exposed_development":True,"cache_initial_state":cache.record()}
    emit(retain,"Direct.complete_fixed_target_export_admission",{
        "binding_values":tuple(binding_values),"expected_terminal_identity":terminal_id,"evidence":evidence})
    return {"cache":cache,"binding_values":tuple(binding_values),
            "expected_terminal_identity":terminal_id,"evidence":evidence}


def load_after_seal(frozen_dependencies, public, owner_source_sha, *, rows, closed, store, recorder):
    """New explicit8-payload port; original128 gate is never relaxed or called.

    All export validation below remains the original development-law parser.
    The two old Joint seals are historical lineage, not this new generation.
    """
    from fixed_static15 import verify_closed
    proof = verify_closed(rows, closed, store)
    store.snapshot("fixed.exports.original8payload_admission", proof)
    if recorder.rows:
        raise ValueError('Fresh six-call original-export file/JSON ledger')
    result = _load_exports(frozen_dependencies, public, owner_source_sha,
                           retain=store.snapshot, recorder=recorder)
    if len(recorder.rows) != 6 or recorder.failed:
        raise ValueError('Exactly three complete raw and three JSON export returns')
    store.snapshot("fixed.exports.complete_admission", {k:v for k,v in result.items() if k != "cache"})
    return result
