"""Qualification accounting; not an estimate of machine instruction cost."""
LIMITS = {
    'fixture_cases': 28, 'fixture_nodes': 100000,
    'fixture_fraction_constructions': 10000, 'fixture_float_constructions': 1,
    'update_calls': 28, 'reference_cases': 8, 'checks': 8192,
    'integer_parses': 5000, 'integer_additions': 4096,
    'integer_multiplications': 8192, 'integer_divisions': 8192,
    'integer_gcd_calls': 4096, 'integer_comparisons': 32768,
    'reference_pair_reads': 8192, 'reference_pair_reductions': 512,
    'wire_serializations': 1024, 'wire_serialized_bytes': 16777216,
    'wire_hashes': 1024, 'wire_hashed_bytes': 16777216,
}
CORE_CAPS = {
    'coefficient_checks': 8200, 'canonical_gcd_calls': 8200,
    'fraction_copies': 8200, 'zero_constructions': 256,
    'fraction_additions': 9496, 'fraction_multiplications': 1024,
    'fraction_divisions': 128, 'normalization_checks': 82,
    'support_checks': 16, 'serializations': 7, 'serialized_bytes': 4194304,
    'hash_calls': 6, 'hash_bytes': 3145728, 'maximum_result_bits': 131072,
}
AGGREGATE_EXPECTED = {
    'coefficient_checks': 8270, 'canonical_gcd_calls': 8266,
    'fraction_copies': 8266, 'zero_constructions': 295,
    'fraction_additions': 9629, 'fraction_multiplications': 1057,
    'fraction_divisions': 145, 'normalization_checks': 120,
    'support_checks': 28, 'serializations': 58, 'hash_calls': 58,
}
CASE_IDS = tuple('P%02d' % n for n in range(1, 9)) + tuple(
    'R%02d' % n for n in range(1, 21))
MAX_FILE_BYTES = 2097152
MAX_OUTPUT_BYTES = 33554432
MAX_FILES = 128
RESERVED_FINAL_BYTES = 2097152
REFERENCE_BITS = 256


class QualificationFailure(RuntimeError):
    pass


class Budget:
    def __init__(self, clock):
        self.clock = clock
        self.values = {key: 0 for key in LIMITS}
        self.values['maximum_reference_integer_bits'] = 0

    def charge(self, key, amount=1):
        self.clock.check()
        if type(amount) is not int or amount < 0:
            raise QualificationFailure('INVALID_ACCOUNTING_AMOUNT')
        self.values[key] += amount
        if self.values[key] > LIMITS[key]:
            raise QualificationFailure('QUALIFICATION_WORK_LIMIT:' + key)

    def integer(self, value):
        if type(value) is not int:
            raise QualificationFailure('REFERENCE_INTEGER_REQUIRED')
        size = abs(value).bit_length()
        self.values['maximum_reference_integer_bits'] = max(
            size, self.values['maximum_reference_integer_bits'])
        if size > REFERENCE_BITS:
            raise QualificationFailure('REFERENCE_INTEGER_BITS')
        return value

    def require(self, condition, label):
        self.charge('checks')
        if condition is not True:
            raise QualificationFailure(label)
        return True

    def snapshot(self):
        return dict(self.values)
