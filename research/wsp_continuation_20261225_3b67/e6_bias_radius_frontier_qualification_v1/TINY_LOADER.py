"""Same verified bytes; no work until explicitly invoked after root approval."""
import hashlib
import sys
import types
EXPECTED = {'rn64_reference.py': {'bytes': 17687, 'sha256': '34a6c733b746ba05168a89f25773230385d4aa899947ba15a9d61d61ed9563be'}, 'frontier.py': {'bytes': 5986, 'sha256': '5b47ac654e9be2af561cea0b0655b025f4a93ca0f3d5cb76696fcb99a0ce124d'}, 'test_frontier.py': {'bytes': 8861, 'sha256': 'f3b8ffc888ebd9c87bd08c50da1f3a0ebb559f093eb39874d2627465d4c7a70f'}}
ORDER = ('rn64_reference', 'frontier', 'test_frontier')

def qualify(blobs):
    if not sys.flags.isolated or not sys.flags.no_site or sys.flags.optimize:
        raise RuntimeError("fresh -I -S process without optimization required")
    if type(blobs) is not dict or set(blobs) != set(EXPECTED):
        raise ValueError("fixed three-source closure required")
    for n in ORDER:
        if n in sys.modules:
            raise RuntimeError("one qualification per fresh process")
    frozen = dict(blobs)
    for name, expected in EXPECTED.items():
        raw=frozen[name]
        if type(raw) is not bytes or {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()} != expected:
            raise ValueError("source identity: " + name)
    for name in ORDER:
        module=types.ModuleType(name)
        module.__file__="<frozen:"+name+".py>"
        sys.modules[name]=module
        exec(compile(frozen[name+".py"],module.__file__,"exec"),module.__dict__)
    result=sys.modules["test_frontier"].run()
    for name, expected in EXPECTED.items():
        raw=frozen[name]
        if {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()} != expected:
            raise RuntimeError("source identity after: " + name)
    result.update(source_pins=EXPECTED,same_byte_sources_compiled=3,same_byte_source_pin_checks=6)
    return result
