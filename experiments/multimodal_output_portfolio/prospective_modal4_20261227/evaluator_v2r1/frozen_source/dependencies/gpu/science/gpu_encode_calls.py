"""Exactly one actual observed forward at a time; complete returns precede checks."""
from hashlib import sha256
import gpu_admission as admission
from gpu_tensor_words import ReturnedCalls,tensor_words

class Encoder:
    def __init__(self,model_root,binding,*,store,check):
        self.session=admission.load(model_root,binding,store=store,check=check)
        self.store,self.check=store,check
        s=self.session;self.calls=ReturnedCalls(store,check,s["torch"],s["np"])
        self.towers={"vision":0,"audio":0,"language":0};self.handles=[]
        self.forward_index=0
        model=s["model"]
        for name,module in (("vision",model.vision_tower),("audio",model.audio_tower),("language",model.language_model)):
            def hook(_module,_args,name=name):self.towers[name]+=1
            self.handles.append(module.register_forward_pre_hook(hook))

    def one(self,mode,observed_raw):
        from gpu_arguments import processor_arguments
        import neural_media_codecs as codec
        if type(mode) is not int or not 0<=mode<4 or type(observed_raw) is not bytes:
            raise ValueError("Only an actual observed modality payload")
        if self.forward_index>=28 or mode!=self.forward_index%4:
            raise ValueError("One fixed order of seven times four forwards")
        s=self.session;np,torch=s["np"],s["torch"]
        args=processor_arguments(mode,observed_raw,codec,np,s["Image"],s["VideoMetadata"])
        request={"mode":mode,"actual_observed_bytes":observed_raw,
                 "arguments":tensor_words(args,torch,np)}
        before=dict(self.towers)
        returned=self.calls.call("processor",request,
            lambda:s["processor"](**args,return_tensors="pt",padding=True,truncation=False))
        inputs=dict(returned);meta=inputs.pop("video_metadata",None)
        needed=(set(),{"pixel_values","image_position_ids"},{"input_features","input_features_mask"},
                {"pixel_values_videos","video_position_ids","num_frames_per_video"})[mode]
        if (not needed<=inputs.keys()
            or len({"pixel_values","pixel_values_videos","input_features"}&inputs.keys())!=int(mode!=0)
            or inputs["input_ids"].shape[0]!=1 or not 1<=inputs["input_ids"].shape[1]<=1024
            or sum(t.numel()*t.element_size() for t in inputs.values())>16*1024**2
            or any(not bool(torch.isfinite(t).all()) or t.device.type!="cpu" for t in inputs.values())):
            raise ValueError("Complete finite bounded actual processor tensors")
        if mode==3 and (meta is None or inputs["num_frames_per_video"].tolist()!=[4]):
            raise ValueError("Exactly four observed video frames")
        inputs=self.calls.call("input_to_cuda", {"mode":mode,"processor_tensors":tensor_words(inputs,torch,np)},
            lambda:{k:v.to("cuda:0") for k,v in inputs.items()})
        torch.cuda.synchronize()
        if any(t.device.type!="cuda" or t.device.index!=0 for t in inputs.values()):
            raise ValueError("Actual fixed CUDA input transfer")
        request={"mode":mode,"input_sha256":sha256(observed_raw).hexdigest(),
                 "input_tensors":tensor_words(inputs,torch,np),"model_revision":admission.MODEL_REV,
                 "explicit_extra_model_kwargs":{}}
        def invoke():
            with torch.inference_mode(), torch.autocast(device_type="cuda",enabled=False):
                result=s["model"](**inputs)
                torch.cuda.synchronize()
                return result
        output=self.calls.call("model_forward",request,invoke)
        hidden=output.last_hidden_state
        if tuple(hidden.shape)!=(1,inputs["input_ids"].shape[1],768) or not bool(torch.isfinite(hidden).all()):
            raise ValueError("Complete finite hidden array")
        def pooling():
            with torch.inference_mode():
                mask=inputs["attention_mask"].unsqueeze(-1).float()
                pooled=(hidden.float()*mask).sum(1)/mask.sum(1)
                unit=torch.nn.functional.normalize(pooled,p=2,dim=-1)
                return {"mask":mask,"pooled":pooled,"unit":unit}
        result=self.calls.call("pooling",{"model_call_id":self.calls.sequence,
                     "input_sha256":sha256(observed_raw).hexdigest()},pooling)
        if (not bool((result["mask"].sum(1)>0).all()) or not bool(torch.isfinite(result["pooled"]).all())
            or not bool(torch.isfinite(result["unit"]).all()) or float(torch.linalg.vector_norm(result["pooled"]))<=0):
            raise ValueError("Finite nonempty mean pooling and normalization")
        vector=np.stack([result["pooled"][0].cpu().numpy(),result["unit"][0].cpu().numpy()]).astype("<f4")
        raw=vector.tobytes(order="C")
        self.store.capture("encoder_f32_return_%03d"%self.forward_index,
            {"mode":mode,"input_sha256":sha256(observed_raw).hexdigest(),
             "raw_and_unit_f32le":raw,"shape":(2,768),"towers_before":before,"towers_after":dict(self.towers)})
        if len(raw)!=6144 or not np.isfinite(vector).all() or abs(float(np.linalg.norm(vector[1].astype(np.float64)))-1)>1e-5:
            raise ValueError("Exact finite raw/unit F32 return")
        delta={k:self.towers[k]-before[k] for k in before}
        if delta!={"vision":int(mode in (1,3)),"audio":int(mode==2),"language":1}:
            raise ValueError("Actual modality tower counts")
        index=self.forward_index;self.forward_index+=1
        return raw,{"index":index,"mode":mode,"input_sha256":sha256(observed_raw).hexdigest(),
                    "raw_f32_sha256":sha256(raw[:3072]).hexdigest(),
                    "unit_f32_sha256":sha256(raw[3072:]).hexdigest(),
                    "model_revision":admission.MODEL_REV,"towers":delta,
                    "all_processor_and_model_named_tensor_values_retained":True}

    def finish(self):
        s=self.session
        assets=admission.asset_identity(s["model_root"],s["binding"]["model_assets"],self.check)
        after_environment=admission.environment(s['binding'],self.check)
        self.store.capture("encoder_final_assets_and_counts",
            {"assets_after":assets,"calls":self.calls.counts,"towers":self.towers,
             'environment_after':{k:v for k,v in after_environment.items() if k!='transformer_root'},
             "returned_tensor_bytes":self.calls.return_tensor_bytes})
        if assets!=s["assets"]:raise ValueError("Fixed model source files changed")
        for name,body in s["transformer_originals"].items():
            if __import__("gpu_io").stable(s["transformer_root"]/name,1<<20)!=body:
                raise ValueError("Transformer source changed")
        if (self.forward_index!=28 or
            any(self.calls.counts.get(role)!={"attempted":28,"returned":28,"retained":28}
                for role in ("model_forward","processor","pooling","input_to_cuda"))
            or self.towers!={"vision":14,"audio":7,"language":28}):
            raise ValueError("Exactly twenty-eight fresh GPU forwards with complete returns")
        self.close()
        return {"complete":True,"actual_foundation_forwards":28,"target_accesses":0,
                "calls":self.calls.counts,"towers":dict(self.towers),
                "returned_tensor_bytes":dict(self.calls.return_tensor_bytes),"model_parameters_trained":False}
    def close(self):
        for hook in self.handles:hook.remove()
        self.handles=[]
