"""Independent CFG diagnostics, reusing the original frozen and boundary cases."""
import hashlib
import unittest
from math import isqrt
from .build_native_q15_bucket import encode, workload
from .native_q15 import SCALE, WORD_MAX
from .native_q15_bucket import core_program as old47
from .native_q15_bucket_guard import core_program as old60
from .native_q15_bucket_cfg import FACTOR, core_program, reference
from .test_native_q15_bucket_guard import interpret as straight_interpret

S, U64 = SCALE, WORD_MAX


def interpret(program, words, trace=None):
    if len(words) != 5 or any(type(x) is not int or not 0 <= x <= U64 for x in words):
        raise ValueError("five canonical u64 ABI words required")
    function = program["functions"][0]
    blocks = {b["id"]: b for b in function["blocks"]}
    target, arguments, visited = function["entry"], list(words), set()
    while True:
        assert target not in visited
        visited.add(target)
        if trace is not None:
            trace.append(target)
        block = blocks[target]
        assert len(arguments) == len(block["params"])
        env = dict(zip((p["name"] for p in block["params"]), arguments))
        for item in block["ops"]:
            code, args = item["op"], [env[x] for x in item["args"]]
            if code == "const":
                value = item["attrs"]["value"]
            elif code == "int.add.wrap":
                value = (args[0] + args[1]) & U64
            elif code == "int.sub.wrap":
                value = (args[0] - args[1]) & U64
            elif code == "int.mul.wrap":
                value = args[0] * args[1] & U64
            elif code == "bit.and":
                value = args[0] & args[1]
            elif code == "bool.and":
                value = bool(args[0] and args[1])
            elif code == "compare.ge":
                value = args[0] >= args[1]
            elif code == "compare.gt":
                value = args[0] > args[1]
            else:
                raise AssertionError("unsupported diagnostic opcode " + code)
            env[item["out"][0]["name"]] = value
        term = block["term"]
        if term["op"] == "trap":
            assert term["code"] == "overflow"
            return {"status": "trapped"}
        if term["op"] == "ret":
            return {"status": "returned", "values": [env[x] for x in term["values"]]}
        edge = term if term["op"] == "jump" else term["then" if env[term["cond"]] else "else"]
        arguments = [env[name] for name in edge["args"]]
        target = edge["target"]


def oracle(w):
    t, K, n, A, d = w
    if not (1 <= t <= 65535 and 1 <= K <= 64 and 1 <= n <= 32767
            and A <= 2*n*S and d <= 2*S):
        return {'status': 'trapped'}
    q = 20*t*(t+1)*K
    k = next((bits for bits in (8, 16, 32) if q <= (1 << bits)), 43)
    G = max(A-n*d, 0)
    return {'status': 'returned', 'values': [int(2*G*G >= 3*k*n*S*S)]}


def boundary_cases():
    cases = set()
    pairs = ((1,1), (3,1), (1,7), (13,18), (40,2), (3916,14),
             (2675,30), (65535,64), (65535,1), (1,64))
    for t, K in pairs:
        q = 20*t*(t+1)*K
        k = next((bits for bits in (8,16,32) if q <= (1 << bits)), 43)
        for n in (1,2,3,5,6,11,12,16,17,18,47,48,96,192,258,32766,32767):
            rhs = 3*k*n*S*S//2
            g = isqrt(rhs)
            g += g*g < rhs
            for d in (0,1,S-1,S,2*S-1,2*S):
                boundary = n*d
                for A in (0,1,2*n*S-1,2*n*S,2*n*S+1,
                          boundary-1,boundary,boundary+1,
                          boundary+g-1,boundary+g,boundary+g+1):
                    if 0 <= A <= U64:
                        cases.add((t,K,n,A,d))
    
    base = [1,1,48,24*S,0]
    bad_columns = (
        (0, (0,65536,65537,1<<32,(1<<32)+1,U64)),
        (1, (0,65,127,128,257,(1<<32)+1,U64)),
        (2, (0,32768,65535,65537,1<<48,(1<<48)+1,(1<<48)+48,U64)),
        (3, (96*S+1,1<<31,(1<<32)+24*S,U64)),
        (4, (65537,131071,131072,1<<32,(1<<32)+1,U64)))
    for col, values in bad_columns:
        for value in values:
            row = base.copy()
            row[col] = value
            cases.add(tuple(row))
    for n in (1<<48,(1<<48)+1,(1<<48)+48,U64):
        for A in (0,65536,65537,24*S,U64):
            for d in (0,65536):
                cases.add((1,1,n,A,d))
    
    return cases


class ExplicitCfgTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program, cls.previous47, cls.previous60 = core_program(), old47(), old60()

    def test_identical_original_512_expected(self):
        frozen = workload()
        self.assertEqual(hashlib.sha256(encode(frozen)).hexdigest(),
                         "9b82dcc82d0f51505542f3e2797bf9c9a042ea23e5079e45e2be62c83da31c9a")
        for row in frozen["cases"]:
            words, expected = row["arguments"], row["expected"]
            self.assertEqual(interpret(self.program, words), expected)
            self.assertEqual(reference(words), expected)

    def test_original_10173_boundaries_independently(self):
        cases = boundary_cases()
        self.assertEqual(len(cases), 10173)
        counts = {"returned_0": 0, "returned_1": 0, "trapped": 0}
        for words in sorted(cases):
            expected = oracle(words)
            self.assertEqual(interpret(self.program, words), expected, words)
            self.assertEqual(straight_interpret(self.previous47, words), expected, words)
            self.assertEqual(straight_interpret(self.previous60, words), expected, words)
            label = "trapped" if expected["status"] == "trapped" else "returned_" + str(expected["values"][0])
            counts[label] += 1
        self.assertEqual(counts, {"returned_0": 5691, "returned_1": 1443, "trapped": 3039})

    def test_domain_dominates_early_return_and_masks(self):
        for words in ((0,1,1,0,65536), (1,65,1,0,65536), (1,1,(1<<48)+1,0,0),
                      (65537,1,1,0,0), (1,257,1,0,0), (1,1,65537,0,0),
                      (1,1,1,(1<<32),0), (1,1,1,0,(1<<32))):
            trace = []
            self.assertEqual(interpret(self.program, words, trace), {"status": "trapped"})
            self.assertEqual(trace, ["entry", "invalid"])
        for words in ((1,1,1,0,0), (65535,64,32767,2*32767*S,2*S)):
            trace = []
            self.assertEqual(interpret(self.program, words, trace), {"status": "returned", "values": [0]})
            self.assertEqual(trace, ["entry", "bounded", "reject"])
        for words in ((True,1,1,0,0), (1,1,1,-1,0), (1,1,1,0,1<<64), (1,)):
            with self.assertRaises(ValueError):
                interpret(self.program, words)

    def test_leaf_constants_edges_and_closed_profile(self):
        blocks = {b["id"]: b for b in self.program["functions"][0]["blocks"]}
        ops = [o for b in blocks.values() for o in b["ops"]]
        self.assertEqual((len(blocks), len(ops)), (13, 55))
        self.assertNotIn("select", {o["op"] for o in ops})
        self.assertTrue(all(".checked" not in o["op"] for o in ops))
        definitions = [p["name"] for b in blocks.values() for p in b["params"]]
        definitions += [p["name"] for o in ops for p in o["out"]]
        self.assertEqual(len(definitions), len(set(definitions)))
        for bits in (8,16,32,43):
            leaf = blocks["k"+str(bits)]
            self.assertEqual(leaf["ops"][0]["attrs"]["value"], bits * FACTOR)
            self.assertEqual(leaf["term"]["target"], "compare")
            self.assertEqual(leaf["term"]["args"],
                             [p["name"] for p in leaf["params"]] + [leaf["ops"][0]["out"][0]["name"]])
        for t, comparisons, bits in ((3,1,8),(1,7,16),(13,18,16),(40,2,32),
                                      (3916,14,32),(2675,30,43)):
            trace = []
            words = (t,comparisons,32767,2*32767*S,0)
            self.assertEqual(interpret(self.program, words, trace), oracle(words))
            self.assertIn("k"+str(bits), trace)


if __name__ == "__main__":
    unittest.main()

