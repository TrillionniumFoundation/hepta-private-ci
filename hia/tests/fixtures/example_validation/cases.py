#!/usr/bin/env python3
"""Deterministic whole-object inputs; contains no expected policy results."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import random
import sys

U64_MAX = (1 << 64) - 1


def rule(index, program="tool", *, kind="observed", always=False, accepted=()):
    return dict(
        kind=kind, id=f"rule-{index}", program=program, pattern=[], decision=index % 3,
        justification=None if index % 2 == 0 else f"justification-{index}",
        always=always, accepted=[list(item) for item in accepted], match_kind="prefix",
        payload=[f"payload-{index}", "quoted ' value"], payload_from_command=True,
        resolved=None, debug_text=f"ObservedRule({index})", panic=None,
    )


def location(index=0):
    return dict(path=f"policy-{index}.rules", start_line=index + 1, start_column=3,
                end_line=index + 3, end_column=17)


def group(indices=(), positives=(), negatives=(), at=None):
    return dict(rules=list(indices), matches=[list(item) for item in positives],
                not_matches=[list(item) for item in negatives], location=at)


def direct(label, rules=(), groups=(), starts=(0,), hosts=()):
    return dict(kind="direct", label=label, rules=list(rules), groups=list(groups),
                builder_map=[], networks=[], hosts=list(hosts), starts=list(starts))


def parse(label, bodies, queries=()):
    return dict(kind="parse", label=label,
                files=[dict(identifier=f"{label}-{index}.rules", body=body)
                       for index, body in enumerate(bodies)],
                queries=[list(command) for command in queries])


def inputs():
    yield direct("empty-retained-and-out-of-range", starts=(0, 0, 1, U64_MAX))
    for count in (1, 2, 3, 257):
        yield direct(f"empty-groups-{count}",
                     groups=[group(at=location(index)) for index in range(count)],
                     starts=(0, count, max(0, count - 1), count + 1))
    # The full owner visits every callback for one command before choosing the
    # first failing negative; misses and duplicates remain ordered.
    for rule_count in (0, 1, 2, 3, 8):
        for negative_count in (0, 1, 2, 3):
            for positive_count in (0, 1, 2, 3, 9):
                for behavior in range(5):
                    definitions = [
                        rule(index, always=behavior == 1,
                             accepted=([["tool", "ok"]] if behavior == 2 else
                                       [["tool", "n1"], ["tool", "p1"]] if behavior == 3 else []))
                        for index in range(rule_count)]
                    for index, item in enumerate(definitions):
                        if behavior == 4:
                            item.update(kind="prefix", pattern=[
                                dict(single=index % 2 == 0,
                                     alternatives=["ok"] if index % 2 == 0 else ["ok", "p1", "ok"])
                            ])
                        if behavior == 0 and index % 2:
                            item["match_kind"] = "heuristics"
                        if behavior == 3:
                            item["payload_from_command"] = index % 2 == 0
                            item["resolved"] = "/tmp/hia-example-validation/tool"
                    negatives = [["tool", f"n{index}"] for index in range(negative_count)]
                    positives = [["tool", ["miss", "ok", "p1"][index % 3]]
                                 for index in range(positive_count)]
                    yield direct(f"matrix-r{rule_count}-n{negative_count}-p{positive_count}-b{behavior}",
                                 definitions, [group(range(rule_count), positives, negatives, location(behavior))],
                                 starts=(0, 1, 0))
    strings = ["", "plain", "space value", "quote'\"\\", "a\0b", "汉字🙂",
               "\t\n\r", "/", ".", "..", "a/b", "é", "e\u0301"]
    for index, text in enumerate(strings):
        definitions = [rule(0), rule(1)]
        definitions[0]["debug_text"] = text
        definitions[1]["debug_text"] = text + ":duplicate"
        positives = [[], [text], ["tool", text], ["tool", text], ["", text]]
        yield direct(f"render-and-debug-{index}", definitions,
                     [group([0, 1, 0], positives, [[], ["unseen", text]], location(index))])
        definitions[0].update(always=True, payload=[text], payload_from_command=False,
                              justification=text, resolved="/tmp/hia-example-validation/tool")
        definitions[1].update(always=True, match_kind="heuristics", payload_from_command=False,
                              payload=[text, "second"])
        yield direct(f"negative-complete-return-{index}", definitions,
                     [group([0, 1], [["tool", "never-positive"]], [["tool", text]], location(index))])
    # Programs, duplicate references and global maps must retain ownership and
    # group isolation. A prior failure must not inspect later groups.
    for count in (2, 3, 8, 257):
        for failure_slot, failed in enumerate((0, count // 2, count - 1, None)):
            definitions = [rule(index, always=True) for index in range(count)]
            groups = [group([index], [["tool", "yes"]],
                            [["tool", "negative"]] if index == failed else [], location(index))
                      for index in range(count)]
            case = direct(f"group-isolation-{count}-{failure_slot}-{failed}", definitions, groups)
            case["builder_map"] = [dict(program="ignored-global", rules=list(range(count)))]
            case["networks"] = [dict(host=f"h{index}.test", protocol=index % 4,
                                    decision=index % 3, justification=f"network-{index}")
                                for index in range(9)]
            case["hosts"] = [dict(name="tool", paths=["/tmp/hia-example-validation/tool"])]
            yield case
    for operation in ("program", "matches", "debug", "as_any"):
        for ordinal in (1, 2, 3):
            for failing_rule in (0, 1, 2):
                definitions = [rule(index) for index in range(3)]
                definitions[failing_rule]["panic"] = dict(
                    operation=operation, ordinal=ordinal,
                    message=f"observable-{operation}-{ordinal}-{failing_rule}")
                groups = [group([0, 1, 2], [["tool", "miss"], ["tool", "miss"]],
                                [["tool", "negative"]], location(index)) for index in range(3)]
                yield direct(f"panic-{operation}-{ordinal}-{failing_rule}", definitions,
                             groups, starts=(0, 0, 1, 3))
    for host_kind in range(5):
        path = "/tmp/hia-example-validation/tool"
        definitions = [rule(0, always=True), rule(1, program=path)]
        definitions[0]["match_kind"] = "prefix" if host_kind % 2 else "heuristics"
        hosts = ([] if host_kind == 0 else
                 [dict(name="tool", paths=[] if host_kind == 1 else
                       ["/other/tool"] if host_kind == 2 else [path, path])])
        yield direct(f"host-resolution-{host_kind}", definitions,
                     [group([1, 0], [[path, "arg"], ["tool", "arg"]],
                            [["missing", "arg"]], location(host_kind))], hosts=hosts)
        yield direct(f"host-negative-first-{host_kind}", definitions,
                     [group([1, 0], [["tool", "unused"]], [[path, "arg"]], location(host_kind))],
                     hosts=hosts)
    # These are actual allocated objects, separate from u64 scalar wire tests.
    huge = "x" * 4097
    for role in ("positive", "negative", "rules", "tokens"):
        definitions = [rule(0)]
        if role == "positive":
            positives, negatives = [["tool", huge] for _ in range(257)], []
        elif role == "negative":
            positives, negatives = [], [["tool", huge] for _ in range(257)]
        elif role == "rules":
            definitions = [rule(index) for index in range(1025)]
            positives, negatives = [["tool", "miss"]], []
        else:
            positives, negatives = [["tool", *([huge] * 257)]], []
        yield direct(f"actual-unbounded-{role}", definitions,
                     [group(range(len(definitions)), positives, negatives, location())])
    # Real public parser sequences retain partial mutations after errors, and
    # only newly appended groups are validated by a later parse call.
    sources = [
        'prefix_rule(pattern=["tool"], match=["tool"], not_match=["other"])\n',
        'prefix_rule(pattern=["tool"], match=["wrong"])\n',
        'prefix_rule(pattern=["tool"], not_match=["tool"], match=["wrong"])\n',
        'prefix_rule(pattern=["tool"], match=["wrong"])\nfail("later-evaluation-failure")\n',
        'prefix_rule(pattern=["later"], match=["later"])\n',
        'prefix_rule(pattern=[["a","b"],["x","y"]], match=[["a","x"],["b","y"]])\n',
        'prefix_rule(pattern=["tool"], match=[["tool","a\\x00b"]])\n',
        'prefix_rule(pattern=["tool"], match=[])\n',
        'prefix_rule(pattern=["tool"], match=["unterminated\'"])\n',
        'prefix_rule(pattern=["tool"], not_match=[[]])\n',
        'prefix_rule(pattern=[], match=["tool"])\n',
        'prefix_rule(pattern=["tool"], decision="invalid", match=[17])\n',
        'prefix_rule(pattern=["tool"], justification=" ", match=["tool"])\n',
        'network_rule(host="Example.Test.", protocol="https", decision="allow")\n',
        'network_rule(host="wrong/path", protocol="https", decision="allow")\n',
        'host_executable(name="tool", paths=["/tmp/hia-example-validation/tool"])\n',
        'prefix_rule(pattern=["tool"], match=[["/tmp/hia-example-validation/tool"]])\n'
        'host_executable(name="tool", paths=["/tmp/hia-example-validation/tool"])\n',
        'prefix_rule(pattern=["tool"], match=["tool"])\n'
        'host_executable(name="tool", paths=["/other/tool"])\n',
        'prefix_rule(pattern=["tool"], match=["tool"])\nnot_defined()\n',
        'prefix_rule(pattern=["tool"], match=["tool"])\n(',
    ]
    queries = [["tool"], ["later"], ["a", "x"], ["/tmp/hia-example-validation/tool"],
               ["other"], []]
    for first in range(len(sources)):
        yield parse(f"public-one-{first}", [sources[first]], queries)
        for second in (0, 1, 4, 13, 15):
            yield parse(f"public-two-{first}-{second}", [sources[first], sources[second]], queries)
    yield parse("public-many-groups", [
        "\n".join(f'prefix_rule(pattern=["p{index}"], match=["p{index}"])'
                  for index in range(257))], [["p0"], ["p128"], ["p256"]])
    long_token = "z" * 4097
    huge_matches = ",".join(json.dumps(["unmatched", long_token]) for _ in range(257))
    yield parse("public-over-one-mib", [
        'prefix_rule(pattern=["tool"], match=[' + huge_matches + '])\n',
        'prefix_rule(pattern=["later"], match=["later"])\n'], [["later"], ["tool"]])
    # Deterministic irregular sharing and ordering, with no expected evaluator.
    generator = random.Random(0x45585631)
    for index in range(512):
        count = generator.randrange(0, 8)
        definitions = [rule(number, program=generator.choice(["tool", "other", "", "/tmp/tool"]),
                            always=bool(generator.randrange(2)),
                            accepted=[["tool", "ok"], ["other", "x"]])
                       for number in range(count)]
        for definition in definitions:
            definition["match_kind"] = generator.choice(["none", "prefix", "heuristics"])
            definition["payload_from_command"] = bool(generator.randrange(2))
            definition["payload"] = [generator.choice(strings) for _ in range(generator.randrange(4))]
        groups = []
        for group_index in range(generator.randrange(0, 6)):
            indices = [generator.randrange(count) for _ in range(generator.randrange(0, 9))] if count else []
            commands = lambda: [[generator.choice(["tool", "other", "", "/tmp/tool"]),
                                 generator.choice(strings)] for _ in range(generator.randrange(0, 7))]
            groups.append(group(indices, commands(), commands(),
                                location(group_index) if generator.randrange(2) else None))
        case = direct(f"seeded-real-object-{index}", definitions, groups,
                      starts=(generator.randrange(len(groups) + 1), 0))
        case["builder_map"] = [dict(program="retained", rules=list(range(count)))]
        yield case


def write(path):
    path = Path(path)
    labels = set()
    rows = []
    with path.open("xb") as stream:
        for case in inputs():
            assert case["label"] not in labels
            labels.add(case["label"])
            data = (json.dumps(case, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
            stream.write(data)
            rows.append(dict(label=case["label"], kind=case["kind"], bytes=len(data),
                             sha256=hashlib.sha256(data).hexdigest()))
    body = path.read_bytes()
    return dict(schema="codex.hia.execpolicy-example-validation-inputs.v1",
                cases=len(rows), bytes=len(body), sha256=hashlib.sha256(body).hexdigest(),
                largest_case_bytes=max(row["bytes"] for row in rows),
                expected_results_embedded=False, rows=rows)


if __name__ == "__main__":
    assert len(sys.argv) == 3, "requires fresh input and manifest paths"
    manifest = write(sys.argv[1])
    with Path(sys.argv[2]).open("x") as stream:
        json.dump(manifest, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(json.dumps({key: value for key, value in manifest.items() if key != "rows"}))
