"""Exact frozen-feature reuse for the original Laya scorer/action computation.

Every entry is keyed by renderer, original ordered row IDs and grad-enabled
mode. Original complete forwards populate the cache once; cached replays must
be bit-identical before any parameter proposal. ACT always uses RAW input.
"""
from contextlib import nullcontext
import time
import torch
from original.dataset import encode_rows
from original.resident_row_accounting import row_id
from original.resident_price_input import RAW
from original.model import tensor_hash

def checked_tensor(t, shape=None):
    if not torch.isfinite(t).all() or (shape is not None and tuple(t.shape)!=shape):
        raise ValueError("finite tensor/shape contract")
    return t

def scorer(cell, entry):
    m=entry["m"]
    logits=cell.model.scorer(m).squeeze(-1).float()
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
    def __init__(self,cell,tokenizer,journal,work):
        self.cell=cell;self.tokenizer=tokenizer;self.journal=journal;self.work=work
        self.entries={}
    @staticmethod
    def key(profile,rows,grad):
        return profile,tuple(row_id(row) for row in rows),bool(grad)
    def capture(self,profile,rows,grad):
        key=self.key(profile,rows,grad)
        if key in self.entries:raise ValueError("one original full forward per cache key")
        batch=encode_rows(self.tokenizer,rows,price_input_profile=profile)
        if not batch["marker_mask"].all() or tuple(batch["marker_mask"].shape)!=(len(rows),7):
            raise ValueError("all seven original options must be present")
        captured={}
        def pre(name):
            def hook(module,args):
                if name in captured:raise ValueError("exactly one hook event")
                captured[name]=checked_tensor(args[0].detach()).clone()
            return hook
        handles=[self.cell.model.scorer.register_forward_pre_hook(pre("m")),
                 self.cell.model.scorer[3].register_forward_pre_hook(pre("g")),
                 self.cell.model.act_head.register_forward_pre_hook(pre("act_input"))]
        before=time.monotonic();cpu=time.process_time()
        self.work["full_forward_attempts"]+=1
        self.work["full_forward_rows_attempted"]+=len(rows)
        try:
            self.cell.train(bool(grad))
            with torch.set_grad_enabled(bool(grad)):
                price,act=self.cell(**batch)
                price=checked_tensor(price.detach(),(len(rows),7)).clone()
                act=checked_tensor(act.detach(),(len(rows),2)).clone()
        finally:
            for handle in handles:handle.remove()
        if set(captured)!={"m","g","act_input"}:
            raise ValueError("complete frozen-feature hooks required")
        entry={"profile":profile,"row_ids":key[1],"grad_enabled":bool(grad),
               "marker_mask":batch["marker_mask"].detach().clone(),
               "m":checked_tensor(captured["m"],(len(rows),7,768)),
               "g":checked_tensor(captured["g"],(len(rows),7,768)),
               "pooled":checked_tensor(captured["act_input"][:,:768],(len(rows),768)),
               "original_price":price,"original_act":act,
               "tokenized":{name:tensor_hash(t) for name,t in batch.items()}}
        # Head-only execution uses exactly the same grad mode and batch shape.
        with torch.set_grad_enabled(bool(grad)):
            replay=scorer(self.cell,entry)
            replay_act=action_from_raw(self.cell,entry,replay)
        if not torch.equal(replay.detach(),price) or not torch.equal(replay_act.detach(),act):
            raise ArithmeticError("cached head does not reproduce original full forward bitwise")
        self.work["full_forward_completed"]+=1
        self.work["cache_parity_checked"]+=1
        record={"event":"CACHE_CAPTURE","profile":profile,"row_ids":list(key[1]),
                "grad_enabled":bool(grad),"batch_shape":list(batch["input_ids"].shape),
                "cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-before,
                "feature_hashes":{n:tensor_hash(entry[n]) for n in ("m","g","pooled")},
                "price":price.tolist(),"act":act.tolist(),"parity":"EXACT_F32_WORDS",
                "tokenized":entry["tokenized"]}
        self.journal(record)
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
                e=self.get(profile,[row],False)
                raw=self.get(RAW,[row],False)
                p=scorer(self.cell,e)
                rp=p if profile==RAW else scorer(self.cell,raw)
                price.append(p[0]);action.append(action_from_raw(self.cell,raw,rp)[0])
        return torch.stack(price),torch.stack(action)
    def full_verify(self,profile,rows,label):
        """No new cache entry: independently rerun sealed selected weights."""
        checks=[]
        self.cell.eval()
        with torch.no_grad():
            for row in rows:
                entry=self.get(profile,[row],False)
                expected=scorer(self.cell,entry)
                expected_act=action_from_raw(self.cell,entry,expected)
                batch=encode_rows(self.tokenizer,[row],price_input_profile=profile)
                if {name:tensor_hash(t) for name,t in batch.items()}!=entry["tokenized"]:
                    raise ValueError("verification tokenized input changed")
                before=time.monotonic();cpu=time.process_time()
                self.work["full_forward_attempts"]+=1
                self.work["full_forward_rows_attempted"]+=1
                actual,actual_act=self.cell(**batch)
                if not torch.equal(actual,expected) or not torch.equal(actual_act,expected_act):
                    raise ArithmeticError("selected adapter original full forward mismatch")
                self.work["full_forward_completed"]+=1
                self.work["selected_full_verifications"]+=1
                check={"event":"SELECTED_FULL_FORWARD","label":label,"profile":profile,
                       "row_id":row_id(row),"cpu_seconds":time.process_time()-cpu,
                       "wall_seconds":time.monotonic()-before,"parity":"EXACT_F32_WORDS"}
                self.journal(check);checks.append(check)
        return checks
