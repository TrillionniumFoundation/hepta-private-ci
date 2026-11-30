"""Persist complete original forward prefixes before cached-head validation.

Keys include renderer, ordered original row IDs, grad mode and exact batch
shape. ACT reports always use RAW input, including COMPACT PRICE arms.
"""
import time
import torch
from tensor_words import same_bits
from original.dataset import encode_rows
from original.resident_row_accounting import row_id
from original.resident_price_input import RAW
from original.model import tensor_hash

def checked_tensor(t, shape=None):
    if not torch.isfinite(t).all() or (shape is not None and tuple(t.shape)!=shape):
        raise ValueError("finite tensor/shape contract")
    return t

def scorer(cell, entry):
    logits=cell.model.scorer(entry["m"]).squeeze(-1).float()
    logits=logits.masked_fill(~entry["marker_mask"],-1e4)
    return checked_tensor(logits,(len(entry["row_ids"]),7))

def action_from_raw(cell, raw_entry, raw_logits):
    p=torch.softmax(raw_logits.detach(),-1)
    k=raw_entry["marker_mask"].sum(-1).clamp(min=2).float()
    ent=-(p*torch.log(p.clamp_min(1e-9))).sum(-1)/torch.log(k)
    top2=p.topk(2,-1).values
    features=torch.stack([top2[:,0],top2[:,0]-top2[:,1],ent,k/255.0],-1)
    act_input=torch.cat([raw_entry["pooled"],features],-1)
    act_input=act_input.to(cell.model.act_head[0].weight.dtype)
    return checked_tensor(cell.model.act_head(act_input),(len(raw_entry["row_ids"]),2))

