"""Finite durable-event partial order for the unchanged one-event protocol."""
import json

# A = ordinary assigned intent, G = charged grant, E = numerical evaluation,
# P = numerical publication, T = typed result and ordinary settlement,
# N = sparse Neuron checkpoint. A suffix D means primary, W means witness.
# O is an observed downstream proposal. R is independent locked readback.
CELL=['A','GD','GW','E','PD','PW','R','T','O']
BARRIER={'A','GD','GW','PD','PW','T','ND','NW'}

def check(arm):
    order=CELL[:-1]+(['ND','NW'] if arm=='neuron' else [])+['O']
    required=list(zip(order,order[1:]))
    def valid(p):
        pos={v:i for i,v in enumerate(p)}
        return [f'{a}<{b}' for a,b in required if pos[a]>=pos[b]]
    assert not valid(order)
    # The chain is a total order. Swapping any adjacent pair violates that
    # edge only, so every displayed prerequisite is independent in this model.
    witnesses={}
    for i,(a,b) in enumerate(required):
        wrong=order[:];wrong[i],wrong[i+1]=wrong[i+1],wrong[i]
        edge=f'{a}<{b}'
        assert valid(wrong)==[edge]
        witnesses[edge]=wrong[:i+1]
    histories=[]
    for n in range(len(order)+1):
        prefix=order[:n]
        durable=[v for v in prefix if v in BARRIER]
        disposition=('unassigned' if 'A' not in prefix else
             'intent_held' if 'GD' not in prefix else
             'unpaired_primary' if 'GW' not in prefix else
             'unknown_permit' if 'PD' not in prefix else
             'unpaired_primary' if 'PW' not in prefix else
             'recover_verified_result' if 'T' not in prefix else
             'unpaired_neuron_checkpoint' if 'ND' in prefix and 'NW' not in prefix else
             'neuron_pending' if arm=='neuron' and 'NW' not in prefix else 'accounted')
        histories.append(dict(cut=n,durable=durable,calls=int('E' in prefix),state=disposition))
    left=histories[order.index('E')];right=histories[order.index('E')+1]
    assert left['durable']==right['durable'] and left['calls']!=right['calls']
    # Distinct barriers of one request cannot share a wave when every next
    # record needs the verified predecessor first. Independent requests can.
    depth=sum(v in BARRIER for v in order)
    assert depth==(6 if arm=='cell' else 8)
    return dict(order=order,sync_depth=depth,edge_cuts=witnesses,complete_barrier_prefixes=histories,
                same_evidence_different_calls=[left,right])

if __name__=='__main__':
    print(json.dumps({a:check(a) for a in ('cell','neuron')},sort_keys=True,indent=2))
