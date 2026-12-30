"""Numerical and authority negatives on private in-memory copies of the six saved streams."""
from copy import deepcopy
from pathlib import Path
import json
import reader
import sensor as S
import reference as R
from calendar_form.contract import require


def cases(record):
    def swap(obj,key):
        if isinstance(obj[key],bool):
            obj[key]=not obj[key]
        elif isinstance(obj[key],list):
            obj[key][0]+=1
        else:
            obj[key]+=1
    for key in ('error','input_q24','prediction_q24','drive_q24','hidden_q12','spikes_q24',
                'abstain','selected','confidence','ood'):
        altered=deepcopy(record)
        swap(altered['window'][3],key)
        yield key,altered
    for key in ('ticks','generic_denials','external_actions','commits'):
        altered=deepcopy(record)
        swap(altered,key)
        yield key,altered
    for key,value in (('role',[]),('readouts',[]),('authority','MISMATCH')):
        altered=deepcopy(record)
        require(altered[key]!=value)
        altered[key]=value
        yield key,altered
    altered=deepcopy(record)
    altered['window'][3]['before']='mismatch'
    yield 'checkpoint',altered


if __name__=='__main__':
    packet=json.loads((S.ROOT/'WINDOW.json').read_bytes())
    require(packet['lock']==reader.lock())
    count=0
    for case in packet['cases']:
        item=case['stream']
        R.check_window(item)
        for field,negative in cases(item):
            try:
                R.check_window(negative)
            except (ValueError,AssertionError):
                count+=1
            else:
                raise AssertionError('undetected change to '+field)
        R.check_window(item)
    require(count==108)
    print('detected modified in-memory records',count,'runtime ticks',0)
