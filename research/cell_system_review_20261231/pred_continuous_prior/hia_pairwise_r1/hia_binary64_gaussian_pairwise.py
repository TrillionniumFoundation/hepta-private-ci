"""Closed Gaussian 33x33 positive-mass Core-v9 profile, authored R1.

This candidate is not installed or qualified. All loops, memory, software
division, domain checks and commit ordering remain ordinary Core lowering.
Only the original exact add64/mul64 bodies use the existing scalar SSE2 leaves.
"""
from hashlib import sha256
from pathlib import Path
import struct

PROFILE = 'hepta.hia.program.direct-linux-x86_64-gaussian33-pairwise-r1'
SELECTION = 'gaussian33-pairwise-rne-r1'
REFERENCE_SHA256 = '23044f6892a52839f698a848b07a6e490e63433667003d37b284b381a537c1f5'
CORE_SCHEMA = 'hepta.hia.program.v9'
BUFFER_EXPORTS = (('gp_seed', 17584), ('gp_step', 17584))
PRIVATE = {name: '__gp_binary64_'+name+'_sse2' for name in ('add64','mul64')}
RUNTIME_ASSUMPTIONS = [
    'Linux x86-64 LP64 SysV ABI and SSE2 on every available CPU',
    'exact whole software-reference graph is pinned; no generic float type or opcode is introduced',
    'only original add64/mul64 use existing complete scalar RNE templates; no DIVSD or FMA is introduced',
    'each SSE2 leaf saves/restores MXCSR and runs with 0x1f80, RNE and gradual underflow',
    'positive-normal division uses ordinary integer Core with 52 exact quotient-bit rounds, ties-to-even and the minimum-normal rounding edge',
    'fixed adjacent-pair reductions carry odd final elements without arithmetic; tree order is never reassociated',
    'ordinary Core owns all control, checked address arithmetic, byte guards, allocations and marker ordering',
    'calloc returns fresh disjoint zeroed storage or null; free releases a live allocation; abort is the original trap exit',
    'each invocation allocates 43560 scratch bytes and ordinarily drops that owner before return',
    'live caller buffers are disjoint; numeric bounds cannot authenticate allocation provenance',
    'host admission must bind exact model/rule/state/control bytes, owner generation, version, observation and complete returned frame',
    'numeric model-id equality and final marker do not establish a business owner, actual observation or permission',
    'source-only finite specialization; no universal refinement or parser/compiler/VM/native qualification is claimed',
]


def need(ok, message):
    if not ok:
        from .hia_program_native import HIAProgramNativeRejected
        raise HIAProgramNativeRejected('E_HIA_GAUSSIAN_PAIRWISE: '+message)


def require_host():
    from .hia_scan_simd import require_host as check
    check('sse2')


def reference_program():
    from .hia_agent_assembly import assemble_program
    path = Path(__file__).with_name('hia_binary64_gaussian_pairwise_reference.hepta')
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == REFERENCE_SHA256, 'complete reference source changed')
    return assemble_program(raw.decode('ascii'), source_name=path.name)


def classify(program):
    from .hia_program import VerifiedProgram, verify_program
    need(type(program) is VerifiedProgram, 'immutable verified Core required')
    checked = verify_program(program)
    need(checked.canonical_bytes == program.canonical_bytes and
         checked.input_sha256 == program.input_sha256, 'Core identity changed')
    need(checked.canonical_bytes == reference_program().canonical_bytes,
         'complete fixed Gaussian graph differs')
    need(checked.as_dict()['schema'] == CORE_SCHEMA, 'explicit Core v9 required')
    return checked


def implementation_hash(base, selection):
    need(type(selection) is str and selection == SELECTION, 'explicit closed selection')
    require_host()
    digest = sha256((base+'\0'+PROFILE+'\0'+selection).encode())
    for name in (
        'hia_binary64_gaussian_pairwise.py', 'hia_binary64_gaussian_pairwise_reference.hepta',
        'hia_binary64_gemm.py', 'hia_binary64_sse2.py', 'hia_binary64_sse2_encoding.py',
        'hia_scan_simd.py', 'hia_scan_shape.py',
    ):
        digest.update(b'\0'+name.encode()+b'\0'+Path(__file__).with_name(name).read_bytes())
    return digest.hexdigest()


