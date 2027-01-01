"""Thin custody/transport adapter for the explicit HCL1 native producer."""
from __future__ import annotations
import ctypes
from hashlib import sha256
import re
import struct
from .hia_json_preflight_native import NativeHiaJsonImage, _source_resource_path, _installed_json_image
from .hia_native_helpers import _decode, _path, _read

PROFILE="hia.core-loan-module-slots.v1-linux-x86_64"
SCHEMA="hepta.hia.core-loan-module-object-native.v1"
SOURCE=_source_resource_path("examples/hia_bootstrap/core_loan_module_object.hepta")
MAGIC=int.from_bytes(b"HIACOLN1","little")
ELF_FLAGS=int.from_bytes(b"HCL1","little")
NAMESPACE_PREFIX=b".hia_core_loan_v1."
LIMIT=1048576
PARAMETER_TYPES=frozenset([1,2,3,4,5,6,7,10,11,12,13,14,15])
RESULT_TYPES=frozenset([0,1,2,3,4,5,10,11,12,13,14,15])

def module_packet(module,source,imports=(),exports=()):
    """Serialize declarations; the native producer revalidates every field."""
    module=module.encode("ascii")
    if type(source) is not bytes:raise TypeError("Source must be exact bytes")
    wire=struct.pack("<8Q",MAGIC,1,len(module),len(imports),len(exports),len(source),0,0)+module
    for alias,target,name,parameters,result,effects in imports:
        alias,target,name=(v.encode("ascii") for v in (alias,target,name))
        if len(parameters)>16:raise ValueError("At most sixteen declared parameters")
        wire+=struct.pack("<22Q",len(alias),len(target),len(name),len(parameters),result,
                          *parameters,*([0]*(16-len(parameters))),effects)+alias+target+name
    for local,external in exports:
        local,external=local.encode("ascii"),external.encode("ascii")
        wire+=struct.pack("<2Q",len(local),len(external))+local+external
    return wire+source

def typed_symbol(module,name,parameters,result,effects):
    module,name=module.encode("ascii"),name.encode("ascii")
    if (not 1<=len(module)<=128 or not 1<=len(name)<=128 or len(parameters)>16
        or any(type(t) is not int or t not in PARAMETER_TYPES for t in parameters)
        or type(result) is not int or result not in RESULT_TYPES
        or type(effects) is not int or not 0<=effects<=15):
        raise ValueError("Outside the complete typed boundary")
    symbol=(NAMESPACE_PREFIX+b"m"+format(len(module),"04x").encode()+module
            +b"f"+format(len(name),"04x").encode()+name+b"p"+format(len(parameters),"02x").encode()
            +b"".join(format(t,"02x").encode() for t in parameters)
            +b"r"+format(result,"02x").encode()+b"e"+format(effects,"02x").encode())
    if len(symbol)>128:raise ValueError("Typed name exceeds its unchanged 128-byte bound")
    return symbol

