"""Construct a source-only candidate; this script never imports or runs Hepta."""
from pathlib import Path
import difflib
import hashlib
import json
import re

ROOT = Path(__file__).parent
BASE = ROOT.parent / "integer_mass_bellman_native_20261231/integer_mass_bellman.hepta"
BASE_SHA = "50ed655ca6abc5a821bc1ac5014cb98d654600b37f5d007f66d156e384e24390"
DEST = ROOT / "generated"

ZERO = '''fn im_zero(v100:mutbuf,v101:usize,v102:usize) -> (u32) effects(write,trap) entry(entry)
block entry(v100:mutbuf,v101:usize,v102:usize)
  v103:usize = const() {"value":0}
  v104:bool = compare.eq(v102,v103)
  branch v104 fast_done() extent(v100,v101,v102)
block extent(v105:mutbuf,v106:usize,v107:usize)
  v108:usize = buffer.len(v105)
  v109:bool = compare.le(v106,v108)
  branch v109 range(v105,v106,v107,v108) scalar_entry(v105,v106,v107)
block range(v110:mutbuf,v111:usize,v112:usize,v113:usize)
  v114:usize = int.sub.checked(v113,v111)
  v115:usize = const() {"value":4}
  v116:usize = int.div.checked(v114,v115)
  v117:bool = compare.le(v112,v116)
  branch v117 fill(v110,v111,v112) scalar_entry(v110,v111,v112)
block fill(v118:mutbuf,v119:usize,v120:usize)
  v121:usize = const() {"value":4}
  v122:usize = int.mul.checked(v120,v121)
  v123:u8 = const() {"value":0}
  _ = buffer.fill_range(v118,v119,v122,v123)
  jump fast_done()
block fast_done()
  v124:u32 = const() {"value":0}
  ret(v124)
'''

COPY = '''fn im_copy(v100:mutbuf,v101:usize,v102:usize,v103:usize) -> (u32) effects(read,write,trap) entry(entry)
block entry(v100:mutbuf,v101:usize,v102:usize,v103:usize)
  v104:usize = const() {"value":0}
  v105:bool = compare.eq(v103,v104)
  branch v105 fast_done() extent(v100,v101,v102,v103)
block extent(v106:mutbuf,v107:usize,v108:usize,v109:usize)
  v110:usize = buffer.len(v106)
  v111:bool = compare.le(v107,v110)
  v112:bool = compare.le(v108,v110)
  v113:bool = bool.and(v111,v112)
  branch v113 range(v106,v107,v108,v109,v110) scalar_entry(v106,v107,v108,v109)
block range(v114:mutbuf,v115:usize,v116:usize,v117:usize,v118:usize)
  v119:usize = int.sub.checked(v118,v115)
  v120:usize = int.sub.checked(v118,v116)
  v121:usize = const() {"value":4}
  v122:usize = int.div.checked(v119,v121)
  v123:usize = int.div.checked(v120,v121)
  v124:bool = compare.le(v117,v122)
  v125:bool = compare.le(v117,v123)
  v126:bool = bool.and(v124,v125)
  branch v126 direction(v114,v115,v116,v117) scalar_entry(v114,v115,v116,v117)
block direction(v127:mutbuf,v128:usize,v129:usize,v130:usize)
  v131:usize = const() {"value":4}
  v132:usize = int.mul.checked(v130,v131)
  v133:bool = compare.le(v128,v129)
  branch v133 move(v127,v128,v129,v132) overlap(v127,v128,v129,v130,v132)
block overlap(v134:mutbuf,v135:usize,v136:usize,v137:usize,v138:usize)
  v139:usize = int.sub.checked(v135,v136)
  v140:bool = compare.ge(v139,v138)
  branch v140 move(v134,v135,v136,v138) scalar_entry(v134,v135,v136,v137)
block move(v141:mutbuf,v142:usize,v143:usize,v144:usize)
  _ = buffer.move_within(v141,v142,v143,v144)
  jump fast_done()
block fast_done()
  v145:u32 = const() {"value":0}
  ret(v145)
'''

PRODUCT_TAIL = '''block copy_dispatch(v200:mutbuf,v201:usize,v202:usize)
  v203:usize = buffer.len(v200)
  v204:usize = const() {"value":106136}
  v205:bool = compare.ge(v203,v204)
  v206:bool = compare.le(v201,v203)
  v207:bool = bool.and(v205,v206)
  branch v207 copy_range(v200,v201,v202,v203) copy(v200,v201,v202)
block copy_range(v208:mutbuf,v209:usize,v210:usize,v211:usize)
  v212:usize = int.sub.checked(v211,v209)
  v213:usize = const() {"value":704}
  v214:bool = compare.ge(v212,v213)
  branch v214 copy_alias(v208,v209,v210) copy(v208,v209,v210)
block copy_alias(v215:mutbuf,v216:usize,v217:usize)
  v218:usize = const() {"value":704}
  v219:usize = int.add.checked(v216,v218)
  v220:usize = const() {"value":104728}
  v221:usize = const() {"value":106136}
  v222:bool = compare.le(v219,v220)
  v223:bool = compare.ge(v216,v221)
  v224:bool = bool.or(v222,v223)
  v225:usize = const() {"value":1484}
  v226:usize = const() {"value":1488}
  v227:bool = compare.le(v219,v225)
  v228:bool = compare.ge(v216,v226)
  v229:bool = bool.or(v227,v228)
  v230:bool = bool.and(v224,v229)
  branch v230 copy_bulk(v215,v216) copy(v215,v216,v217)
block copy_bulk(v231:mutbuf,v232:usize)
  v233:usize = const() {"value":104728}
  v234:usize = const() {"value":704}
  _ = buffer.move_within(v231,v232,v233,v234)
  v235:usize = const() {"value":1484}
  v236:u32 = call(v231,v235) {"function":"load32rw"}
  v237:usize = const() {"value":0}
  jump high_loop(v231,v237,v236)
block high_loop(v238:mutbuf,v239:usize,v240:u32)
  v241:usize = const() {"value":176}
  v242:bool = compare.lt(v239,v241)
  branch v242 high_item(v238,v239,v240) high_done(v238,v240)
block high_item(v243:mutbuf,v244:usize,v245:u32)
  v246:usize = const() {"value":4}
  v247:usize = int.mul.checked(v244,v246)
  v248:usize = const() {"value":105432}
  v249:usize = int.add.checked(v248,v247)
  v250:u32 = call(v243,v249) {"function":"load32rw"}
  v251:u32 = bit.or(v245,v250)
  v252:usize = const() {"value":1}
  v253:usize = int.add.checked(v244,v252)
  jump high_loop(v243,v253,v251)
block high_done(v254:mutbuf,v255:u32)
  v256:usize = const() {"value":1484}
  v257:u32 = call(v254,v256,v255) {"function":"store32"}
  v258:u32 = const() {"value":0}
  ret(v258)
'''

