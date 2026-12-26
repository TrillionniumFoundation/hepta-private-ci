"""Retained calls to the original already-qualified pure constructor."""
from text_interpolation_candidate import exact_plan,rounded_plan,CandidateFailure
from nst_exact_records import encode,decode

class Construction:
    def __init__(self,meter):
        self.meter=meter;self.stages=[];self.calls=[]
    def _retain(self,tag,value):
        # Retain the full returned stage before the next cooperative check.
        name=self.meter.snapshot("shared_math_stage",{"tag":tag,"value":encode(value)})
        self.stages.append({"tag":tag,"capture":name})
        self.meter.store.gate()
    def exact(self,words,labels):
        def invoke(input_words,input_labels):
            try:
                value=exact_plan(input_words,input_labels,1,retain=self._retain)
                answer={"completed":True,"value":value,"bounded_refusal":None}
            except CandidateFailure as error:
                answer={"completed":False,"value":None,
                    "bounded_refusal":{"type":type(error).__name__,
                        "message":str(error),"details":error.details}}
            return encode(answer)
        record=self.meter.call("shared_exact_plan",invoke,words,labels)
        self.calls.append({"operation":"exact","return":record})
        return decode(record)
    def rounded(self,plan):
        def invoke(encoded_plan):
            try:
                value=rounded_plan(decode(encoded_plan),retain=self._retain)
                answer={"completed":True,"value":value,"bounded_refusal":None}
            except CandidateFailure as error:
                answer={"completed":False,"value":None,
                    "bounded_refusal":{"type":type(error).__name__,
                        "message":str(error),"details":error.details}}
            return encode(answer)
        record=self.meter.call("shared_rounded_plan",invoke,encode(plan))
        self.calls.append({"operation":"rounded","return":record})
        return decode(record)
    def prefix(self):
        return {"calls":tuple(self.calls),"stages":tuple(self.stages),
            "exact_fraction_transport":"nst_exact_records hex; no rational rounding",
            "original_physical_fraction_codec_unchanged":True}
