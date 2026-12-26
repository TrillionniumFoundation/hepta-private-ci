"""Read-only GNU x86_64 floating controls and fixed wheel/library identities.

No feset*, clearing of flags, probe arithmetic, code generation, or fallback.
This records the current process, not an unrecorded historical process.
"""
from pathlib import Path
import struct
import sys
from evidence_io import require, pin, json_bytes


def decode_mode(raw, rounding):
    require(type(raw) is bytes and len(raw) == 8 and type(rounding) is int,
            'FEMODE_RECORD_TYPES')
    control, reserved, mxcsr = struct.unpack('<HHI', raw)
    require(rounding == 0 and control == 0x037f and (control & 0x0c00) == 0,
            'X87_DECLARED_MASKED_NEAREST_EXTENDED_PROFILE')
    require(mxcsr <= 0xffff and (mxcsr & 0xffc0) == 0x1f80,
            'MXCSR_NEAREST_GRADUAL_MASKED_NO_DAZ_FTZ')
    return {'raw_femode_hex': raw.hex(), 'fegetround': rounding,
            'x87_control_word': control, 'reserved_field_observed': reserved,
            'mxcsr': mxcsr, 'mxcsr_status_flags': mxcsr & 0x3f,
            'controls': {'x87_control_word': control, 'mxcsr_control_bits': mxcsr & 0xffc0},
            'historical_unsaved_floating_environment_claim': False,
            'inside_BLAS_instruction_sequence_verified': False}


def check_dependency_files(guard, dependency, contract, counts, phase):
    records = [dependency['record'], *dependency['libraries'], contract['library'],
               contract['libc'], *contract['headers']]
    checked = {}
    for item in records:
        path = Path(item['path'])
        require(str(path) not in checked, 'UNIQUE_DEPENDENCY_PATH')
        raw = guard.checked_file(path, {k: item[k] for k in ('bytes', 'sha256')}, 64 << 20)
        checked[str(path)] = pin(raw)
        counts['dependency_files_read_' + phase] += 1
        counts['dependency_bytes_hashed_' + phase] += len(raw)
    return checked


def observed_blas(guard, dependency, counts):
    import threadpoolctl
    pools = threadpoolctl.threadpool_info()
    counts['full_blas_library_observations'] += 1
    expected = [r for r in dependency['libraries'] if 'libscipy_openblas64_' in Path(r['path']).name]
    require(len(expected) == 1 and len(pools) == 1 and pools[0]['filepath'] == expected[0]['path']
            and pools[0]['num_threads'] == 1 and pools[0]['internal_api'] == 'openblas'
            and pools[0]['user_api'] == 'blas' and pools[0]['version'] == '0.3.30'
            and pools[0]['architecture'] == 'SkylakeX' and pools[0]['threading_layer'] == 'pthreads',
            'ACTUAL_FIXED_OPENBLAS_LIBRARY_AND_SINGLE_THREAD')
    guard.checked_file(Path(expected[0]['path']), {k: expected[0][k] for k in ('bytes', 'sha256')}, 64 << 20)
    counts['observed_blas_binary_hashes'] += 1
    return {'threadpools': pools, 'loaded_blas_file': {k: expected[0][k] for k in ('path', 'bytes', 'sha256')}}


class ReadOnlyFenv:
    def __init__(self, guard, contract, counts):
        require(sys.platform == 'linux' and sys.byteorder == 'little'
                and contract['machine'] == 'x86_64'
                and contract['function'] == 'fegetmode' and contract['round_function'] == 'fegetround'
                and contract['mutation_functions_permitted'] == [], 'DECLARED_FENV_PLATFORM_AND_API')
        import platform
        require(platform.machine() == 'x86_64', 'ACTUAL_FENV_ARCHITECTURE')
        import ctypes
        counts['ctypes_imports_for_readonly_fenv'] += 1
        class Mode(ctypes.Structure):
            _fields_ = [('control_word', ctypes.c_ushort), ('reserved', ctypes.c_ushort),
                        ('mxcsr', ctypes.c_uint)]
        require(ctypes.sizeof(ctypes.c_void_p) == 8 and ctypes.sizeof(ctypes.c_ushort) == 2
                and ctypes.sizeof(ctypes.c_uint) == 4 and ctypes.sizeof(Mode) == 8
                and Mode.control_word.offset == 0 and Mode.reserved.offset == 2
                and Mode.mxcsr.offset == 4, 'PINNED_GNU_X86_64_FEMODE_ABI')
        library = contract['library']
        guard.checked_file(Path(library['path']), {k: library[k] for k in ('bytes', 'sha256')}, 64 << 20)
        self.ctypes, self.Mode, self.counts = ctypes, Mode, counts
        # This is the fixed already installed libm; missing symbols are hard failures.
        self.library = ctypes.CDLL(library['path'])
        counts['readonly_fenv_library_loads'] += 1
        self.getmode = self.library.fegetmode
        self.getmode.argtypes = [ctypes.POINTER(Mode)]
        self.getmode.restype = ctypes.c_int
        self.getround = self.library.fegetround
        self.getround.argtypes = []
        self.getround.restype = ctypes.c_int

    def observe(self):
        value = self.Mode()
        self.counts['libm_readonly_fegetmode_attempts'] += 1
        status = self.getmode(self.ctypes.byref(value))
        self.counts['libm_readonly_fegetmode_returns'] += 1
        require(type(status) is int and status == 0, 'FEGETMODE_COMPLETED')
        self.counts['libm_readonly_fegetround_attempts'] += 1
        rounding = self.getround()
        self.counts['libm_readonly_fegetround_returns'] += 1
        raw = self.ctypes.string_at(self.ctypes.byref(value), 8)
        self.counts['fenv_observations'] += 1
        return decode_mode(raw, rounding)


def before(guard, dependency, contract, counts):
    identities = check_dependency_files(guard, dependency, contract, counts, 'before')
    library = observed_blas(guard, dependency, counts)
    reader = ReadOnlyFenv(guard, contract, counts)
    observed = reader.observe()
    return reader, {'files': identities, 'blas': library, 'fenv': observed}


def after(guard, dependency, contract, counts, reader, before_record):
    identities = check_dependency_files(guard, dependency, contract, counts, 'after')
    library = observed_blas(guard, dependency, counts)
    observed = reader.observe()
    require(identities == before_record['files']
            and json_bytes(library) == json_bytes(before_record['blas'])
            and observed['controls'] == before_record['fenv']['controls'], 'COMPLETE_NUMERIC_CONTROL_AFTER')
    return {'files': identities, 'blas': library, 'fenv': observed,
            'floating_status_flags_recorded_not_required_equal': True,
            'no_rounding_or_exception_control_writes': True}
