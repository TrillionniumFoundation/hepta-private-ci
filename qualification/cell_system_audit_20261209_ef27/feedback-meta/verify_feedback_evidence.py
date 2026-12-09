"""Read-only algebra and receipt verifier. No source imports, fits or owner calls."""

import argparse
from fractions import Fraction
from functools import lru_cache
import hashlib
import itertools
import json
from pathlib import Path
import zipfile
import zlib

PERMS = tuple(itertools.permutations(range(5)))


def canon(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def number(value):
    exact = Fraction(value["numerator"], value["denominator"])
    if value["decimal"] != float(exact):
        raise ValueError("reported decimal differs from its exact fraction")
    return exact


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    root = args.directory
    errors, checks = [], 0

    def check(name, condition):
        nonlocal checks
        checks += 1
        if not condition:
            errors.append(name)

    def read(name):
        return json.loads((root/name).read_bytes())

    registration = read("REGISTRATION.json")
    protocol = registration["protocol"]
    result = read("RESULT.json")
    source_searches = read("SOURCE-SEARCHES.json")
    objectives = read("OBJECTIVES.json")
    native = read("NATIVE-OWNER-OPERATIONS.json")
    transfer = read("TRANSFER-PREFLIGHT.json")
    generations = read("FROZEN-GENERATIONS.json")
    development = read("DEVELOPMENT-ORIGINALS.json")
    manifest = read("ARTIFACT-MANIFEST.json")
    for row in manifest["files"]:
        path = root/row["path"]
        data = path.read_bytes()
        check("artifact:"+row["path"], len(data)==row["bytes"] and sha(data)==row["sha256"])
    check("seed_commitment", sha((root/"SEED.bin").read_bytes())==registration["seed_commitment"])
    check("protocol_hash", sha(canon(protocol))==registration["protocol_sha256"])
    for name, row in registration["source_files"].items():
        data=(root/"vendor"/name).read_bytes()
        check("source:"+name, sha(data)==row["sha256"] and hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==row["git_blob"])
    expected_counts={"physical_owner_operations":450,"outer_operator_objective_calls":14,
        "actual_source_search_invocations":53,"actual_source_search_callback_calls":371,"policy_objective_calls":420}
    for key,value in expected_counts.items():
        check("count:"+key, result["ledger"][key]==value)
    check("native_count",len(native)==450)
    check("native_journal",[json.loads(line) for line in (root/"NATIVE-OWNER-OPERATIONS.jsonl").read_bytes().splitlines()]==native)
    by_sha={}
    for i,row in enumerate(native):
        data={k:v for k,v in row.items() if k!="sha256"}
        check(f"native:{i}",row["native_call_id"]==i and row["exit"]==0 and sha(canon(data))==row["sha256"])
        check(f"native_cost:{i}",row["root_cpu_seconds"]>=0 and row["complete_reaped_child_cpu_seconds"]>=0 and row["wall_ns"]>=0)
        by_sha[row["sha256"]]=row
    check("native_unique",len(by_sha)==450)
    worlds={}
    for block in development:
        for entry in block:
            for world in entry["support"]+entry["validation"]:
                worlds[world["id"]]=world
    for entry in transfer:
        for world in entry["support"]:
            check("transfer_support_disjoint:"+world["id"],world["id"] not in worlds)
            worlds[world["id"]]=world
    check("worlds",len(worlds)==45)

    def decimal_outputs(values):
        result=[[] for _ in range(5)]
        for text in values:
            x=Fraction(text)
            floor=x.numerator//x.denominator
            ceil=-((-x.numerator)//x.denominator)
            half_up=(x+Fraction(1,2)).numerator//(x+Fraction(1,2)).denominator if x>=0 else -((-x+Fraction(1,2)).numerator//(-x+Fraction(1,2)).denominator)
            fraction=x-floor
            even=floor+(fraction>Fraction(1,2) or fraction==Fraction(1,2) and floor%2!=0)
            rounded=(ceil,floor,half_up,even,int(x))
            for out,v in zip(result,rounded,strict=True):out.append(str(v))
        return [",".join(out) for out in result]

    setup_processes=0
    for uid,world in worlds.items():
        permutation=world["owner_permutation"]
        check("permutation:"+uid,sorted(permutation)==list(range(5)))
        for phase,view in world["phases"].items():
            folder=root/"private"/uid/phase
            meta=view["metadata"]
            backend=world["family"]["backend"]
            if backend=="git":
                content=(folder/meta["name"]).read_bytes()
                outputs=[content.decode(),"blob",str(len(content)),hashlib.sha1(b"blob "+str(len(content)).encode()+b"\0"+content).hexdigest(),meta["name"]]
                setup=json.loads((folder/"setup.json").read_bytes())
                setup_processes+=len(setup)
                check("fixture_setup:"+uid+":"+phase,len(setup)==3 and all(r["exit"]==0 and r["wall_ns"]>=0 for r in setup))
            elif backend=="zip":
                with zipfile.ZipFile(folder/"fixture.zip") as archive:
                    content=archive.read(meta["name"])
                    outputs=[content.decode(),str(len(content)),f"{zlib.crc32(content)&0xffffffff:08x}","\n".join(archive.namelist()),archive.comment.decode()]
            elif backend=="decimal":
                outputs=decimal_outputs(meta["values"])
            else:
                raise ValueError("unknown backend")
            check("fixture_contract:"+uid+":"+phase,len(set(outputs))==5 and outputs==view["expected_operation_outputs"])
            for alias,operation in enumerate(permutation):
                receipt=view["receipts"][str(alias)]
                check("fixture_receipt:"+uid+":"+phase+":"+str(alias),receipt==by_sha[receipt["sha256"]] and receipt["output"]==outputs[operation])
    check("setup_process_count",setup_processes==90)

    for i,row in enumerate(objectives):
        values=[]
        replay_count=0
        for episode in row["traces"]:
            world=worlds[episode["world"]]
            paid=0
            observed=set()
            trace=episode["trace"]
            for j,action in enumerate(trace):
                final=action["operation"]=="answer"
                check(f"replay_end:{i}:{episode['world']}:{j}",final==(j==len(trace)-1))
                phase="query" if final else "support"
                alias=action["alias"]
                receipt=world["phases"][phase]["receipts"][str(alias)]
                outcome=world["phases"][phase]["expected_operation_outputs"].index(receipt["output"])
                check(f"replay_receipt:{i}:{episode['world']}:{j}",receipt["sha256"]==action["receipt_sha256"] and outcome==action["observed_operation"])
                if not final:
                    check(f"replay_unique:{i}:{episode['world']}:{j}",alias not in observed)
                    observed.add(alias)
                    paid+=world["family"]["query_cost_units"][alias]
                else:
                    value=Fraction(int(outcome==world["family"]["goal"]))-Fraction(paid,256)
                    check(f"replay_value:{i}:{episode['world']}",value==number(episode["value"]))
                    values.append(value)
            check(f"replay_budget:{i}:{episode['world']}",len(observed)<=4)
            replay_count+=len(trace)
        check(f"objective:{i}",row["id"]==i and len(values)==3 and number(row["objective"])==-sum(values,Fraction(0))/len(values) and replay_count==row["replay_lookups"])
    check("objective_rows",len(objectives)==420)

    for i,row in enumerate(source_searches):
        calls=row["calls"]
        operator=row["operator"]
        current=list(row["initial"])
        check(f"source_search_initial:{i}",len(calls)==7 and calls[0]["candidate"]==current)
        best=number(calls[0]["objective"])
        for r in range(2):
            parent=current[:]
            chosen=parent[:]
            for j in range(3):
                candidate=parent[:]
                axis=(operator[0]+r+j)%3
                inc=1+(operator[1]+j*operator[2]+r)%3
                candidate[axis]=(candidate[axis]+inc)%4
                recorded=calls[1+3*r+j]
                check(f"source_search_proposal:{i}:{r}:{j}",recorded["candidate"]==candidate)
                value=number(recorded["objective"])
                if value<best:best,chosen=value,candidate
            current=chosen
        check(f"source_search_selected:{i}",row["selected"]==current and number(row["quality"])==best)
    check("search_count",len(source_searches)==53)
    check("source_self_use",[r["selected"] for r in source_searches if r["tag"].startswith("self-application-")]==generations["generations"][1:])

    exact_profiles=0
    family_summaries=[]
    for entry in transfer:
        family=entry["family"]
        masses=family["prior_masses"]
        total=sum(masses)
        check("positive_prior:"+family["id"],len(masses)==120 and min(masses)>0 and total==600)

        @lru_cache(None)
        def bellman(state):
            selected=[i for i,p in enumerate(PERMS) if all(s<0 or p[a]==s for a,s in enumerate(state))]
            mass=sum(masses[i] for i in selected)
            target=[sum(masses[i] for i in selected if PERMS[i][a]==family["goal"]) for a in range(5)]
            best=256*max(target)
            if sum(v>=0 for v in state)<4:
                for alias in range(5):
                    if state[alias]>=0:continue
                    value=-mass*family["query_cost_units"][alias]
                    for outcome in {PERMS[i][alias] for i in selected}:
                        child=list(state);child[alias]=outcome
                        value+=bellman(tuple(child))
                    best=max(best,value)
            return best

        optimum=Fraction(bellman((-1,)*5),256*total)
        check("finite_bellman_state_count:"+family["id"],bellman.cache_info().currsize==1426)
        for name,profile in entry["profiles"].items():
            causal={}
            success_sum=cost_sum=query_sum=0
            check("profile_size:"+family["id"]+":"+name,len(profile["traces"])==120)
            for permutation,mass,trace in zip(PERMS,masses,profile["traces"],strict=True):
                state=[-1]*5
                cost=queries=0
                for j,(op,alias,outcome) in enumerate(trace):
                    check("profile_outcome",permutation[alias]==outcome and op in ("probe","answer"))
                    key=tuple(state)
                    if key in causal:check("profile_causality",causal[key]==(op,alias))
                    else:causal[key]=(op,alias)
                    check("profile_end",(op=="answer")== (j==len(trace)-1))
                    if op=="probe":
                        check("profile_no_rebuy",state[alias]<0)
                        state[alias]=outcome;cost+=family["query_cost_units"][alias];queries+=1
                    else:
                        success_sum+=mass*int(outcome==family["goal"])
                        cost_sum+=mass*cost;query_sum+=mass*queries
                check("profile_budget",queries<=4)
            utility=Fraction(256*success_sum-cost_sum,256*total)
            check("profile_fractions",number(profile["expected_utility"])==utility and number(profile["expected_success"])==Fraction(success_sum,total) and number(profile["expected_query_cost"])==Fraction(cost_sum,256*total) and number(profile["expected_paid_queries"])==Fraction(query_sum,total))
            check("profile_digest",sha(canon(profile["traces"]))==profile["trajectory_sha256"])
            check("profile_bayes_bound",utility<=optimum)
            if name=="bayes":check("bayes_exact_value",utility==optimum and profile["bellman_root_integer_value"]==bellman((-1,)*5))
            exact_profiles+=1
        for name,row in entry["comparisons"].items():
            a=entry["profiles"]["M2"];b=entry["profiles"][name]
            differences=[i for i,(x,y) in enumerate(zip(a["traces"],b["traces"],strict=True)) if x!=y]
            check("comparison:"+family["id"]+":"+name,row["differing_worlds"]==len(differences) and row["observationally_equal_on_all_120_worlds"]==(not differences) and number(row["exact_expected_utility_difference"])==number(a["expected_utility"])-number(b["expected_utility"]))
        family_summaries.append(dict(family=family["id"],M2_differing_worlds={name:row["differing_worlds"] for name,row in entry["comparisons"].items()},M2_utility=str(number(entry["profiles"]["M2"]["expected_utility"])),Bayes_utility=str(optimum)))
    effect=any(not x["comparisons"]["M0"]["observationally_equal_on_all_120_worlds"] for x in transfer)
    improvement=any(not x["comparisons"]["M1"]["observationally_equal_on_all_120_worlds"] for x in transfer)
    grid_equal=all(x["comparisons"]["ordinary_grid"]["observationally_equal_on_all_120_worlds"] for x in transfer)
    bayes_equal=all(x["comparisons"]["bayes"]["observationally_equal_on_all_120_worlds"] for x in transfer)
    fixed_equal={name:all(x["comparisons"][name]["observationally_equal_on_all_120_worlds"] for x in transfer) for name in ("zero","full","voi","bayes")}
    eligible=effect and improvement and not grid_equal and not any(fixed_equal.values())
    check("all_fixed_control_equivalences",result["gates"]["M2_equals_fixed_control_on_all_registered_worlds"]==fixed_equal)
    check("no_campaign",result["confirmation_outcomes_generated"]==result["confirmation_owner_calls"]==result["independent_science_n"]==0 and not result["automatic_confirmation_campaign"])
    check("conclusion",result["gates"]["behavior_difference_required_for_new_meta_campaign"]==eligible and result["conclusion"]==("BEHAVIOR_DIFFERS_REVIEW_COST_AND_NEW_PROTOCOL" if eligible else "CLOSE_CURRENT_META_CANDIDATE_NO_CONFIRMATION_CAMPAIGN"))
    print(json.dumps(dict(schema="hepta.feedback-budget-readonly-verification.v1",passed=not errors,checks=checks,failures=errors,
        source_imports=0,training_calls=0,native_owner_calls=0,artifact_mutations=0,
        actual_owner_operations=len(native),actual_git_fixture_setup_processes=setup_processes,
        observed_backend_and_setup_processes=len(native)+setup_processes,
        exact_algebra_profiles=exact_profiles,family_summaries=family_summaries,conclusion=result["conclusion"]),indent=2,sort_keys=True))
    return 0 if not errors else 1


if __name__=="__main__":
    raise SystemExit(main())
