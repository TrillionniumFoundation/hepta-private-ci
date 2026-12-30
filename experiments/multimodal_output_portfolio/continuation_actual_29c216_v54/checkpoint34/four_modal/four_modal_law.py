"""Exact four-modality joint event law; source-only until separately executed.

The text/audio two-coordinate marginal is exactly the original kappa=-1/2
law. The five additional pair coefficients are -1/16. This module supplies
integer probabilities and deterministic classification, not a learned actor,
physical transition, entropy source, or HIA implementation.
"""
from dataclasses import dataclass

MODALITIES = ('text', 'audio', 'image', 'video')
PAIRS = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
COEFFICIENT_NUMERATORS = (-8, -1, -1, -1, -1, -1)
COEFFICIENT_DENOMINATOR = 16
M = 1 << 56
LOW = 1 << 52
HIGH = 15 << 52
DENOMINATOR_BITS = 340
DENOMINATOR = 1 << DENOMINATOR_BITS
MASK64 = (1 << 64) - 1
# Lexicographic bit order: text first, then audio, image, video.
ATOMS = tuple(tuple((index >> (3-j)) & 1 for j in range(4)) for index in range(16))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def decode_word(word):
    require(type(word) is bytes and len(word) == 8, 'One complete binary64 little-endian word')
    bits = int.from_bytes(word, 'little')
    exponent = (bits >> 52) & 0x7ff
    require(bits >> 63 == 0 and 1019 <= exponent <= 1022, 'Positive bounded probability exponent')
    m = ((1 << 52) | (bits & ((1 << 52)-1))) << (exponent-1019)
    require(LOW <= m <= HIGH, 'Probability in [1/16,15/16]')
    return m


def limbs384(value):
    require(type(value) is int and 0 <= value < (1 << 384), 'Unsigned 384-bit integer')
    return tuple((value >> (64*j)) & MASK64 for j in range(6))


def words384(words):
    require(type(words) is tuple and len(words) == 6
            and all(type(x) is int and 0 <= x <= MASK64 for x in words), 'Six unsigned 64-bit words')
    return sum(x << (64*j) for j, x in enumerate(words))


def less384(left, right):
    require(type(left) is tuple and type(right) is tuple and len(left) == len(right) == 6,
            'Six-limb comparison operands')
    require(all(type(x) is int and 0 <= x <= MASK64 for x in left+right), 'Unsigned comparison limbs')
    for j in (5, 4, 3, 2, 1, 0):
        if left[j] != right[j]:
            return left[j] < right[j]
    return False


def _integer_weights(grid):
    require(type(grid) is tuple and len(grid) == 4
            and all(type(x) is int and LOW <= x <= HIGH for x in grid), 'Four admitted integer grid points')
    result = []
    for atom in ATOMS:
        base = 1
        centered = []
        for bit, m in zip(atom, grid):
            base *= m if bit else M-m
            centered.append(bit*M-m)
        correction = 16*M*M
        for (i, j), coefficient in zip(PAIRS, COEFFICIENT_NUMERATORS):
            correction += coefficient*centered[i]*centered[j]
        require(0 < correction < (1 << 117), 'Positive signed-128 correction bound')
        weight = base*correction
        require(0 < weight < DENOMINATOR, 'Strict atom probability support')
        result.append(weight)
    weights = tuple(result)
    require(sum(weights) == DENOMINATOR, 'Exact total probability')
    for j in range(4):
        require(sum(w for atom, w in zip(ATOMS, weights) if atom[j]) == grid[j]*(1 << 284),
                'Exact single-modality marginal')
    return weights


@dataclass(frozen=True)
class FourModalLaw:
    input_words: tuple
    grid: tuple
    weights: tuple
    thresholds: tuple

    def check(self):
        require(type(self.input_words) is tuple and len(self.input_words) == 4, 'Four original words')
        require(type(self.grid) is tuple and len(self.grid) == 4
                and all(type(x) is int for x in self.grid), 'Exact integer grid fields')
        require(tuple(decode_word(w) for w in self.input_words) == self.grid, 'Original-word/grid identity')
        expected = _integer_weights(self.grid)
        require(type(self.weights) is tuple and all(type(w) is int for w in self.weights)
                and self.weights == expected, 'Exact complete integer weights')
        total = 0
        thresholds = []
        for w in expected[:-1]:
            total += w
            thresholds.append(limbs384(total))
        require(type(self.thresholds) is tuple and self.thresholds == tuple(thresholds), 'Exact 15 thresholds')
        # Reject equality tricks from Python numeric subtypes in stored limbs.
        for row in self.thresholds:
            words384(row)
        return self


def from_words(input_words):
    require(type(input_words) is tuple and len(input_words) == 4, 'Four ordered probability words')
    grid = tuple(decode_word(w) for w in input_words)
    weights = _integer_weights(grid)
    total = 0
    thresholds = []
    for w in weights[:-1]:
        total += w
        thresholds.append(limbs384(total))
    return FourModalLaw(input_words, grid, weights, tuple(thresholds)).check()


def classify_uniform340(law, integer):
    require(type(law) is FourModalLaw, 'Exact four-modality law')
    law.check()
    require(type(integer) is int and 0 <= integer < DENOMINATOR, 'A supplied bounded 340-bit integer')
    value = limbs384(integer)
    for j, threshold in enumerate(law.thresholds):
        if less384(value, threshold):
            return j
    return 15


def classify_six_words(law, words):
    # The tuple must be jointly uniform conditional on visible history and
    # current law; six separately uniform marginals are not enough.
    return classify_uniform340(law, words384(words) & (DENOMINATOR-1))


def descriptor(law):
    law.check()
    return {'schema': 'ndu.four-modal-joint-law.ta-preserving.v1',
            'modalities': MODALITIES, 'input_f64le': tuple(w.hex() for w in law.input_words),
            'grid_decimal': tuple(str(x) for x in law.grid), 'atoms': ATOMS,
            'pair_indices': PAIRS, 'coefficient_numerators': COEFFICIENT_NUMERATORS,
            'coefficient_denominator': COEFFICIENT_DENOMINATOR,
            'denominator_bits': DENOMINATOR_BITS,
            'weights_decimal': tuple(str(w) for w in law.weights),
            'threshold_u64le_hex': tuple(tuple(format(x, '016x') for x in row) for row in law.thresholds),
            'original_text_audio_marginal_preserved': True,
            'randomness_created': False, 'physical_transition_executed': False,
            'full_multimodal_training_claim': False, 'HIA_execution_claim': False}
