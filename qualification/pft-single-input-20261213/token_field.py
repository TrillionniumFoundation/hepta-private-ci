"""A token-choice quotient field with a separate current-logit margin step."""

import time

import numpy as np

from field import ConditionalField


class TokenField:
    def __init__(self, hidden, labels, negatives, nuisance, rank, threshold):
        self.field = ConditionalField(hidden,labels,np.ones(len(labels)),negatives,nuisance,rank)
        self.threshold = float(threshold)
        if self.threshold not in [0.0,0.5]:
            raise ValueError("Unregistered score threshold")
        self.reset_counts()

    def reset_counts(self):
        self.calls = 0
        self.rows = 0
        self.accepted_rows = 0
        self.changed_rows = 0
        self.rejected_nonfinite = 0
        self.margin_failures = 0
        self.routing_seconds = 0.0
        self.minimum_accepted_margin = None

    def apply(self, hidden, logits, first=False, center=None):
        started = time.perf_counter()
        out = np.asarray(logits,dtype=np.float32).copy()
        scores = self.field.corrections(hidden)
        good = np.isfinite(hidden).all(axis=1) & np.isfinite(out).all(axis=1) & np.isfinite(scores).all(axis=1)
        safe = np.where(np.isfinite(scores),scores,0.0)
        winner = safe.argmax(axis=1)
        maximum = safe[np.arange(len(safe)),winner]
        unique = (safe==maximum[:,None]).sum(axis=1)==1
        accepted = good & unique & (maximum>self.threshold)
        changed = np.zeros(len(hidden),dtype=bool)
        self.last_tokens = np.full(len(hidden),-1,dtype=np.int64)
        self.last_margins = np.full(len(hidden),np.nan)
        for i in np.flatnonzero(accepted):
            token = int(self.field.classes[winner[i]])
            if not 0<=token<out.shape[1]:
                accepted[i] = False
                self.margin_failures += 1
                continue
            other = max(float(np.max(out[i,:token])) if token else -float("inf"),
                        float(np.max(out[i,token+1:])) if token+1<out.shape[1] else -float("inf"))
            desired = other+3.0
            value = np.float32(desired)
            if float(value)-other<3.0:
                value = np.nextafter(value,np.float32(np.inf),dtype=np.float32)
            value = max(out[i,token],value)
            margin = float(value)-other
            if not np.isfinite(value) or margin<3.0:
                accepted[i] = False
                self.margin_failures += 1
                continue
            changed[i] = value!=out[i,token]
            out[i,token] = value
            self.last_tokens[i] = token
            self.last_margins[i] = margin
            self.minimum_accepted_margin = margin if self.minimum_accepted_margin is None else min(self.minimum_accepted_margin,margin)
        self.last_accepted = accepted
        self.calls += 1
        self.rows += len(hidden)
        self.accepted_rows += int(accepted.sum())
        self.changed_rows += int(changed.sum())
        self.rejected_nonfinite += int((~good).sum())
        self.routing_seconds += time.perf_counter()-started
        return out,changed

    def counters(self):
        return {key:getattr(self,key) for key in ["calls","rows","accepted_rows","changed_rows",
                "rejected_nonfinite","margin_failures","minimum_accepted_margin","routing_seconds"]}
