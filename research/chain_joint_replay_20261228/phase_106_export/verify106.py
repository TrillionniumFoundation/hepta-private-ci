"""Reconcile public fixture/readback bytes only. No CLI/test launch or SQLite access."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

SOURCE = "878b8f9bbdd03b642ff9745283126232fa83210e"
FIXTURE_SOURCE = "878b8f9bbdd03b642ff9745283126232fa83210e"
PREFIX_INPUT = (53571, "fb613277d304025d64b04ddc22977c43b75e980fc00a63955d7c84f76c5f112b")
TASK_INPUT = (57412, "971ac11074a13fd95476adec932807a7eebf488071775b6c1e479dacccdfb993")
TREE = "e8c27b7b1dc739044b3caece4ee346994e826513"
CLI = "fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9"
HELPER = "ce568c4523acab53b4233253a4af01a9b92280ee7d0e40e303b57bfb676c9950"
REF = "1fc7af8ec38b8b701660e010ca139e39920859d2f0562071f3f0221b2cb0c45f"
COLD = "fe69ea751f3c68b37bcadf5ac893facac0386967d767eca0a456a6b4e590f6c8"
PRE = "bc014b83e21284bf3175e0d19855494be17dd70eaa5a5ceffee2b9527e798634"
TASK = "40ad963127e512303afb7dcbdf2b1f33cf4fa20ad86c3d25e54d3029c187c767"
PREFIX = "7ea84b134eec264cf23582f3f9ef5c4c235ea456322af90a2b82a4a108eaed46"
INITIAL = [
    (1663, "049976550de0a13fedf791c85bab0e27423153b8c2a10f287a476de575392e87"),
    (1719, "740f6549159f2ca51a3c53b0a57c098f9d3724f8683d6ee60d06818d2aca7e0b"),
    (1904, "f8889d9dc79392b4a64044eb641018b551533b7b669b39026a72db49025e7f51"),
    (1663, PRE),
]
OUTPUTS = [(1663, PRE), (1719, "13187e4e27d68bdb3b683dd85a5d0825fa48328cf1f2d80f44bdd9c83ae6d661")] + [(1904, COLD)]*5
AFTER = [(1904, "b450b7b08b5c38fe922dc3aa1312342907d586b6870b6871769a8a593187abd8"), (1904, COLD)]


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
    build = json.loads(read(root / "built.json", (1606, "1d6e3bff19db3d1c985245696257134fa14d5da9342a429a4b14520a5f68fa02")))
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
