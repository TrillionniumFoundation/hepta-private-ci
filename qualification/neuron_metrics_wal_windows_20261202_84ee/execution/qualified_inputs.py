import json, hashlib
import validate as v

def snapshot(name):
    expected=json.loads((v.EV/'qualified-inputs-candidate.json').read_text())
    values={path:hashlib.sha256((v.ROOT/path).read_bytes()).hexdigest() for path in expected}
    changes=[path for path in expected if values[path]!=expected[path]]
    target=v.EV/(name+'.json')
    if target.exists(): raise SystemExit('Refusing to overwrite '+name)
    target.write_text(json.dumps(values,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'snapshot':name,'input_count':len(values),'compared_with':'qualified-inputs-candidate','changed_inputs':changes}),flush=True)
    return values,changes
