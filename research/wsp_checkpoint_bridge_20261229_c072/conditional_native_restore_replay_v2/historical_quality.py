"""Known historical replay only: bind frozen CPU outputs and call the existing ELF."""
import ctypes
import math
import os
import platform
import struct
import sys

from replay_support import CANDIDATE_SHA, CHILD_SHA, INPUTS, MAX64, require

KNOWN_HISTORICAL_REPLAY = True
ARITY = {'price_row_first': 6, 'price_row_finish': 5,
         'price_group_begin': 2, 'price_group_add': 2, 'price_quality_decide': 2}
GROUP_NAMES = ['child', 'unprotected_direct_guarded_ball']


def bind_history(documents, protocol):
    fixture = documents['KNOWN_PRICE_FIXTURE.json']
    result = documents['FULL_CPU_RESULT.json']
    declaration = documents['FULL_CPU_PROTOCOL.json']
    execution = documents['FULL_CPU_EXECUTION.json']
    qualification = documents['HIA_QUALIFICATION.json']
    build = documents['HIA_BUILD_RECEIPT.json']
    hia_protocol = documents['HIA_PROTOCOL.json']
    pins = protocol['input_files']
    for original, staged in [('RESULT.public.json', 'FULL_CPU_RESULT.json'),
                             ('PROTOCOL.declared.public.json', 'FULL_CPU_PROTOCOL.json'),
                             ('EXECUTION.public.json', 'FULL_CPU_EXECUTION.json')]:
        require(fixture['source_sha256'][original] == pins[staged]['sha256'], 'FIXTURE_SOURCE_BINDING')
    require(fixture['child_sha256'] == CHILD_SHA and fixture['candidate_sha256'] == CANDIDATE_SHA,
            'FIXTURE_MODEL_BINDING')
    require(fixture['rows'] == 3 and fixture['classes'] == 7 and fixture['order_index'] == 0 and
            fixture['measurement_indices'] == [0, 15, 31] and
            fixture['all_seven_contiguous_candidates_valid'] is True and
            fixture['all_historical_TRAIN_and_selection_exposed'] is True,
            'FIXED_HISTORICAL_PANEL_REQUIRED')
    require(result['status'] == 'PASS_FIXED_SCIENTIFIC_MATRIX' and
            result['protocol_sha256'] == pins['FULL_CPU_PROTOCOL.json']['sha256'] and
            result['all_rows_historical_TRAIN_and_selection_exposed'] is True,
            'CPU_RESULT_STATUS_OR_BINDING')
    require(result['forward_counts'] == {'ACT': 36, 'PRICE': 36, 'cached_downstream': 30,
            'encoder': 6, 'original_full_child': 6} and declaration['measurement_indices'] == [0, 15, 31] and
            declaration['orders'][0] == list(range(7)), 'ORIGINAL_CPU_PANEL_AND_COUNTERS')
    require(execution['result']['sha256'] == pins['FULL_CPU_RESULT.json']['sha256'] and
            execution['protocol_sha256'] == pins['FULL_CPU_PROTOCOL.json']['sha256'] and
            execution['scientific_execution_attempts'] == 1 and
            execution['terminal']['state'] == 'succeeded' and
            execution['terminal']['exit_code'] == 0 and
            execution['terminal']['output_durable'] is True, 'CPU_EXECUTION_RECEIPT_BINDING')
    configurations = {entry['id']: entry for entry in declaration['configurations']}
    require(len(configurations) == len(declaration['configurations']) == 6 and
            configurations['child']['sha256'] == CHILD_SHA and
            configurations[GROUP_NAMES[1]]['sha256'] == CANDIDATE_SHA,
            'CPU_CONFIGURATION_BINDING')
    require(hia_protocol['public_abi'] == ARITY and
            qualification['result'] == 'PASS_FROZEN_NUMERICAL_COMPONENT' and
            qualification['native_hia_executed'] is True and
            qualification['artifact_sha256'] == pins['HIA_LIBRARY.so']['sha256'] and
            qualification['protocol_sha256'] == pins['HIA_PROTOCOL.json']['sha256'] and
            qualification['build_receipt_sha256'] == pins['HIA_BUILD_RECEIPT.json']['sha256'] and
            qualification['source_sha256'] == pins['HIA_SOURCE.hepta']['sha256'] and
            qualification['driver_sha256'] == pins['HIA_QUALIFY.py']['sha256'] and
            qualification['object_sha256'] == pins['HIA_OBJECT.o']['sha256'] and
            qualification['known_real_fixture']['fixture_sha256'] == pins['KNOWN_PRICE_FIXTURE.json']['sha256'] and
            qualification['known_real_fixture']['source_result_sha256'] == pins['FULL_CPU_RESULT.json']['sha256'] and
            hia_protocol['source_files_sha256']['KNOWN_PRICE_FIXTURE.json'] == pins['KNOWN_PRICE_FIXTURE.json']['sha256'],
            'ORIGINAL_HIA_QUALIFICATION_BINDING')
    require(build['artifact_sha256'] == pins['HIA_LIBRARY.so']['sha256'] and
            build['object_sha256'] == pins['HIA_OBJECT.o']['sha256'] and
            sorted(build['exports']) == sorted(ARITY), 'ORIGINAL_HIA_BUILD_BINDING')
    for name in GROUP_NAMES:
        records = sorted([r for r in result['records'] if r['configuration'] == name and
                          r['order_index'] == 0], key=lambda r: r['measurement_index'])
        require([r['measurement_index'] for r in records] == [0, 15, 31], 'FIXED_RECORD_SELECTION')
        rows = fixture['groups'][name]
        require(len(rows) == 3 and [r['label'] for r in rows] == [3, 3, 1], 'FIXED_LABEL_SEQUENCE')
        for record, row in zip(records, rows):
            require(record['measurement_index'] == row['measurement_index'] and
                    record['target_semantic_class'] == row['label'] and
                    record['slot_to_semantic'] == list(range(7)) and
                    record['raw_slot_logits'] == row['logits_decimal'] and
                    record['logits_sha256'] == row['original_record_logits_sha256'] and
                    record['correct'] is row['original_record_correct'], 'ROW_IDENTITY_BINDING')
            require(type(row['label']) is int and 0 <= row['label'] < 7 and
                    len(row['logits_u32']) == len(row['logits_decimal']) == 7,
                    'ROW_SHAPE_OR_LABEL')
            for value, word in zip(row['logits_decimal'], row['logits_u32']):
                require(type(value) is float and math.isfinite(value) and type(word) is int and
                        0 <= word <= 0xffffffff, 'FINITE_F32_WORD_REQUIRED')
                raw = struct.pack('<f', value)
                back = struct.unpack('<f', raw)[0]
                require(back == value and math.copysign(1, back) == math.copysign(1, value) and
                        struct.unpack('<I', raw)[0] == word, 'EXACT_LOGIT_WORD_BINDING')
    return fixture


