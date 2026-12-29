"""Eight bounded learned mass potentials after the original boundary eight.

New numerical profile; not executed or qualified. No clipping/normalization.
Seals record provenance, not adversarial authentication. VJPs differentiate
the real arithmetic expressions, not admission predicates or IEEE rounding.
"""
from dataclasses import dataclass
import numpy as np
import natural400_readout as legacy
from natural400_common import checked, owned, seal, finite_all

PROFILE = "hepta.natural400.learned-mass-readout.v1"
SHAPES = {"potentials": (8, 8, 49), "mix": (8,)}
PARAMETER_WORDS = 3144
MASS_SCALE_BITS = 1074
MASS_UNIT = 1 << MASS_SCALE_BITS
MASS_L1_CAP_UNITS = MASS_UNIT + (MASS_UNIT >> 28)
ACTUAL_FEATURE_LIMIT = 1.0 + 2.0 ** -24
StateWords = legacy.StateWords
state_words = legacy.state_words


@dataclass(frozen=True)
class Owner:
    potentials: np.ndarray
    mix: np.ndarray
    identity: str

    def arrays(self):
        return tuple((name, getattr(self, name)) for name in SHAPES)

    def validate(self):
        for name, shape in SHAPES.items():
            checked(getattr(self, name), shape, "readout " + name)
        if np.any(np.abs(self.potentials) > 1):
            raise ValueError("Readout potentials must lie in [-1,1]")
        if np.any(self.mix < 0) or np.any(self.mix > 1):
            raise ValueError("Readout mixtures must lie in [0,1]")
        if seal(PROFILE + ":owner", self.arrays()) != self.identity:
            raise ValueError("Readout owner words changed")
        return self


def make_owner(potentials, mix):
    checked(potentials, SHAPES["potentials"], "readout potentials")
    checked(mix, SHAPES["mix"], "readout mixtures")
    arrays = owned(potentials), owned(mix)
    return Owner(*arrays, seal(PROFILE + ":owner", zip(SHAPES, arrays))).validate()


def _same_words(a, b, label):
    if (type(a) is not np.ndarray or type(b) is not np.ndarray
            or a.dtype != b.dtype or a.shape != b.shape
            or a.tobytes(order="C") != b.tobytes(order="C")):
        raise ValueError(label + " exact words differ")


def _exact_mass_l1_units(masses):
    """Exact dyadic absolute mass sums, not probability TV distances.

    Every F64 denominator divides 2**1074. The explicit |m|<=2 guard bounds
    decoded numerators and each 49-term accumulator. This extra admission
    never changes any input word.
    """
    n = len(masses)
    checked(masses, (n, 8, 49), "readout retained masses")
    if np.any(np.abs(masses) > 2):
        raise ValueError("Explicit bounded mass-word domain")
    rows = []
    for row in masses:
        cells = []
        for cell in row:
            total = 0
            for value in cell:
                numerator, denominator = float(value).as_integer_ratio()
                if denominator <= 0 or denominator & (denominator - 1):
                    raise ValueError("Binary64 dyadic denominator")
                exponent = denominator.bit_length() - 1
                if exponent > MASS_SCALE_BITS:
                    raise ValueError("Binary64 denominator exceeds fixed scale")
                total += abs(numerator) << (MASS_SCALE_BITS - exponent)
            if total > MASS_L1_CAP_UNITS:
                raise ValueError("Exact cell absolute mass exceeds 1+2^-28")
            cells.append(total)
        rows.append(tuple(cells))
    return tuple(rows)


def _tape_identity(owner, old, masses, learned, output, mass_l1_units):
    return seal(PROFILE + ":tape:" + owner.identity + ":" + old.identity
                + ":" + repr(mass_l1_units),
                (("masses", masses), ("learned", learned), ("output", output)))