class NativeCoreLoanModuleObject(NativeHiaJsonImage):
    """Invoke real HIA emission; no declaration/body decision runs in this adapter."""
    def diagnostic(self,packet):
        if type(packet) is not bytes or len(packet)>LIMIT:
            raise ValueError("Input exceeds the unchanged one-MiB bound")
        source=ctypes.create_string_buffer(packet,max(1,len(packet)))
        before=source.raw
        sentinel=b"\xa5"*LIMIT
        output=ctypes.create_string_buffer(sentinel,LIMIT)
        workspace=ctypes.create_string_buffer(LIMIT)
        result=self._entry(source,len(packet),output,LIMIT,workspace,LIMIT)
        if source.raw!=before:raise RuntimeError("Producer changed its retained input")
        reason=struct.unpack_from("<Q",workspace,40)[0]
        observed=output.raw
        row={"result":result,"reason":reason,"input_bytes":len(packet),
             "input_sha256":sha256(packet).hexdigest(),"source_unchanged":True}
        if result in (0xffffffff,0xfffffffe):
            if observed!=sentinel:raise RuntimeError("Refused producer call changed output")
            return dict(row,object=None,output_unchanged=True)
        if not 64<=result<=LIMIT or observed[result:]!=sentinel[result:]:
            raise RuntimeError("Producer result/tail exceeds its exact output extent")
        obj=observed[:result]
        if (obj[:16]!=b"\x7fELF\x02\x01\x01"+bytes(9)
            or struct.unpack_from("<HHI",obj,16)!=(1,62,1)
            or struct.unpack_from("<I",obj,48)[0]!=ELF_FLAGS or reason!=0):
            raise RuntimeError("Native producer returned a different object profile")
        return dict(row,object=obj,output_unchanged=False,object_sha256=sha256(obj).hexdigest())

    def emit_module(self,packet):
        row=self.diagnostic(packet)
        if row["result"]==0xfffffffe:raise OverflowError("Native output/workspace capacity refusal")
        if row["result"]==0xffffffff:raise ValueError("Native typed module refusal: "+str(row["reason"]))
        return row["object"]


class ObjectImageSelection:
    """Explicit local manifest, source and image custody for this one profile.

    A selection binds executable identity; it does not replace independent cold
    qualification. Calls through this object recheck all three retained files.
    No payload, ambient environment or fallback selects executable code.
    """
    def __init__(self, manifest_path, expected_manifest_sha256):
        if (type(expected_manifest_sha256) is not str
                or re.fullmatch('[0-9a-f]{64}', expected_manifest_sha256) is None):
            raise ValueError('An exact selected manifest SHA256 is required')
        manifest = _read(_path(manifest_path), 16384)
        if sha256(manifest.raw).hexdigest() != expected_manifest_sha256:
            raise ValueError('Core loan object manifest identity mismatch')
        value = _decode(manifest.raw)
        if (type(value) is not dict or set(value) != {
                'schema', 'source_sha256', 'image_path', 'image_sha256', 'compiler_sha256'}
                or value['schema'] != SCHEMA
                or any(type(value[k]) is not str or re.fullmatch('[0-9a-f]{64}', value[k]) is None
                       for k in ('source_sha256', 'image_sha256', 'compiler_sha256'))):
            raise ValueError('Invalid Core loan object manifest')
        source = _read(SOURCE, LIMIT)
        image = _read(_path(value['image_path'], manifest.path.parent), LIMIT)
        if (sha256(source.raw).hexdigest() != value['source_sha256']
                or sha256(image.raw).hexdigest() != value['image_sha256']):
            raise ValueError('Core loan object source/image identity mismatch')
        self._snapshots = ((manifest, 16384), (source, LIMIT), (image, LIMIT))
        self.identity = tuple(sorted({
            'profile': PROFILE, 'schema': SCHEMA, 'host': 'linux-x86_64-lp64',
            'manifest_path': str(manifest.path), 'manifest_sha256': expected_manifest_sha256,
            'source_sha256': value['source_sha256'], 'image_path': str(image.path),
            'image_sha256': value['image_sha256'], 'compiler_sha256': value['compiler_sha256'],
        }.items()))
        self.native = _installed_json_image(str(manifest.path), SOURCE, SCHEMA, NativeCoreLoanModuleObject)
        if (type(self.native) is not NativeCoreLoanModuleObject
                or self.native.image_sha256 != value['image_sha256']
                or self.native.admitted_source_sha256 != value['source_sha256']):
            raise ValueError('Loaded Core loan object identity mismatch')
        self.check()

    def check(self):
        for snapshot, maximum in self._snapshots:
            if _read(snapshot.path, maximum) != snapshot:
                raise ValueError('Selected Core loan object file changed')

    def diagnostic(self, packet):
        self.check()
        result = self.native.diagnostic(packet)
        self.check()
        return result

    def emit_module(self, packet):
        self.check()
        result = self.native.emit_module(packet)
        self.check()
        return result
