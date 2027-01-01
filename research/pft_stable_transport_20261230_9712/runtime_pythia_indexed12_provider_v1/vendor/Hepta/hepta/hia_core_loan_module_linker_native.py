"""Transport/custody adapter for the explicit HCL1 linker; linking runs in HIA."""
from __future__ import annotations
import ctypes
from hashlib import sha256
import struct
import re
from .hia_json_preflight_native import NativeHiaJsonImage, _source_resource_path, _installed_json_image
from .hia_native_helpers import _decode, _path, _read
PROFILE='hia.core-loan-scalar-linker.v1-linux-x86_64'
SCHEMA='hepta.hia.core-loan-module-linker-native.v1'
SOURCE=_source_resource_path('examples/hia_bootstrap/core_loan_module_linker.hepta')
WIRE_LIMIT=8<<20
OUTPUT_LIMIT=8<<20
WORKSPACE_BYTES=16<<20
ELF_FLAGS=int.from_bytes(b'HCL1','little')
MAGICS={'callable':b'HIACLLN1','stdio':b'HIACLSN1'}
DESCRIPTORS={'callable':b'HIACLAB1','stdio':b'HIACLSB1'}
IMAGE_LIMIT=1<<20
PARAMETER_TYPES=frozenset((1,2,3,4,5,6,7,10,11,12,13,14,15))
RESULT_TYPES=frozenset((0,1,2,3,4,5,10,11,12,13,14,15))

def link_packet(objects, entry, *, mode='callable'):
    """Serialize retained bytes; native code owns all ELF/interface decisions."""
    if mode not in MAGICS or type(entry) is not bytes:
        raise ValueError('Explicit linker mode and byte entry required')
    objects=tuple(objects)
    if any(type(obj) is not bytes for obj in objects):
        raise TypeError('Object payloads must be exact bytes')
    return (MAGICS[mode]+struct.pack('<QQQ',len(objects),len(entry),1)+entry+
            b''.join(struct.pack('<Q',len(obj))+obj for obj in objects))

def linked_descriptor(payload, *, mode):
    if type(payload) is not bytes or mode not in DESCRIPTORS or len(payload)<512:
        raise ValueError('Invalid linked payload transport')
    if payload[-256:-248]!=DESCRIPTORS[mode]:
        raise ValueError('Linked mode descriptor mismatch')
    d=struct.unpack('<32Q',payload[-256:])
    if (d[1]!=1 or d[2]!=len(payload)-256 or d[3]!=232 or d[5]!=13
        or d[6]!=(256 if mode=='callable' else 1024) or not d[6]<=d[4]<=d[7]-13
        or d[7]>d[2] or d[8]>16 or d[9]!=16 or d[11]>15
        or d[10] not in RESULT_TYPES or any(t not in PARAMETER_TYPES for t in d[12:12+d[8]])
        or d[29]>=64 or d[31]>=32768
        or any(d[12+d[8]:28]) or d[28]!=ELF_FLAGS or d[30]!=256
        or payload[:16]!=b'\x7fELF\x02\x01\x01'+bytes(9)
        or struct.unpack_from('<HHI',payload,16)!=(2,62,1)
        or struct.unpack_from('<I',payload,48)[0]!=ELF_FLAGS):
        raise ValueError('Linked descriptor extent/ABI mismatch')
    if mode=='stdio' and (d[8:11]!=(3,16,3) or d[12:15]!=(6,7,7)):
        raise ValueError('Stdio entry requires three loan slots and u32 result')
    return {'image_bytes':d[2],'os_entry':d[3],'entry_offset':d[4],
            'entry_bytes':d[5],'rx_start':d[6],'rx_end':d[7],
            'parameters':tuple(d[12:12+d[8]]),'result':d[10],
            'effects':d[11],'object_index':d[29],'symbol_index':d[31],
            'mode':mode,'storage_authority_established':False}

