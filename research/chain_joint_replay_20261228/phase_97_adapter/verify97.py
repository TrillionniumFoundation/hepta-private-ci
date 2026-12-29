"""Reconcile public fixture/readback bytes only. No CLI/test launch or SQLite access."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

SOURCE = "878b8f9bbdd03b642ff9745283126232fa83210e"
FIXTURE_SOURCE = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
PREFIX_INPUT = (53571, "3cac50459bfdc0c5684c588e71e4b83872f77cb0f949514f686f743c82c72278")
TASK_INPUT = (57412, "53279b321e4a1db820fec95b59daaadc720f9369a1ef27aee3c6bab34d51ad21")
TREE = "e8c27b7b1dc739044b3caece4ee346994e826513"
CLI = "fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9"
HELPER = "449aeb76f5ffd9c8bff55c14ebf6d9b4cab6bc78be7ba6bf1f4b07ac31c2a748"
REF = "38afba218685f3641feb64c8e50e1819876de1a1971134993514fa2991189422"
COLD = "b2822a442f6eb705c444cd959d939933687f2f6c8e4d237f29a653742ac6f8f6"
PRE = "a5322b71679bfde94cd6dad0433904db17e2ef832376a4857137a6abcbc11c20"
TASK = "1db59e0f4ad4cebbbad427ddad9474b840a112b227d0bc2bb13b041c8dddd1ef"
PREFIX = "55e1f64086744d99f84ef09df32636dec70331639d81d05d31662d0ee0677631"
INITIAL = [
    (1663, "c1ff5f91559c2754cff4d56fb362eacd4de546db8d476d6c96a130f461ac0b50"),
    (1719, "137327ac1e9dcef5749dad427fb91d748c6f5b9061f55225a20741beb4a6329b"),
    (1904, "82389336191a3304fb31a0696588ee0d160da68dbacfdc585c7d72a3a3f504d7"),
    (1663, PRE),
]
OUTPUTS = [(1663, PRE), (1719, "803d319037077f9cd420313a592fdaaee4715410441bfaa7ca0390bebdfa05c2")] + [(1904, COLD)]*5
AFTER = [(1904, "f418e68e847e0723e677e6c19c30e101ec766ac426b1f2812668d6cf12db329e"), (1904, COLD)]


def need(b, msg):
    if not b:
        raise ValueError(msg)


def sha(b):
    return sha256(b).hexdigest()


def read(path, pair=None):
    b = path.read_bytes()
    if pair:
        need((len(b), sha(b)) == pair, path.name)
    return b


def action(i):
    return "submit" if i == 1 else "packet-status"


def rows(pins):
    return [dict(index=i, action=action(i), bytes=n, sha256=h) for i,(n,h) in enumerate(pins)]



def direct_invocations(root):
    p, q, d = root / "prime", root / "normal", root / "process"
    targets = [("bootstrap", "bootstrap", p, (0, sha(b"")))]
    for i in range(4):
        targets.append(("init-" + str(i), action(i), p, PREFIX_INPUT if i != 3 else TASK_INPUT))
    for i in range(7):
        targets.append(("task-" + str(i), action(i), q, TASK_INPUT))
    targets.extend([("after-prefix", "packet-status", q, PREFIX_INPUT),
                    ("after-task", "packet-status", q, TASK_INPUT)])
    need({child.name for child in d.iterdir()} == {n + ".json" for n, *_ in targets},
         "exact helper and CLI command inventory")
    for name, cmd, place, incoming in targets:
        result = read(place / (name + ".json"))
        wanted = dict(command=cmd, program_sha256=HELPER if cmd == "bootstrap" else CLI,
                      input_bytes=incoming[0], input_sha256=incoming[1],
                      output_bytes=len(result), output_sha256=sha(result),
                      exit=0, development=cmd != "bootstrap", receiver_source=SOURCE,
                      fixture_source=FIXTURE_SOURCE, production=False)
        recorded = read(d / (name + ".json"))
        need(recorded == (json.dumps(wanted, indent=2, sort_keys=True) + "\n").encode(), "process receipt")
    need(not any(next(folder.glob("*.failure.json"), None) for folder in (p, q)), "no CLI failure")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path, help="Directory containing prime/ and normal/")
    parser.add_argument("--linked", action="store_true", help="Require the 7-step relay and post-test cold reads")
    root = Path(__file__).resolve().parent
    args = parser.parse_args()
    build = json.loads(read(root / "built.json", (1606, "9f9f1ab2572ef9f69770b99edcb9f385ee0c112cdf0c609f795992a54d6926be")))
    need((build["source"], build["tree"], build["cli"]["sha256"]) == (SOURCE, TREE, CLI), "source")
    p, q = args.run / "prime", args.run / "normal"
    need(build["fixture_source"] == FIXTURE_SOURCE and build["helper"]["sha256"] == HELPER and
         build["features"] == ["default", "pq-native-openssl"] and build["production"] is False, "receiver")
    direct_invocations(args.run)
    prime = json.loads(read(p/"prime.json"))
    bootstrap = json.loads(read(p/"bootstrap.json"))
    need(prime["bootstrap"] == bootstrap and bootstrap["receiver_height"] == 0 and
         bootstrap["decoded_prefix_height"] == 1 and bootstrap["admissions_by_helper"] == 0 and
         bootstrap["source"] == SOURCE and bootstrap["fixture_source"] == FIXTURE_SOURCE and
         bootstrap["task_sha256"] == TASK_INPUT[1] and bootstrap["prefix_sha256"] == PREFIX_INPUT[1] and
         bootstrap["manifest_sha256"] == build["manifest"]["sha256"] and bootstrap["task_block"] == TASK and
         bootstrap["prefix_block"] == PREFIX and bootstrap["production"] is False, "genesis")
    need(prime["cli_sha256"] == CLI and prime["helper_binary_sha256"] == HELPER and
         prime["target_owner_copied"] is False and prime["production"] is False and
         (prime["prefix_submits"], prime["task_submits"]) == (1,0) and
         prime["outputs"] == rows(INITIAL), "prime")
    for i, pair in enumerate(INITIAL):
        read(p/f"init-{i}.json", pair)
    packets = [read(q/f"task-{i}.json", pair) for i,pair in enumerate(OUTPUTS)]
    need(packets[0] == read(p/"init-3.json") and len(set(packets[2:])) == 1, "same task")
    pre = json.loads(packets[0])["result"]
    state = json.loads(packets[1])["result"]["state"]
    result = json.loads(packets[-1])["result"]
    need(pre["active_tip"] == PREFIX and pre["active_tip_height"] == 1 and pre["stored_exact"] is False and
         state["height"] == 2 and state["tip"] == TASK and result["active_tip"] == result["block"] == TASK and
         result["active_depth"] == 0 and result["stored_exact"] is True and result["active_chain_member"] is True, "height")
    need(all(result[k] is False for k in ("confirmation_authority","execution_authority","finality_authority",
                                         "global_absence_authority","production_activation")), "authority")
    f = json.loads(read(q/"after-prefix.json", AFTER[0]))["result"]
    need(f["block"] == PREFIX and f["active_depth"] == 1 and f["active_tip"] == TASK, "prefix")
    if args.linked:
        report = json.loads(read(q/"report.json"))
        need(report["production"] is False and report["submit_calls"] == 1 and report["outputs"] == rows(OUTPUTS)
             and report["reference_sha256"] == REF, "linked outputs")
        tag = report["session_tag"].encode()
        need(bool(re.fullmatch(b"[0-9a-f]{64}", tag)), "public test correlation")
        def marker(label, data):
            return sha(label+b"\0"+tag+data).encode()
        early = marker(b"B04_NEXT",packets[3])
        renewal = marker(b"B04_RESUME",early+b"3"+packets[5])
        last = marker(b"B04_FINISH",renewal+packets[6])
        need([report[k].encode() for k in ("next_binding","resume_binding","response_binding")] == [early,renewal,last],
             "stage bindings")
        need(read(q/"after-task.json", AFTER[1]) == packets[-1], "cold reread")
        need(json.loads(read(q/"after.json")) == [dict(name=n, bytes=p[0], sha256=p[1], active_depth=depth)
             for n,p,depth in zip(("prefix","task"), AFTER,(1,0),strict=True)], "post-run report")
    else:
        d = json.loads(read(q/"calibration.json"))
        need(read(q/"after-task.json", AFTER[1]) == packets[-1] and
             (d["after_task_bytes"], d["after_task_sha256"]) == AFTER[1] and
             (d["after_prefix_bytes"], d["after_prefix_sha256"]) == AFTER[0], "instrumented after")
        need(d["fixture_source"] == FIXTURE_SOURCE and d["source"] == SOURCE and d["production"] is False and
             d["calibration"] is True and d["hepta_test"] is False and d["deliveries"] == 0 and
             d["cli_sha256"] == CLI and d["outputs"] == [dict(action=action(i), bytes=n, sha256=h)
             for i,(n,h) in enumerate(OUTPUTS)],"CLI only")
    print(json.dumps(dict(source=SOURCE,tree=TREE,cli_sha256=CLI,fixture_source=FIXTURE_SOURCE,
                          relay_bindings_checked=args.linked,cli_exit_zeros=13,bootstrap_exit_zero=True,after_calls=2,
                          prime_calls=4,task_calls=7,prefix_submits=1,task_submits=1,
                          cold_output_repeats=5,prefix_depth=1,task_depth=0,
                          hepta_exit_verified=False,external_adoption=False,production=False),
                     sort_keys=True,indent=2))


if __name__=="__main__":
    main()
