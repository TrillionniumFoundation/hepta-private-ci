"""From decoded rows to all 385 draft transitions, without invoking the reference in the physical path."""
from pathlib import Path
import sys,json,hashlib
from unittest.mock import patch
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import hia_child as h,scope_role as s,booking_events as ev


def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def route(table):
    h.need(table.shape==(1017,955),"layout")
    scope=table[:66,899:]
    mask=s.extract(scope.tolist())
    booking=ev.validate(table[66:83,:15].tolist())
    draft=h.extract(table[:,15:],"draft")
    return mask,booking,draft


def replay(encoded,full=True):
    mask,w,draft=route(encoded)
    queries=h.frozen("turn_service_topics.json")
    archive=h.frozen("turn_service_predictions.json")
    reference=archive["predictions"]["selected"]
    traces=[]
    outputs=[]
    # Replace the underlying implementation, not the final state. Every subsequent
    # event and every return value therefore depends on the decoded transition.
    def physical(state,event,minute=None):
        return h.draft_step(draft,state,event,minute)
    for (history,text),prior in zip(queries,reference,strict=True):
        stream=[]
        with patch.object(s.draft,"step",physical):
            value=s.run(history,text,mask=mask,mode="python",trace=stream)
        if full:
            control=[]
            expected=s.run(history,text,mask=mask,mode="vm",trace=control)
            h.need(value==prior==expected and stream==control,"physical trajectory mismatch")
        traces.append(stream)
        outputs.append(value)
    marks=sum(x["commit"] for x in outputs)
    events=sum(map(len,traces))
    if full:
        h.need(mask==261500 and events==archive["primary_transitions"]==385 and marks==9,"fixed support")
    # The two-language route uses physical field coefficients for event activations.
    # No venue name, slot or consent labels enter this isolated test.
    cues=["Please confirm the restaurant table for ten people.",
          "Can you book two rooms at this hotel?",
          "请确认酒店房间信息。","餐厅能预订两人座吗？"]
    scores=[ev.classify(c,w) for c in cues]
    for row,what in zip(scores,["restaurant","hotel","hotel","restaurant"],strict=True):
        h.need(ev.domain(tuple(row[k] for k in ("restaurant","hotel","external")))==what,"event readout")
    return dict(inputs=len(queries),transitions=events,proposals=marks,events=digest(traces),
                predictions=digest(outputs),different=sum(a!=b for a,b in zip(outputs,reference,strict=True)),
                booking_events=digest(scores),scope=mask,device_actions=0)