def inspect_image(data, image, program, selection, kind):
    from .hia_binary64_gemm import _symbols, ADAPTER_PREFIX, ADAPTER_SUFFIX
    from .hia_binary64_sse2 import verify_body
    require_host()
    checked = classify(program)
    need(selection == SELECTION and image.profile == PROFILE and
         image.core_sha256 == checked.sha256 and image.foreign_buffer_exports == BUFFER_EXPORTS and
         image.exports == tuple(name for name, _ in BUFFER_EXPORTS), 'profile/Core/byte exports differ')
    typ, symbols = _symbols(data)
    need(typ == {'object': 1, 'shared': 3}.get(kind), 'artifact kind differs')
    if kind == 'object':
        need(data == image.object_bytes, 'complete object differs')
    indices = {f['name']: i for i,f in enumerate(checked.as_dict()['functions'])}
    rows = []
    for name in ('add64', 'mul64'):
        helper = symbols.get(PRIVATE[name])
        adapter = symbols.get('__hia_native_fn_'+str(indices[name]))
        need(helper is not None and adapter is not None, 'private helper or adapter absent')
        need(helper['info'] == adapter['info'] == 2 and
             helper['visibility'] == adapter['visibility'] == 2, 'private leaf became public')
        verify_body(helper['body'], name)
        displacement = 0 if kind == 'object' else helper['value']-(adapter['value']+len(ADAPTER_PREFIX)+5)
        need(-(1 << 31) <= displacement < 1 << 31, 'adapter rel32 range')
        expected = ADAPTER_PREFIX+b'\xe8'+struct.pack('<i',displacement)+ADAPTER_SUFFIX
        need(adapter['body'] == expected, 'complete original ABI adapter differs')
        rows.append(dict(operation=name, hardware_body_bytes=len(helper['body']),
                         hardware_body_sha256=sha256(helper['body']).hexdigest(),
                         adapter_bytes=len(adapter['body']), adapter_sha256=sha256(adapter['body']).hexdigest()))
    return dict(selection=selection, isa='sse2', operations=rows,
                state_entries=2178, nodes_per_axis=33, horizon=64,
                division='integer-positive-normal-52-rounds-rne-with-min-normal-edge',
                reduction='adjacent-pair; odd-last-copy; no-reassociation',
                local_heap_bytes=43560, max_borrowed_extent=17584,
                caller_provenance_authenticated=False, universal_refinement_proved=False)


def emit_checked(program, exports, selection, plan, scan_simd):
    from .hia_machine_x64 import native_implementation_identity
    from .hia_core_emitter_selection import active_core_emitter
    from .hia_core_lowering_selection import active_core_lowering
    from .hia_byte_wrapper_selection import active_byte_wrapper
    from .hia_program_native import (
        _Emitter, _prologue, _implementation_hash, _inspect_object,
        HIAProgramMachine, TARGET, MAX_ARTIFACT_BYTES,
    )
    from .hia_native_byte_abi import normalize_exports
    from .hia_binary64_sse2 import verify_body
    from .hia_binary64_sse2_encoding import encode
    need(type(selection) is str and selection == SELECTION, 'explicit closed selection')
    need(plan is None and scan_simd is None, 'mixed machine plan or scan profile')
    need(type(exports) is tuple and exports == BUFFER_EXPORTS, 'exact borrowed-byte manifest')
    need(not native_implementation_identity() and active_core_emitter() is None and
         active_core_lowering() is None and active_byte_wrapper() is None, 'incompatible selected native owner')
    before = implementation_hash(_implementation_hash(), selection)
    checked = classify(program)
    normalized = normalize_exports(exports, checked)
    need(normalized == BUFFER_EXPORTS, 'borrow manifest normalization differs')

    class GaussianEmitter(_Emitter):
        def render(self):
            for name in ('add64', 'mul64'):
                body = encode(name)
                verify_body(body, name)
                self.c.align(64)
                start = len(self.c.data)
                self.c.emit(body)
                self.symbols.append({'name':PRIVATE[name], 'offset':start,
                                     'size':len(body), 'global':False})
            return super().render()

        def emit_function(self, fn):
            name = fn['name']
            if name not in PRIVATE:
                return super().emit_function(fn)
            need([p['type'] for p in fn['params']] == ['u64','u64'] and
                 fn['returns'] == ['u64'], 'original scalar leaf signature differs')
            c = self.c
            begin = len(c.data)
            _prologue(c,16)
            c.store('rbp',-8,'rsi')
            c.load('rax','rdi',0)
            c.load('rsi','rdi',8)
            c.mov_rr('rdi','rax')
            c.call(PRIVATE[name])
            c.load('r10','rbp',-8)
            c.store('r10',0,'rax')
            c.leave(); c.ret()
            self.symbols.append({'name':self.function_symbol(name),'offset':begin,
                                 'size':len(c.data)-begin,'global':False})
            self.frames.append((name,16))

    # Explicit Core exports are scalar-only. This profile publishes only the
    # two normalized foreign-byte wrappers; all scalar helpers remain private.
    emitter = GaussianEmitter(checked.as_dict(), frozenset(), foreign_buffer_exports=normalized)
    text, obj = emitter.render()
    need(len(obj) <= MAX_ARTIFACT_BYTES, 'object budget')
    exported = tuple(sorted(emitter.exports))
    need(exported == tuple(name for name,_ in BUFFER_EXPORTS), 'unexpected public helper')
    inventory = _inspect_object(obj, exported)
    need(inventory['undefined'] == ['abort','calloc','free'], 'ordinary scratch allocator imports differ')
    image = HIAProgramMachine(obj,text,sha256(obj).hexdigest(),checked.sha256,before,
                              exported,PROFILE,TARGET,checked.input_sha256,
                              tuple(emitter.frames),None,normalized)
    inspect_image(obj,image,checked,selection,'object')
    need(before == implementation_hash(_implementation_hash(),selection), 'implementation changed during emit')
    return image