@dataclass(frozen=True)
class Tape:
    owner: Owner
    legacy_tape: object
    masses: np.ndarray
    learned: np.ndarray
    output: np.ndarray
    exact_cell_mass_l1_units: tuple
    identity: str

    @property
    def state(self):
        return self.legacy_tape.state

    @property
    def mass_error(self):
        return self.legacy_tape.mass_error

    def validate(self):
        if type(self.owner) is not Owner or type(self.legacy_tape) is not legacy.Tape:
            raise TypeError("Exact learned owner and retained legacy readout")
        self.owner.validate()
        self.legacy_tape.validate()
        n = len(self.state.boundary)
        checked(self.masses, (n, 8, 49), "retained readout masses")
        checked(self.learned, (n, 8), "retained learned features")
        checked(self.output, (n, 16), "retained mixed features")
        _same_words(self.masses[:, :, :40], self.state.active, "Active/mass binding")
        _same_words(self.masses[:, :, 40:48], self.state.age, "FIFO/mass binding")
        _same_words(self.masses[:, :, 48], self.state.escape, "Escape/mass binding")
        _same_words(self.output[:, :8], self.legacy_tape.output[:, :8], "Boundary eight")
        zero = self.owner.mix == 0
        _same_words(self.output[:, 8:][:, zero], self.legacy_tape.output[:, 8:][:, zero],
                    "Zero-mixture legacy endpoint")
        units = self.exact_cell_mass_l1_units
        if (type(units) is not tuple or len(units) != n
                or any(type(row) is not tuple or len(row) != 8
                       or any(type(v) is not int or not 0 <= v <= MASS_L1_CAP_UNITS for v in row)
                       for row in units)):
            raise ValueError("Retained exact mass-L1 admission")
        if np.any(np.abs(self.output) > ACTUAL_FEATURE_LIMIT):
            raise ValueError("Explicit actual F64 feature-margin admission")
        if _tape_identity(self.owner, self.legacy_tape, self.masses, self.learned,
                          self.output, units) != self.identity:
            raise ValueError("Learned readout retained words changed")
        return self


def forward(owner, state):
    if type(owner) is not Owner or type(state) is not StateWords:
        raise TypeError("Exact learned owner and original four-array state")
    owner.validate()
    old_output, old_tape = legacy.forward(state)
    n = len(state.boundary)
    masses = owned(np.concatenate((state.active, state.age, state.escape[:, :, None]), axis=2))
    mass_l1_units = _exact_mass_l1_units(masses)
    # Also computed at lambda=0: the mixture VJP needs this true endpoint.
    learned = owned((masses.reshape(n, 392) @ owner.potentials.reshape(8, 392).T) / 8.0)
    output = np.array(old_output, dtype="<f8", order="C", copy=True)
    for j, weight in enumerate(owner.mix):
        if weight == 0:
            continue  # Exact old F64 words, including signed zero.
        if weight == 1:
            output[:, 8 + j] = learned[:, j]
        else:
            output[:, 8 + j] = ((1.0 - weight) * old_output[:, 8 + j]
                                + weight * learned[:, j])
    output = owned(output)
    finite_all((learned, output))
    tape = Tape(owner, old_tape, masses, learned, output, mass_l1_units,
                _tape_identity(owner, old_tape, masses, learned, output, mass_l1_units))
    tape.validate()
    return output, tape


def pullback(tape, output_bar):
    if type(tape) is not Tape:
        raise TypeError("Exact retained learned readout tape")
    tape.validate()
    n = len(tape.state.boundary)
    checked(output_bar, (n, 16), "learned-readout cotangent")
    owner = tape.owner
    legacy_bar = np.array(output_bar, dtype="<f8", order="C", copy=True)
    legacy_bar[:, 8:] *= 1.0 - owner.mix
    state_bar = legacy.pullback(tape.legacy_tape, legacy_bar)
    weighted = output_bar[:, 8:] * owner.mix
    potential_bar = (weighted.T @ tape.masses.reshape(n, 392)).reshape(8, 8, 49) / 8.0
    mixture_bar = np.sum(output_bar[:, 8:] *
                         (tape.learned - tape.legacy_tape.output[:, 8:]), axis=0)
    if np.any(owner.mix != 0):
        extra = (weighted @ owner.potentials.reshape(8, 392)).reshape(n, 8, 49) / 8.0
        state_bar["active"] += extra[:, :, :40]
        state_bar["age"] += extra[:, :, 40:48]
        state_bar["escape"] += extra[:, :, 48]
    result = {"state": state_bar,
              "weights": {"potentials": potential_bar, "mix": mixture_bar}}
    finite_all(tuple(state_bar.values()) + (potential_bar, mixture_bar))
    return result


def work(tape):
    """Additional mathematical work, not CPU instructions or a fee tariff."""
    if type(tape) is not Tape:
        raise TypeError("Exact learned readout work tape")
    tape.validate()
    n = len(tape.state.boundary)
    interior = int(np.count_nonzero((tape.owner.mix > 0) & (tape.owner.mix < 1)))
    ones = int(np.count_nonzero(tape.owner.mix == 1))
    return {"readout_examples": n, "readout_parameter_words": PARAMETER_WORDS,
            "learned_dot_multiplications": 3136 * n,
            "learned_dot_additions": 3128 * n,
            "learned_scale_divisions": 8 * n,
            "mixture_multiplications": 2 * interior * n,
            "mixture_additions": interior * n,
            "mixture_scalar_complements": interior,
            "mixture_unit_endpoint_copies": ones * n,
            "exact_F64_mass_decodes": 392 * n,
            "exact_absolute_mass_accumulations": 392 * n,
            "quality_tariff_admitted": False,
            "scope": "Additional work; original readout/head/physical work remains."}