def elf_inventory(raw):
    require(len(raw) >= 64 and raw[:7] == b'\x7fELF\x02\x01\x01', 'ELF64_LE_REQUIRED')
    header = struct.unpack_from('<HHIQQQIHHHHHH', raw, 16)
    etype, machine, version, _, _, section_at, _, ehsize, _, _, section_size, count, _ = header
    require((etype, machine, version, ehsize, section_size) == (3, 62, 1, 64, 64) and
            0 < count <= 4096 and section_at + count * 64 <= len(raw), 'ELF_HEADER_CONTRACT')
    sections = [struct.unpack_from('<IIQQQQIIQQ', raw, section_at + i * 64) for i in range(count)]
    dynamic = [s for s in sections if s[1] == 11]
    require(len(dynamic) == 1, 'ONE_DYNAMIC_SYMBOL_TABLE_REQUIRED')
    table = dynamic[0]
    require(table[9] == 24 and table[5] % 24 == 0 and table[6] < count, 'DYNAMIC_SYMBOL_LAYOUT')
    strings = sections[table[6]]
    require(strings[1] == 3 and strings[4] + strings[5] <= len(raw) and
            table[4] + table[5] <= len(raw), 'ELF_TABLE_BOUNDS')
    names = raw[strings[4]:strings[4] + strings[5]]
    exports, imports = [], []
    for at in range(table[4], table[4] + table[5], 24):
        name_at, info, _, section, _, _ = struct.unpack_from('<IBBHQQ', raw, at)
        require(name_at < len(names), 'ELF_SYMBOL_STRING_BOUNDS')
        end = names.find(b'\0', name_at)
        require(end >= name_at, 'ELF_SYMBOL_STRING_TERMINATOR')
        name = names[name_at:end].decode('ascii')
        if name and info >> 4 in (1, 2):
            if section == 0:
                imports.append(name)
            else:
                require(info & 15 == 2, 'FUNCTION_EXPORT_REQUIRED')
                exports.append(name)
    require(sorted(exports) == sorted(ARITY) and imports == ['abort'], 'EXACT_ELF_EXPORT_IMPORT_SET')
    return {'format': 'ELF64', 'machine': machine, 'kind': 'ET_DYN',
            'exports': sorted(exports), 'imports': imports,
            'abi_arities_bound_by_original_source_and_qualification': ARITY}


