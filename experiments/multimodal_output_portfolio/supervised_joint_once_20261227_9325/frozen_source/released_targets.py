"""One fresh source read of already exposed development targets, then cache.

Called only through the original TargetRelease after complete hard generation.
This new study records its own source reads; prior exposure is never erased.
"""
from pathlib import Path
import neural_media_codecs as codec
import modal_finite_table as table
from modal_recording import cost
from mm4_inputs import file_read
from mm4_targets import _descriptor
from mm4_target_cache import _immutable_targets
from mm4_contract import ORDINALS, EPISODES, GROUPS

class ReleasedDevelopmentTargets:
    def __init__(self,admitted,public,pins,*,source_sha,owner_source_sha,recorder):
        if (pins["schema"]!="ndu.mm4.supervised-once.exposed-target-pins.v1"
            or pins["already_exposed_development"] is not True
            or pins["new_unseen_or_prospective_read"] is not False or len(pins["rows"])!=2
            or tuple(r["ordinal"] for r in pins["rows"])!=(2,3) or recorder.rows):
            raise ValueError("Fixed previously exposed two-row source pins")
        for i,row in enumerate(pins["rows"]):
            original=admitted["selected"][i]["target_metadata"]
            if {k:row["descriptor"][k] for k in ("bytes","sha256")}!={k:original["descriptor"][k] for k in ("bytes","sha256")}:
                raise ValueError("Exact historical descriptor pin")
            if len(row["payloads"])!=4:raise ValueError("Four source payload pins")
            for m,pin in enumerate(row["payloads"]):
                if {k:pin[k] for k in ("bytes","sha256")}!={k:original["targets"][m][k] for k in ("bytes","sha256")}:
                    raise ValueError("Exact historical target payload pin")
                if Path(pin["path"]).name!=str(m)+".raw":
                    raise ValueError("Explicit target mode mapping")
        self.admitted,self.public,self.pins=admitted,public,pins
        self.recorder=recorder;self.value=None;self.failed=False
        self.seals=[];self.source_counts={"descriptors":0,"payloads":0,"decodes":0}
        self.binding={"schema":"ndu.modal4.target-reader-binding.v1",
            "source_manifest_sha256":owner_source_sha,"cohort_identity":public["cohort_identity"],
            "observation_identities":tuple(p.identity for p in public["packets"]),
            "target_manifest_sha256":table._digest(pins),"reader_source_sha256":source_sha,
            "stage":"training"}
        self._binding_digest=table._digest(self.binding)
        self._pins_digest=table._digest(self.pins)
        self._target_digest=None

    def _require_unchanged(self):
        if (table._digest(self.binding)!=self._binding_digest
            or table._digest(self.pins)!=self._pins_digest
            or (self.value is not None and table._digest(self.value)!=self._target_digest)):
            raise ValueError("Fixed binding, source pins and returned development target law")

    def __call__(self,request):
        self._require_unchanged()
        if (type(request) is not dict
            or set(request)!=set(self.binding)|{"generation_seal","generation_receipt"}
            or self.failed or len(self.seals)>=2
            or any(request.get(k)!=v for k,v in self.binding.items())
            or request.get("generation_receipt",{}).get("durable") is not True
            or request.get("generation_seal") in self.seals):
            raise ValueError("Two new closed endpoints; one target source read and one cache reuse")
        self.seals.append(request["generation_seal"])
        if self.value is not None:
            _immutable_targets(self.value)
            self.recorder.snapshot("supervised.targets.candidate_cache_reuse",
                {"request":request,"returned":self.value,"new_source_reads":0})
            return self.value
        r=self.recorder
        r.snapshot("supervised.targets.first_source_request",
            {"request":request,"source_pins":self.pins,"previously_exposed_development":True,
             "baseline_192_closed_before_this_study_source_read":True})
        try:
            import json
            descriptors=[]
            for i,ordinal in enumerate(ORDINALS):
                row=self.pins["rows"][i]
                raw=r.call("supervised.targets.descriptor_read",cost(),file_read,row["descriptor"],65536)
                self.source_counts["descriptors"]+=1
                value=r.call("supervised.targets.descriptor_parse",cost(),json.loads,raw)
                checked=r.call("supervised.targets.descriptor_admission",cost(),_descriptor,
                    value,self.admitted["selected"][i]["target_metadata"],ordinal,EPISODES[i],GROUPS[i])
                descriptors.append(checked)
            targets=[]
            for i,row in enumerate(self.pins["rows"]):
                values=[]
                for m,pin in enumerate(row["payloads"]):
                    expected=descriptors[i]["targets"][m]
                    if (expected["name"]!="private/targets/"+str(m)+".raw"
                        or {k:expected[k] for k in ("bytes","sha256")}!={k:pin[k] for k in ("bytes","sha256")}):
                        raise ValueError("Descriptor/source payload identity")
                    raw=r.call("supervised.targets.payload_read",cost(),file_read,pin,32768)
                    self.source_counts["payloads"]+=1
                    value=r.call("supervised.targets.original_decode",cost(decode=1),codec.decode,m,raw)
                    self.source_counts["decodes"]+=1
                    values.append(value)
                targets.append(tuple(values))
            value={"targets":tuple(targets),
                "observation_identities":self.binding["observation_identities"],
                "target_manifest_sha256":self.binding["target_manifest_sha256"],
                "target_law_identity":table._digest({
                    "schema":"ndu.mm4.supervised-once.actual-exposed-target-law.v1",
                    "source_pins":self.pins,"observations":self.binding["observation_identities"],
                    "quality":"original exact_reward normalized SSE and edit-distance"}),
                "new_scientific_source_reads":dict(self.source_counts),
                "stage":"previously_exposed_development_training",
                "historical_exposure_not_erased":True}
            r.snapshot("supervised.targets.complete_actual_return",value)
            _immutable_targets(value)
            if (self.source_counts!={"descriptors":2,"payloads":8,"decodes":8}
                or len(r.rows)!=22 or r.failed or r.returned_work!=cost(decode=8)):
                raise ValueError("Exact single release 22-call matrix")
            self.value=value
            self._target_digest=table._digest(value)
            return value
        except BaseException as error:
            self.failed=True
            r.snapshot("supervised.targets.failed_prefix",
                {"error":(type(error).__name__,str(error)),"counts":dict(self.source_counts),
                 "seals":tuple(self.seals),"automatic_source_retry":False})
            raise

    def record(self):
        self._require_unchanged()
        return {"binding_identity":self._binding_digest,"source_pins_identity":self._pins_digest,
            "target_return_digest":self._target_digest,"immutable_target_return_checked":True,
            "source_counts":dict(self.source_counts),"generation_seals":tuple(self.seals),
            "source_successfully_released":self.value is not None,"failed":self.failed,
            "target_source_rereads":0,"new_unseen_or_prospective":False}
