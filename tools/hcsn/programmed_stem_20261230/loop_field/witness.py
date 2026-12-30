"""Single-transition witnesses, numerical audit and solver-isolation checks."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from loop_field import Network, Interval
from loop_field.network import tape, tags, pack
from loop_field.bridge import extract


def require(ok):
    if not ok:
        raise ValueError('witness failed')


def exact_layers(block):
    return [[[(int(j),int(v)) for j,v in zip(m.indices[a:b],m.data[a:b])]
             for a,b in zip(m.indptr[:-1],m.indptr[1:])] for m in block.matrices]


def witness():
    model = Network()
    n = 3
    h = [Interval(1,3,13),Interval(0,3,16),Interval(0,1,16),Interval(0,2,10)]
    x = tape(n,h)
    block = model.block
    pulse, _, states = block.run(*pack([(n,h)]), trace=True)
    layers = exact_layers(block)
    # Pure Python, arbitrary-precision signed sums. No NumPy/SciPy evaluation here.
    state = [0]*block.state
    state[0] = 1
    state[block.index['cursor'].start] = n
    trace = []
    for event, reference in zip(x.tolist(),states):
        bank = [*state,1,*event]
        for layer in layers:
            y = [max(0,sum(bank[j]*v for j,v in row)) for row in layer]
            bank.extend(y)
        state = bank[-block.state:]
        require(state == reference[:,0].tolist())
        rec = dict(event=event)
        for key in ('offer','gain','above','next_cursor','next_pulse'):
            rec[key] = bank[block.index[key]][0]
        for key in ('write','next_score','next_left','next_ident'):
            rec[key] = bank[block.index[key]][:n+1]
        trace.append(rec)
    answer = tags(pulse)[0]
    require(answer == (2,0))
    # Change one actual CSR value, without changing any input or tape order.
    offer = block.matrices[3]
    row = block.index['offer'].start-offer.shape[1]
    col = block.index['weight'].start
    previous = int(offer[row,col])
    digest = block.info()['csr_digest']
    offer[row,col] = 1
    ablated = model.ids(n,h)
    offer[row,col] = previous
    require(ablated != answer and answer == model.ids(n,h) and digest == block.info()['csr_digest'])
    return dict(csr_digest=digest, n=n, input_edges=[vars(e) for e in h], frames=trace,
                zero_based_ids=answer, one_entry=dict(layer=4,row=row,column=col,from_value=previous,
                to_value=1, ablated_zero_based_ids=ablated, restored_digest=True),
                arbitrary_precision_register_comparisons=len(x)*block.state)


def isolated():
    def blocked(*args,**kwargs):
        raise AssertionError('host solver called')
    with patch('clock_spans.sensor.decode',blocked), patch('clock_spans.sensor.greedy',blocked):
        y = extract('calendar_query','在星期二十二点半')
        z = extract('alarm_set','March fifteenth at quarter past ten')
        t = extract('weather_query','明天七点')
        require([r['value'] for r in y] == ['星期二','十二点半'])
        require([r['value'] for r in z] == ['March fifteenth','quarter past ten'])
        require(not t)
    return dict(disabled_host_decode=True, disabled_host_greedy=True, constructed_inputs=3)


if __name__ == '__main__':
    print(json.dumps(dict(probe=witness(),isolation=isolated()),indent=1,sort_keys=True))
