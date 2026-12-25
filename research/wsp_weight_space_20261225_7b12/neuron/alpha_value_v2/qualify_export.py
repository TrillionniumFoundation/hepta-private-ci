"""Synthetic cross-part IO qualification; no actual model/world/alpha DP."""
import copy
import json
import math
import sys
import time
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c
import quantize as q


def main():
    cpu = time.process_time()
    output = Path('/tmp/wsp-alpha-export-qualification-7b12-v2');output.mkdir(exist_ok=False)
    contract = dict(source=c.pin(c.read(HERE/'quantize.py')),qualification_source=c.pin(c.read(Path(__file__))),
        synthetic_vectors=5901,new_real_model_or_world=0,new_alpha_compilations=0)
    c.save(HERE,'EXPORT_QUALIFICATION_PROTOCOL.json',contract)
    values = [F(-24),F(-1,3),F(0),F(1,3),F(1),F(1,1<<1000),F(-1,1<<1000),F(7,1<<48)]
    for x in values:assert q.interval(x)==(math.floor(x*q.SCALE),math.ceil(x*q.SCALE))
    vector = tuple(values[i%len(values)] for i in range(33))
    machine = SimpleNamespace(cache={(0,F(0),2):{0:[vector]*2948,4:[vector],5:[vector]},
        (1,F(1,100),1):{0:[vector]*2949,4:[vector],5:[vector]}},counts=defaultdict(int),checked=lambda x:x)
    def writer(name,raw,binary):
        assert binary
        c.save(output,name,raw,binary=True)
        return c.pin(raw)
    head = q.export(machine,0,writer)
    assert [x['vectors'] for x in head['parts']]==[5900,1,0]
    reader = lambda name,pin:c.read(output/name,pin)
    positive = q.verify_export(head,reader)
    negatives = []
    for label,mutation in [('missing_empty_part',lambda h:h['parts'].pop()),
        ('noncontiguous_part',lambda h:h['parts'][1].update(first_vector=1)),
        ('missing_node_group',lambda h:h['nodes'][0]['actions'].pop('4')),
        ('bool_row_count',lambda h:h['parts'][2].update(vectors=False))]:
        changed = copy.deepcopy(head);mutation(changed)
        try:q.verify_export(changed,reader)
        except (AssertionError,KeyError,ValueError):negatives.append(label)
        else:raise AssertionError('malformed export accepted: '+label)
    try:q.verify_export(head,lambda name,pin:reader(name,pin)[:-1])
    except AssertionError:negatives.append('truncated_binary')
    else:raise AssertionError('truncated binary accepted')
    result = dict(schema='hepta-alpha33-export-qualification-v2',completed=True,positive=positive,
        negatives_rejected=negatives,synthetic_vectors=5901,parts=head['parts'],counts=dict(machine.counts),
        new_real_model_calls=0,new_worlds=0,new_alpha_compilations=0,new_gradients=0,
        CPU_seconds=time.process_time()-cpu,protocol=c.pin(c.read(HERE/'EXPORT_QUALIFICATION_PROTOCOL.json')))
    c.save(HERE,'EXPORT_QUALIFICATION.json',result)
    print(json.dumps(dict(completed=True,CPU_seconds=result['CPU_seconds'],negatives=len(negatives))))


if __name__ == '__main__':main()