def replace_function(text, name, transform):
    pattern = r"(?m)^fn " + re.escape(name) + r"\(.*?^end\n"
    matches = list(re.finditer(pattern, text, flags=re.S | re.M))
    assert len(matches) == 1
    m = matches[0]
    return text[:m.start()] + transform(m[0]) + text[m.end():]

def prepend_guard(original, prefix):
    body = original.split("\n", 1)[1]
    assert body.startswith("block entry(")
    body = body.replace("block entry(", "block scalar_entry(", 1)
    return prefix + body

def change_product(original):
    before = "branch v19 row(v12,v13,v14,v15,v16,v17,v18) copy(v12,v13,v20)"
    after = "branch v19 row(v12,v13,v14,v15,v16,v17,v18) copy_dispatch(v12,v13,v20)"
    assert original.count(before) == 1
    result = original.replace(before, after)
    marker = "block copy(v94:mutbuf,v95:usize,v96:usize)\n"
    assert result.count(marker) == 1
    return result.replace(marker, PRODUCT_TAIL + marker)

def source_audit(text):
    """Only lexical CFG/SSA guard checks, not Hepta verification."""
    functions = {}
    active = None
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.startswith("fn "):
            name = re.match(r"fn (\w+)\(", line)[1]
            assert name not in functions
            active = {"blocks": {}, "definitions": set(), "targets": []}
            functions[name] = active
        elif line.startswith("block "):
            name, params = re.match(r"block (\w+)\(([^)]*)\)", line).groups()
            assert name not in active["blocks"], (lineno, name)
            active["blocks"][name] = len(params.split(",")) if params else 0
            for param in params.split(",") if params else ():
                variable = param.split(":")[0]
                assert variable not in active["definitions"], (lineno, variable)
                active["definitions"].add(variable)
        elif line.startswith("  "):
            definition = re.match(r"  (v\d+):\w+ = ", line)
            if definition:
                assert definition[1] not in active["definitions"], (lineno, definition[1])
                active["definitions"].add(definition[1])
            if line.strip().startswith(("jump ", "branch ")):
                for target, args in re.findall(r"(\w+)\(([^)]*)\)", line):
                    active["targets"].append((target, len(args.split(",")) if args else 0))
    for name, item in functions.items():
        for target, arity in item["targets"]:
            assert item["blocks"][target] == arity, (name, target, arity)
    return {"functions": len(functions), "blocks": sum(len(f["blocks"]) for f in functions.values()),
            "scope": "lexical unique SSA names, block names and branch arities only; no Hepta verification"}

def main():
    before = BASE.read_bytes()
    assert hashlib.sha256(before).hexdigest() == BASE_SHA
    text = before.decode()
    text = replace_function(text, "im_zero", lambda x: prepend_guard(x, ZERO))
    text = replace_function(text, "im_copy", lambda x: prepend_guard(x, COPY))
    text = replace_function(text, "im_multiply", change_product)
    audit = source_audit(text)
    data = text.encode()
    DEST.mkdir(exist_ok=True)
    out = DEST / "integer_mass_bellman_bulk_v1.hepta"
    with out.open("xb") as f:
        f.write(data)
    delta = "".join(difflib.unified_diff(before.decode().splitlines(True), text.splitlines(True),
        fromfile="original/integer_mass_bellman.hepta", tofile="candidate/integer_mass_bellman_bulk_v1.hepta"))
    with (DEST / "CANDIDATE.patch").open("x") as f:
        f.write(delta)
    result = {"schema": "hepta.audit.bulk-candidate.source-only.v1", "original_sha256": BASE_SHA,
        "producer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "candidate_sha256": hashlib.sha256(data).hexdigest(), "candidate_bytes": len(data),
        "patch_sha256": hashlib.sha256(delta.encode()).hexdigest(), "patch_bytes": len(delta.encode()),
        "changed_functions": ["im_zero", "im_copy", "im_multiply"], "lexical_audit": audit,
        "HIA_compiler_calls": 0, "CoreVM_calls": 0, "native_calls": 0}
    with (DEST / "SOURCE_ONLY_MANIFEST.json").open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2)
        f.write("\n")
    print(json.dumps(result, sort_keys=True, indent=2))

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, default=DEST, help="directory for create-only generated files")
    DEST = parser.parse_args().out_dir
    main()
