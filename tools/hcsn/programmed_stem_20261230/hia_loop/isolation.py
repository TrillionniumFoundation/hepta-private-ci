"""Confirm source identity, native call counts and readout isolation."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from hia_loop import bridge
from hia_loop.native_loop import PINS,require,check_pins


def unavailable(*args,**kwargs):
    raise RuntimeError('external decoder was called')


def run():
    receipt = check_pins()
    kernel = bridge.default()
    from hia_feedback import native
    from loop_action.model import candidates
    keys = ('backend','canonical_core_sha256','elf_sha256','claims','adopted')
    info = {k:{field:receipt[k][field] for field in keys} for k in native.PINS}
    samples = [
        ('calendar_set','介于05:09和15:31之间',['05:09和15:31']),
        ('calendar_set','分别05:09和15:31提醒',['05:09','15:31']),
        ('calendar_query','between 05:09 and 15:31',['05:09 and 15:31']),
        ('calendar_query','both at 05:09 and 15:31',['05:09','15:31']),
        ('alarm_query','一个周三',['周三']),
        ('unknown','08:15',[]),('alarm_query','a'*1025,[]),('alarm_set',None,[])]
    t = a = 0
    with patch('loop_field.block.Block.run',unavailable),patch('clock_spans.sensor.decode',unavailable),\
            patch('clock_spans.sensor.greedy',unavailable),patch('loop_action.model.default',unavailable):
        for task,text,boundaries in samples:
            n,h,pos = candidates(task,text)
            actual = bridge.extract(task,text)
            require([item['value'] for item in actual]==boundaries,'bridge')
            for item in actual:
                require(set(item)=={'start','end','slot','weight','value'}
                        and text[item['start']:item['end']]==item['value'],'fields or offsets')
            t += 2*n+len(h)
            a += (n+1)*(2*n+len(h))
    require(kernel.ops.calls=={'gate':9*a+5*t,'mass':11*a+8*t},'native counters')
    return dict(decoder_disabled=['matrix','old_dp','greedy','loop_action_default'],
                operator_pins=PINS,receipts=info,totals=dict(ticks=t,examples=len(samples),**kernel.ops.calls))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
