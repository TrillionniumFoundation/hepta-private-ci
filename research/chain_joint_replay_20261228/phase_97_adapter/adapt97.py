"""Make the private development-only adapter from pinned step83 sources and actual 97 build."""
import argparse
import hashlib
import json
from pathlib import Path

OLD = '660e56ddb933c9a30740599d86ea932d07dc6f5e'
NEW = '878b8f9bbdd03b642ff9745283126232fa83210e'
TREE = 'e8c27b7b1dc739044b3caece4ee346994e826513'
OLD_CLI = '0fa59d999a45552ea90d1131b95289ff4988496d7b25c59b03a8ae78bf6f4f74'
OLD_HELPER = '167d3af8e087f36146d98af8c76fbbc6a5267e81af4d36ec3c57edd6b63a12c5'
OLD_RELAY = '6d65f0aa2a152440b50bd359d1c7fad97d8bf71eb5e858941d847498932fcc02'
CLI = 'fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9'
HELPER = '449aeb76f5ffd9c8bff55c14ebf6d9b4cab6bc78be7ba6bf1f4b07ac31c2a748'
BUILD = '9f9f1ab2572ef9f69770b99edcb9f385ee0c112cdf0c609f795992a54d6926be'
OLD_PINS = {
    'relay83.py': OLD_RELAY,
    'verify83.py': 'afad48d0cd21e88009abd65ca476c462737bac15d3600b745d9a7cb0bbb779da',
    'exchange83.py': '699393261844463c7b60627395afc4adf67a5935b5da035b27b45a06b5d69f4e',
    'prime14.py': '8086c388a45878a23a9b1c799fc9c67622fd0240f8b66086a319a357a1eaa83d',
}

PROCESS = '''    command = args[0] if args else "bootstrap"
    save(root.parent / "process", name + ".json", dict(
        program_sha256=HELPER_PIN if program == HELPER else CLI_PIN, command=command,
        input_bytes=len(payload), input_sha256=sha(payload), output_bytes=len(proc.stdout),
        output_sha256=sha(proc.stdout), exit=proc.returncode, development="--development" in args,
        receiver_source=CHAIN, fixture_source=FIXTURE_CHAIN, production=False))'''

CHECK = r'''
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
'''


def check(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replace(text, fragment, new, count=1):
    check(text.count(fragment) == count, 'unexpected adapter source')
    return text.replace(fragment, new)


def content(inputs):
    for key, pin in OLD_PINS.items():
        check(sha(inputs[key].encode()) == pin, 'original file ' + key)
    relay = replace(inputs['relay83.py'], OLD_CLI, CLI)
    e = inputs['exchange83.py']
    v = inputs['verify83.py']
    e = replace(e, OLD_CLI, CLI)
    e = replace(e, OLD_HELPER, HELPER)
    e = replace(e, OLD_RELAY, sha(relay.encode()))
    e = replace(e, '"open83"', '"open97"')
    e = replace(e, '"relay83.py"', '"relay97.py"')
    e = replace(e, '44878360', '44897912', 2)
    e = replace(e, 'CHAIN = "' + OLD + '"', 'CHAIN = "' + NEW + '"\nFIXTURE_CHAIN = "' + OLD + '"')
    e = replace(e, 'm["chain_source"] == CHAIN', 'm["chain_source"] == FIXTURE_CHAIN')
    e = replace(e, 'x["source"] == CHAIN and', 'x["source"] == CHAIN and\n         x["fixture_source"] == FIXTURE_CHAIN and')
    e = replace(e, '    if proc.returncode:', PROCESS + '\n    if proc.returncode:')
    e = replace(e, '    s.normal.mkdir(mode=0o700)', '    s.normal.mkdir(mode=0o700)\n    (root / "process").mkdir(mode=0o700)')
    e = replace(e, '    record = dict(calibration=True',
                '    again = call(s, "packet-status", False, "after-task", 2, True, bridge._D13_EXPECT[4])\n'
                '    record = dict(after_task_sha256=sha(again), after_task_bytes=len(again), fixture_source=FIXTURE_CHAIN,\n'
                '                  calibration=True')
    v = replace(v, 'SOURCE = "' + OLD + '"', 'SOURCE = "' + NEW + '"\nFIXTURE_SOURCE = "' + OLD + '"\n'
                'PREFIX_INPUT = (53571, "3cac50459bfdc0c5684c588e71e4b83872f77cb0f949514f686f743c82c72278")\n'
                'TASK_INPUT = (57412, "53279b321e4a1db820fec95b59daaadc720f9369a1ef27aee3c6bab34d51ad21")')
    v = replace(v, '2cf04cbc100c84c59eb8c834532816dcbf116673', TREE)
    v = replace(v, OLD_CLI, CLI)
    v = replace(v, OLD_HELPER, HELPER)
    v = replace(v, '1542, "c14154e58ec4d2e398d0e78c8c3b5b5a3cce40939cb6ec7b33cb55f650d1f3f4"', '1606, "' + BUILD + '"')
    v = replace(v, 'def main():', CHECK + '\n\ndef main():')
    v = replace(v, '    prime = json.loads(read(p/"prime.json"))',
                '    need(build["fixture_source"] == FIXTURE_SOURCE and build["helper"]["sha256"] == HELPER and\n'
                '         build["features"] == ["default", "pq-native-openssl"] and build["production"] is False, "receiver")\n'
                '    direct_invocations(args.run)\n    prime = json.loads(read(p/"prime.json"))')
    v = replace(v, 'bootstrap["source"] == SOURCE and',
                'bootstrap["source"] == SOURCE and bootstrap["fixture_source"] == FIXTURE_SOURCE and\n'
                '         bootstrap["task_sha256"] == TASK_INPUT[1] and bootstrap["prefix_sha256"] == PREFIX_INPUT[1] and\n'
                '         bootstrap["manifest_sha256"] == build["manifest"]["sha256"] and')
    v = replace(v, '        need(d["calibration"] is True',
                '        need(read(q/"after-task.json", AFTER[1]) == packets[-1] and\n'
                '             (d["after_task_bytes"], d["after_task_sha256"]) == AFTER[1] and\n'
                '             (d["after_prefix_bytes"], d["after_prefix_sha256"]) == AFTER[0], "instrumented after")\n'
                '        need(d["fixture_source"] == FIXTURE_SOURCE and d["source"] == SOURCE and d["production"] is False and\n'
                '             d["calibration"] is True')
    v = replace(v, 'dict(source=SOURCE,tree=TREE,cli_sha256=CLI,relay_bindings_checked=args.linked,',
                'dict(source=SOURCE,tree=TREE,cli_sha256=CLI,fixture_source=FIXTURE_SOURCE,\n'
                '                          relay_bindings_checked=args.linked,cli_exit_zeros=13,bootstrap_exit_zero=True,after_calls=2,')
    scripts = {'relay97.py': relay, 'prime14.py': inputs['prime14.py'], 'exchange97.py': e, 'verify97.py': v}
    for name, source in scripts.items():
        compile(source, name, 'exec')
    return scripts


def main():
    import os
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    scripts = content({name: (args.previous / name).read_text() for name in OLD_PINS})
    for name, digest in [('built.json', BUILD), ('open97', HELPER), ('build/debug/trnm-pon-node', CLI)]:
        check(sha((here / name).read_bytes()) == digest, 'artifact pin ' + name)
    for name, source in scripts.items():
        p = here/name
        if not args.check:
            p.open('xb').write(source.encode())
        check(p.read_bytes() == source.encode(), 'adapter differs')
        print(name, sha(p.read_bytes()))


if __name__ == '__main__':
    main()
