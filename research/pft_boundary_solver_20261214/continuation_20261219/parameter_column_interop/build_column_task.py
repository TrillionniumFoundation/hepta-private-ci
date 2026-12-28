"""Build a stateless cloud job from exact reviewed sources and one fixed request."""
import argparse
import base64
from pathlib import Path
import sys

import column_wire as wire

MODULES = ("column_wire", "column_reference", "column_worker")
BOOT = """import base64,hashlib,json,os,pathlib,sys,time,types
_started=time.monotonic();_cpu=time.process_time()
_bundle=json.loads(base64.b64decode(BUNDLE))
_freeze=base64.b64decode(_bundle['freeze'])
if hashlib.sha256(_freeze).hexdigest()!=_bundle['freeze_sha256']: raise ValueError('cloud_freeze')
_manifest=json.loads(_freeze);_sources={}
for _name,_encoded in _bundle['sources'].items():
 _raw=base64.b64decode(_encoded,validate=True)
 if hashlib.sha256(_raw).hexdigest()!=_manifest['files'][_name+'.py']: raise ValueError('cloud_source')
 _sources[_name]=_raw
if set(_sources)!={'column_wire','column_reference','column_worker'}: raise ValueError('cloud_source_set')
for _key in ('packet','request'):
 _raw=base64.b64decode(_bundle[_key],validate=True)
 if hashlib.sha256(_raw).hexdigest()!=_bundle[_key+'_sha256']: raise ValueError('cloud_input_bytes')
 _bundle[_key+'_decoded']=json.loads(_raw)
for _key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'): os.environ[_key]='1'
for _name in ('column_wire','column_reference','column_worker'):
 if _name in sys.modules: raise ValueError('cloud_preloaded_source')
 _module=types.ModuleType(_name);_module.__file__='<registered '+_name+'.py>'
 sys.modules[_name]=_module;exec(compile(_sources[_name],_module.__file__,'exec'),_module.__dict__)
_admission={'freeze_sha256':_bundle['freeze_sha256'],'started':_started,'cpu_started':_cpu}
_response=sys.modules['column_worker'].execute(_bundle['packet_decoded'],_bundle['request_decoded'],_admission)
_wire=sys.modules['column_wire'];_artifact=_wire.write_new(pathlib.Path.cwd()/'OWNER_RESPONSE.json',_wire.canonical(_response),16384)
print(_wire.canonical({'complete':True,'response':_artifact}).decode(),end='')
"""


def build(source_root, admission, packet_raw, request_raw):
    manifest_raw = wire.read(source_root / "EXECUTION_SOURCE_FREEZE.json", 32768)
    wire.need(wire.sha(manifest_raw) == admission["freeze_sha256"], "builder_source_freeze")
    manifest = wire.parse(manifest_raw)
    sources = {}
    for name in MODULES:
        raw = wire.read(source_root / (name + ".py"), 262144)
        wire.need(wire.sha(raw) == manifest["files"][name + ".py"], "builder_source_bytes")
        sources[name] = base64.b64encode(raw).decode()
    request = wire.parse(request_raw)
    wire.need(request["packet_sha256"] == wire.sha(packet_raw)
              and request["source_freeze_sha256"] == admission["freeze_sha256"], "builder_request_identity")
    bundle = {"freeze": base64.b64encode(manifest_raw).decode(), "freeze_sha256": admission["freeze_sha256"],
        "sources": sources, "packet": base64.b64encode(packet_raw).decode(), "packet_sha256": wire.sha(packet_raw),
        "request": base64.b64encode(request_raw).decode(), "request_sha256": wire.sha(request_raw)}
    encoded = base64.b64encode(wire.canonical(bundle)).decode()
    raw = ("BUNDLE=" + repr(encoded) + "\n" + BOOT).encode()
    wire.need(len(raw) <= 262000, "cloud_source_extent")
    return raw


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--packet", required=True)
    parser.add_argument("--request", required=True)
    parser.add_argument("--request-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    admission = sys._pft_column_source_admission
    request = wire.read(Path(args.request), 32768)
    wire.need(wire.sha(request) == args.request_sha256, "builder_request_hash")
    raw = build(Path(admission["source_root"]), admission,
                wire.read(Path(args.packet), 32768), request)
    artifact = wire.write_new(Path(args.output), raw, 262144)
    print(wire.canonical({"complete": True, "base_code": artifact}).decode(), end="")
    return 0