class HistoricalHIA:
    def __init__(self, journal):
        require(platform.system() == 'Linux' and platform.machine() == 'x86_64' and
                sys.byteorder == 'little' and ctypes.sizeof(ctypes.c_void_p) == 8 and
                ctypes.sizeof(ctypes.c_long) == ctypes.sizeof(ctypes.c_uint64) == 8,
                'QUALIFIED_LINUX_X86_64_LP64_ABI_REQUIRED')
        self.inventory = elf_inventory((INPUTS / 'HIA_LIBRARY.so').read_bytes())
        self.library = ctypes.CDLL(str(INPUTS / 'HIA_LIBRARY.so'), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        self.functions = {}
        for name, arity in ARITY.items():
            function = getattr(self.library, name)
            function.argtypes = [ctypes.c_uint64] * arity
            function.restype = ctypes.c_uint64
            self.functions[name] = function
        self.journal = journal
        self.counts = {name: 0 for name in ARITY}
        self.total = 0

    def call(self, name, *args):
        require(name in ARITY and len(args) == ARITY[name] and self.total < 15 and
                all(type(x) is int and 0 <= x <= MAX64 for x in args), 'BOUNDED_SCALAR_ABI_CALL')
        self.total += 1
        self.counts[name] += 1
        self.journal.event('hia_abi_dispatched', call_number=self.total, function=name,
                           arguments_hex=[f'{x:016x}' for x in args])
        word = int(self.functions[name](*args))
        self.journal.event('hia_abi_returned', call_number=self.total, function=name,
                           word_hex=f'{word:016x}')
        return word

    def evaluate(self, fixture):
        groups = []
        for name in GROUP_NAMES:
            group = self.call('price_group_begin', 3, 7)
            require(group != MAX64, 'HIA_REJECTED_DECLARED_GROUP')
            for row in fixture['groups'][name]:
                words = row['logits_u32'] + [0]
                pairs = [words[i] | (words[i + 1] << 32) for i in range(0, 8, 2)]
                state = self.call('price_row_first', 7, row['label'], *pairs)
                require(state != MAX64, 'HIA_REJECTED_BOUND_FINITE_ROW')
                group = self.call('price_group_add', group, state)
                require(group != MAX64, 'HIA_REJECTED_BOUND_ROW_AGGREGATION')
            groups.append(group)
        word = self.call('price_quality_decide', *groups)
        result = {'word_hex': f'{word:016x}', 'status': word & 255,
                  'child_correct': (word >> 8) & 255, 'candidate_correct': (word >> 16) & 255,
                  'rows': (word >> 24) & 255, 'classes': (word >> 32) & 255,
                  'group_words_hex': [f'{x:016x}' for x in groups],
                  'abi_calls': self.total, 'abi_call_counts': dict(self.counts)}
        self.journal.event('quality_decision', **result)
        require(self.total == 15 and self.counts == {'price_row_first': 6, 'price_row_finish': 0,
                'price_group_begin': 2, 'price_group_add': 6, 'price_quality_decide': 1},
                'EXACT_FROZEN_CALL_MATRIX_REQUIRED')
        if word == 2:
            result['structurally_valid'] = False
        else:
            result['structurally_valid'] = (word >> 40 == 0 and result['status'] in (0, 1) and
                result['rows'] == 3 and result['classes'] == 7 and
                0 <= result['child_correct'] <= 3 and 0 <= result['candidate_correct'] <= 3 and
                (result['status'] == 1) == (result['candidate_correct'] > result['child_correct']))
        return result
