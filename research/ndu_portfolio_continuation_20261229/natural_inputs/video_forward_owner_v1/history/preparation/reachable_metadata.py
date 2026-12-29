"""Integer phase/budget counts only; no model, NDU solver or media imports."""
import hashlib
import json
import os
from pathlib import Path
import resource
import time

KINDS = ("text","image","speech","video")
MAXIMUM = (32,2,2,8)
INITIALIZE = ((1048576,1,64,0),(254464,1,28,0),(655360,1,64,0),(729088,1,256,0))
READOUT = ((0,0,0,1),(58368,1,0,3136),(270336,1,0,16384),(229376,1,0,12288))
ADVANCE = ((16384,1,1,0),None,None,(182272,1,64,0))
LIMITS = dict(layers=40,total_states=4096,per_layer=128,edges=16384,actions_per_state=16)


def cumulative():
    result = []
    for kind,maximum in enumerate(MAXIMUM):
        values = [(0,0,0,0)]
        for progress in range(maximum):
            increment = INITIALIZE[kind] if progress==0 else READOUT[kind] if progress%2 else ADVANCE[kind]
            values.append(tuple(a+b for a,b in zip(values[-1],increment)))
        result.append(values)
    return result


COSTS = cumulative()


def count(budget,horizon):
    layers,edges,max_actions = [{(0,0,0,0)}],0,0
    for time_index in range(horizon):
        following = set()
        for state in layers[-1]:
            candidates = [state]
            for kind,maximum in enumerate(MAXIMUM):
                if state[kind]<maximum:
                    advanced = list(state)
                    advanced[kind] += 1
                    candidates.append(tuple(advanced))
            legal = 0
            for target in candidates:
                cost = tuple(sum(COSTS[kind][value][axis] for kind,value in enumerate(target)) for axis in range(4))
                if any(a>b for a,b in zip(cost,budget)):
                    continue
                remaining_owner = 80-1-(time_index+1)-sum(target)
                cleanup = 1+sum(value<maximum for value,maximum in zip(target,MAXIMUM))
                if remaining_owner<horizon-(time_index+1)+cleanup:
                    continue
                following.add(target)
                legal += 1
            edges += legal
            max_actions = max(max_actions,legal)
        layers.append(following)
    sizes = list(map(len,layers))
    totals = dict(layers=len(layers),total_states=sum(sizes),per_layer=max(sizes),edges=edges,
                  actions_per_state=max_actions)
    return dict(budget=list(budget),horizon=horizon,owner_operation_cap=80,counts=totals,
        layer_sizes=sizes,first_width_over_128=next((i for i,n in enumerate(sizes) if n>128),None),
        native_limit_failures={key:dict(actual=value,maximum=LIMITS[key]) for key,value in totals.items() if value>LIMITS[key]},
        video_initialize_reachable=any(state[3]>0 for layer in layers for state in layer),
        all_four_complete_at_terminal=MAXIMUM in layers[-1])


def main():
    os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:1])
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(20,20))
    began = time.perf_counter()
    full = tuple(sum(COSTS[k][-1][axis] for k in range(4)) for axis in range(4))
    scenarios = []
    for mac in (1000000,1300000,1610000):
        scenarios.append(dict(name="literal_old_budget_"+str(mac),operational_budget_changed=False,
                              result=count((mac,20,171,19536),36)))
    for horizon in (36,39):
        scenarios.append(dict(name="accounting_ceiling_only_h"+str(horizon),
            operational_budget_changed=False,not_a_run_authorization=True,
            result=count(full,horizon)))
    report = dict(schema="hepta.video-four-request-reachability-metadata.v1",source_sha256=
        hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),model_or_native_calls=0,raw_media_read=False,
        original_completion_science_modified=False,full_service_cost=list(full),full_model_actions=sum(MAXIMUM),
        terminal_included_layers_if_all_full=1+sum(MAXIMUM),native_limits=LIMITS,scenarios=scenarios,
        elapsed_seconds=time.perf_counter()-began)
    output = Path(__file__).with_name("REACHABILITY_METADATA_V1.json")
    with output.open("x") as stream:
        json.dump(report,stream,sort_keys=True,indent=2)
        stream.write("\n")
    print(json.dumps(dict(file=str(output),scenarios=[dict(name=row['name'],counts=row['result']['counts'],
        video_initialize_reachable=row['result']['video_initialize_reachable']) for row in scenarios],
        elapsed_seconds=report['elapsed_seconds'])))


if __name__=="__main__":
    main()
