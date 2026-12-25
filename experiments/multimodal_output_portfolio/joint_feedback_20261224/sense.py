"""One gated measurement, before and after actual delivery. All arguments are uint32."""
import json

REJECT=2048
DEN=256
PENDING=512
MUTE=1024
SEND=1536
ABSENT=4


def sense(state,fee,action,bin):
    if not (0<=fee<=DEN and action in (0,1)):
        return REJECT
    if 0<=state<=DEN and bin==ABSENT:
        if action:
            return PENDING+state-fee if state>=fee else REJECT
        return MUTE+state
    if PENDING<=state<=PENDING+DEN and 0<=bin<4 and not fee:
        return (SEND if action else MUTE)+state-PENDING
    return REJECT


def workload():
    cases=[]
    for state in (0,1,255,256,257,511,512,768,769,1024,1536,1792,2048,2**32-1):
        for fee in (0,1,256,257):
            for action in (0,1,2):
                for signal in (0,3,4):
                    x=[state,fee,action,signal]
                    cases.append(dict(function="sense",arguments=x,expected=dict(status="returned",values=[sense(*x)])))
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,cases=cases)


if __name__=="__main__":
    print(json.dumps(workload(),separators=(",",":")))