class NativeCoreLoanModuleLinker(NativeHiaJsonImage):
    """Object parsing, relocations and typed-link admission all run in HIA."""
    def diagnostic(self, packet, *, output_capacity=OUTPUT_LIMIT, workspace_size=WORKSPACE_BYTES):
        if (type(packet) is not bytes or len(packet)>WIRE_LIMIT
            or type(output_capacity) is not int or not 0<=output_capacity<=OUTPUT_LIMIT
            or type(workspace_size) is not int or not 0<=workspace_size<=WORKSPACE_BYTES):
            raise ValueError('Outside the explicit linker transport bounds')
        source=ctypes.create_string_buffer(packet,max(1,len(packet)));before=source.raw
        sentinel=b'\xa5'*output_capacity
        output=ctypes.create_string_buffer(sentinel,max(1,output_capacity))
        workspace=ctypes.create_string_buffer(max(1,workspace_size))
        result=self._entry(source,len(packet),output,output_capacity,workspace,workspace_size)
        if source.raw!=before:raise RuntimeError('Linker modified retained input')
        observed=output.raw[:output_capacity]
        row={'result':result,'input_sha256':sha256(packet).hexdigest(),'source_unchanged':True}
        if result in (0xffffffff,0xfffffffe):
            if observed!=sentinel:raise RuntimeError('Refused link changed caller output')
            return dict(row,payload=None,output_unchanged=True)
        if not 512<=result<=output_capacity or observed[result:]!=sentinel[result:]:
            raise RuntimeError('Linker returned an invalid output extent or changed its tail')
        mode=next((k for k,v in MAGICS.items() if packet[:8]==v),None)
        payload=observed[:result];descriptor=linked_descriptor(payload,mode=mode)
        return dict(row,payload=payload,descriptor=descriptor,output_unchanged=False,
                    payload_sha256=sha256(payload).hexdigest())

    def link(self, packet):
        row=self.diagnostic(packet)
        if row['result']==0xfffffffe:raise OverflowError('Native linker capacity refusal')
        if row['result']==0xffffffff:raise ValueError('Native typed linker refusal')
        return row['payload']


class LinkerImageSelection:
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
            raise ValueError('Core loan linker manifest identity mismatch')
        value = _decode(manifest.raw)
        if (type(value) is not dict or set(value) != {
                'schema', 'source_sha256', 'image_path', 'image_sha256', 'compiler_sha256'}
                or value['schema'] != SCHEMA
                or any(type(value[k]) is not str or re.fullmatch('[0-9a-f]{64}', value[k]) is None
                       for k in ('source_sha256', 'image_sha256', 'compiler_sha256'))):
            raise ValueError('Invalid Core loan linker manifest')
        source = _read(SOURCE, IMAGE_LIMIT)
        image = _read(_path(value['image_path'], manifest.path.parent), IMAGE_LIMIT)
        if (sha256(source.raw).hexdigest() != value['source_sha256']
                or sha256(image.raw).hexdigest() != value['image_sha256']):
            raise ValueError('Core loan linker source/image identity mismatch')
        self._snapshots = ((manifest, 16384), (source, IMAGE_LIMIT), (image, IMAGE_LIMIT))
        self.identity = tuple(sorted({
            'profile': PROFILE, 'schema': SCHEMA, 'host': 'linux-x86_64-lp64',
            'manifest_path': str(manifest.path), 'manifest_sha256': expected_manifest_sha256,
            'source_sha256': value['source_sha256'], 'image_path': str(image.path),
            'image_sha256': value['image_sha256'], 'compiler_sha256': value['compiler_sha256'],
        }.items()))
        self.native = _installed_json_image(str(manifest.path), SOURCE, SCHEMA, NativeCoreLoanModuleLinker)
        if (type(self.native) is not NativeCoreLoanModuleLinker
                or self.native.image_sha256 != value['image_sha256']
                or self.native.admitted_source_sha256 != value['source_sha256']):
            raise ValueError('Loaded Core loan linker identity mismatch')
        self.check()

    def check(self):
        for snapshot, maximum in self._snapshots:
            if _read(snapshot.path, maximum) != snapshot:
                raise ValueError('Selected Core loan linker file changed')

    def diagnostic(self, packet, **capacities):
        self.check()
        result = self.native.diagnostic(packet, **capacities)
        self.check()
        return result

    def link(self, packet):
        self.check()
        result = self.native.link(packet)
        self.check()
        return result
