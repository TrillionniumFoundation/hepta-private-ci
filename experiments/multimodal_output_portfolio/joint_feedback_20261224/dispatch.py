"""Only non-motion substitutions after a valid paid measurement. All inputs uint32."""
import json

Q=1<<24
RETRY=8
REJECT=9


def dispatch(state,mask,end,draw):
    if not (1536<=state<=1792 and 0<=mask<8 and 0<=end<=Q and 0<=draw<Q):
        return REJECT
    return mask if draw<end else RETRY


def workload():
    cases=[]
    for state in (0,768,1280,1535,1536,1792,1793,2**32-1):
        for mask in (0,7,8,15):
            for end in (0,1,Q,Q+1):
                for draw in (0,1,Q-1,Q):
                    x=[state,mask,end,draw]
                    cases.append(dict(function="dispatch",arguments=x,
                                      expected=dict(status="returned",values=[dispatch(*x)])))
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,cases=cases)


if __name__=="__main__":
    print(json.dumps(workload(),separators=(",",":")))
