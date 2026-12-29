"""Patch the offline test example only, never the five production runtime paths."""
from hashlib import sha256
import json
from pathlib import Path

TREE = '908eff1f84e82b20abe1cf11678d641f1bf1aa35bbaf79d4a8cf5e214d73a0a5'
EXPECTED = {
    'host.rs':'4104ccade3f3761223a615ab49cd91b1a955ed2719bd83e5b64b9358167909e2',
    'state.rs':'498f3d13b30b6714e0052e41935de9945f81744239670e26cb561ce23bfb5198',
    'witness.rs':'054a4a8a886f46cb324e596d069eaa6d442894d6beddf9e11d434ed65838345d',
    'control.rs':'aba406052f14fd932641386dcbc6aa2df51360d3448416a073f1f83e0bb21809',
    'settings.rs':'c8a175f0265bde601254c7c98136081072dceb6d5cf068039d201d522b83bb35',
    'model.rs':'ddd9516fab87176e6e6d0999279870043476b8f11fcb2ddc51dd32f84e4b3178',
    'neuron_runtime.rs':'d97993fc823d4167a4d2f1b9e89187a0b8b33915008c857d98f3d66639ef4342',
    'neuron_runtime_tests.rs':'621a4079501ddb32216854e0055191e1b5c0e1c08dd6ef0bba2fa15be731f25f'
}


def wdigest(raw):
    return sha256(raw).hexdigest()


def verify(ok, why):
    if not ok:
        raise ValueError(why)


def adapt(files, guard):
    src={name:files[name] for name in EXPECTED}
    for name, pin in EXPECTED.items():
        verify(wdigest(src[name].encode())==pin, name)
    def change(name, needle, new):
        verify(src[name].count(needle)==1, needle)
        src[name]=src[name].replace(needle,new)
    change('host.rs', '(1024,24)|(2048,30)|(2560,38)', '(32,2)')
    part, sep, _ = src['host.rs'].partition('    let journal=directory.join("journal");')
    verify(sep, 'host injection')
    src['host.rs'] = part+guard
    change('witness.rs', '        if s.interrupt {',
        '        barrier(&s.directory, "crash")?;\n        if s.interrupt {')
    change('witness.rs', '        let bytes=s.bytes(next,f);','''        let bytes=s.bytes(next,f);
        let args:Vec<_>=std::env::args().collect();
        if args[9]!="shadow" &&
              (Digest32::of_bytes(&bytes).to_string()!=args[10] ||
               Digest32::of_bytes(&fs::read(s.directory.join("journal"))?).to_string()!=args[12]) {
            return Err(WitnessStoreError::Conflict);
        }''')
    change('witness.rs', '        s.frozen=s.prepared.take().unwrap();',
        '        barrier(&s.directory, "link")?;\n        s.frozen=s.prepared.take().unwrap();')
    return src


def compile_guard(work, roots, pins, provided, files, guard, materialize, cargo):
    verify(wdigest(json.dumps(pins,sort_keys=True).encode())==TREE, '165 source tree')
    materialize(work,roots,pins,provided)
    src = adapt(files,guard)
    dest = work/'hepta-neuron/examples'
    dest.mkdir()
    for name, data in src.items():
        (dest/name).write_bytes(data.encode())
    cargo(work,'build','--release','--offline','-p','codex-hepta-neuron','--example','host','-j','1')
    return work/'target/release/examples/host',wdigest((work/'Cargo.lock').read_bytes()), {
        name:wdigest(raw.encode()) for name,raw in src.items()}
