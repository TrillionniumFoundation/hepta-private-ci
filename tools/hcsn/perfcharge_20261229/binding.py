"""Statically compare the post-check with the previously reconstructed runner.
No recovered program is imported or executed.
"""
import ast
import base64
import json
import lzma
from pathlib import Path
import sys
import capture as cap
from capture import check, sha, wire

RESTORE = "1abe578fc9428aab0b28aeb5b3f8f163da712bcdd27b41c97224a6d208cdf313"


def fields(source, name):
    tree = ast.parse(source)
    [function] = [node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name==name]
    calls = [n.value for n in ast.walk(function) if isinstance(n,ast.Return)]
    [call] = calls
    check(isinstance(call,ast.Call) and call.func.id=="dict","declaration")
    return {q.arg for q in call.keywords if q.arg}


def verify(payload,driver):
    check(sha(payload.read_bytes())==RESTORE and sha(driver.read_bytes())==cap.DRIVER,"digest")
    tree = ast.parse(payload.read_bytes())
    metadata = {node.targets[0].id:node.value.value for node in tree.body
                if isinstance(node,ast.Assign) and isinstance(node.value,ast.Constant)}
    check(metadata["CANDIDATE"]==cap.TRIAL,"trial")
    bundle = json.loads(lzma.decompress(base64.b64decode(metadata["PAYLOAD"],validate=True)))
    files = {n[9:]:base64.b64decode(v,validate=True) for n,(_,v) in bundle["extra"].items()
             if n.startswith("protocol/")}
    hashes = {k:sha(v) for k,v in files.items()}
    check(len(files)==28 and sha(wire(hashes))==cap.PROTOCOL,"scripts")
    available = fields(files["review130.py"],"examine") | fields(files["meter.py"],"measure")
    check(set(cap.NUMBERS) <= available,"missing counter")
    check(b'[(6, "R"), (6, "T")] + [(8, x) for x in "RTTRTRRT"]' in driver.read_bytes()
          and cap.ORDER=="RTRTTRTRRT","order")
    # Test only the local codec, no launch, manifest construction or service counters.
    test = cap.compress(hashes)
    check(cap.unpack(test)==hashes,"roundtrip")
    failures = 0
    for text in ("bad "+test.split()[1], test[:-5], test+" extra"):
        try:
            cap.unpack(text)
        except (ValueError,cap.zlib.error):
            failures += 1
    check(failures==3,"input refusal")
    return dict(protocol=cap.PROTOCOL, driver=cap.DRIVER, trial=cap.TRIAL,
                scripts=len(files), expected_fields=len(cap.NUMBERS), codec_rejections=failures,
                restores_or_launches=0)


if __name__=="__main__":
    driver = Path(sys.argv[2]) if len(sys.argv)>2 else (
        Path(__file__).resolve().parent.parent/"perfpath_20261229/diagnostic.py")
    print(json.dumps(verify(Path(sys.argv[1]),driver),sort_keys=True,indent=2))