class Cache:
    def __init__(self,cell,tokenizer,journal,work,persist):
        self.cell=cell;self.tokenizer=tokenizer;self.journal=journal;self.work=work
        self.persist=persist;self.entries={};self.capture_index=0;self.verify_index=0
    @staticmethod
    def key(profile,rows,grad):
        return profile,tuple(row_id(row) for row in rows),bool(grad)
    def _persist(self,name,tensors):
        return {"name":name,**self.persist(name,tensors)}
    def capture(self,profile,rows,grad):
        key=self.key(profile,rows,grad)
        if key in self.entries:raise ValueError("one original full forward per cache key")
        self.capture_index+=1
        batch=encode_rows(self.tokenizer,rows,price_input_profile=profile)
        if not batch["marker_mask"].all() or tuple(batch["marker_mask"].shape)!=(len(rows),7):
            raise ValueError("all seven original options must be present")
        captured={}
        def pre(name):
            def hook(module,args):
                if name in captured:raise ValueError("exactly one hook event")
                # Preserve raw F32 words, including a possible nonfinite failure.
                captured[name]=args[0].detach().clone()
            return hook
        handles=[self.cell.model.scorer.register_forward_pre_hook(pre("m")),
                 self.cell.model.scorer[3].register_forward_pre_hook(pre("g")),
                 self.cell.model.act_head.register_forward_pre_hook(pre("act_input"))]
        before=time.monotonic();cpu=time.process_time()
        self.work["full_forward_attempts"]+=1
        self.work["full_forward_rows_attempted"]+=len(rows)
        price=act=None;failure=None;returned=False
        try:
            self.cell.train(bool(grad))
            with torch.set_grad_enabled(bool(grad)):
                price,act=self.cell(**batch)
                returned=True
                self.work["full_forward_completed"]+=1
                price=price.detach().clone();act=act.detach().clone()
        except BaseException as exc:
            failure=exc
        finally:
            for handle in handles:handle.remove()
        cost={"forward_self_cpu_seconds":time.process_time()-cpu,
              "forward_wall_seconds":time.monotonic()-before}
        tensors={"marker_mask":batch["marker_mask"].detach().clone(),**captured}
        if price is not None:tensors["original_price"]=price
        if act is not None:tensors["original_act"]=act
        artifact=self._persist("FEATURE_%03d.safetensors"%self.capture_index,tensors)
        first={"event":"FULL_CAPTURE_RETURN_OR_FAILURE","profile":profile,
            "row_ids":list(key[1]),"grad_enabled":bool(grad),
            "batch_shape":list(batch["input_ids"].shape),"original_forward_returned":returned,
            "raw_tensor_artifact":artifact,"captured_tensor_names":list(tensors),**cost}
        if failure is not None:first["error"]={"type":type(failure).__name__,"message":str(failure)}
        self.journal(first)
        if failure is not None:raise failure
        if set(captured)!={"m","g","act_input"}:
            raise ValueError("complete frozen-feature hooks required")
        entry={"profile":profile,"row_ids":key[1],"grad_enabled":bool(grad),
               "marker_mask":batch["marker_mask"].detach().clone(),
               "m":checked_tensor(captured["m"],(len(rows),7,768)),
               "g":checked_tensor(captured["g"],(len(rows),7,768)),
               "pooled":checked_tensor(captured["act_input"][:,:768],(len(rows),768)),
               "original_price":checked_tensor(price,(len(rows),7)),
               "original_act":checked_tensor(act,(len(rows),2)),
               "tokenized":{name:tensor_hash(t) for name,t in batch.items()},
               "artifact":artifact}
        with torch.set_grad_enabled(bool(grad)):
            replay=scorer(self.cell,entry)
            replay_act=action_from_raw(self.cell,entry,replay)
        equal=same_bits(replay.detach(),price) and same_bits(replay_act.detach(),act)
        if not equal:
            failed=self._persist("CACHE_REPLAY_FAILURE_%03d.safetensors"%self.capture_index,
                {"replayed_price":replay.detach(),"replayed_act":replay_act.detach()})
            self.journal({"event":"CACHE_PARITY_FAILED","profile":profile,
                "row_ids":list(key[1]),"original":artifact,"replay":failed})
            raise ArithmeticError("cached head does not reproduce original full forward bitwise")
        self.work["cache_parity_checked"]+=1
        self.journal({"event":"CACHE_PARITY_CHECKED","profile":profile,"row_ids":list(key[1]),
            "grad_enabled":bool(grad),"raw_tensor_artifact":artifact,
            "feature_hashes":{n:tensor_hash(entry[n]) for n in ("m","g","pooled")},
            "price":price.tolist(),"act":act.tolist(),"parity":"EXACT_F32_WORDS",
            "tokenized":entry["tokenized"],
            "whole_capture_self_cpu_seconds":time.process_time()-cpu,
            "whole_capture_wall_seconds":time.monotonic()-before})
        self.entries[key]=entry
        return entry
    def get(self,profile,rows,grad):
        key=self.key(profile,rows,grad)
        if torch.is_grad_enabled()!=bool(grad):
            raise ValueError("cache grad mode mismatch")
        return self.entries[key]
    def single_logits(self,profile,rows):
        outputs=[]
        with torch.no_grad():
            self.cell.eval()
            for row in rows:outputs.append(scorer(self.cell,self.get(profile,[row],False))[0])
        return torch.stack(outputs)
    def price_and_action(self,profile,rows):
        price=[];action=[]
        with torch.no_grad():
            self.cell.eval()
            for row in rows:
                entry=self.get(profile,[row],False)
                raw=self.get(RAW,[row],False)
                p=scorer(self.cell,entry)
                rp=p if profile==RAW else scorer(self.cell,raw)
                price.append(p[0]);action.append(action_from_raw(self.cell,raw,rp)[0])
        return torch.stack(price),torch.stack(action)
    def full_verify(self,profile,rows,label):
        """Persist selected original-model return before checking exact parity."""
        checks=[];self.cell.eval()
        with torch.no_grad():
            for row in rows:
                entry=self.get(profile,[row],False)
                expected=scorer(self.cell,entry)
                expected_act=action_from_raw(self.cell,entry,expected)
                batch=encode_rows(self.tokenizer,[row],price_input_profile=profile)
                if {name:tensor_hash(t) for name,t in batch.items()}!=entry["tokenized"]:
                    raise ValueError("verification tokenized input changed")
                self.verify_index+=1
                before=time.monotonic();cpu=time.process_time()
                self.work["full_forward_attempts"]+=1
                self.work["full_forward_rows_attempted"]+=1
                failure=None;returned=False;actual=actual_act=None
                try:
                    actual,actual_act=self.cell(**batch)
                    returned=True;self.work["full_forward_completed"]+=1
                except BaseException as exc:failure=exc
                tensors={"expected_price":expected,"expected_act":expected_act}
                if actual is not None:tensors["actual_price"]=actual
                if actual_act is not None:tensors["actual_act"]=actual_act
                cost={"forward_self_cpu_seconds":time.process_time()-cpu,
                      "forward_wall_seconds":time.monotonic()-before}
                artifact=self._persist("VERIFY_%03d.safetensors"%self.verify_index,tensors)
                check={"event":"SELECTED_FULL_FORWARD_RETURN_OR_FAILURE","label":label,
                    "profile":profile,"row_id":row_id(row),"original_forward_returned":returned,
                    "raw_tensor_artifact":artifact,**cost}
                if failure is not None:
                    check["error"]={"type":type(failure).__name__,"message":str(failure)}
                    self.journal(check);raise failure
                equal=same_bits(actual,expected) and same_bits(actual_act,expected_act)
                check["parity"]="EXACT_F32_WORDS" if equal else "FAILED"
                self.journal(check)
                if not equal:raise ArithmeticError("selected adapter original full forward mismatch")
                self.work["selected_full_verifications"]+=1
                checks.append(check)
        return checks
