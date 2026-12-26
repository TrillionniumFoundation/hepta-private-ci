"""Only three-bit support enters the classification."""
from dataclasses import dataclass
from ..direct_flight.simulator import check

MODES = ("always", "equal", "defer", "forget")


def classify(mode, published, profile, direct):
    check(mode in MODES and 0 <= profile < 3 and 0 <= published < 8 and 0 <= direct < 8,
          "support certificate")
    if mode == "always":
        return None
    if published == direct:
        return "equal"
    if mode in ("defer", "forget") and published and direct == (published | (1 << profile)):
        return "late"
    return None


@dataclass(frozen=True, slots=True)
class Marker:
    key: int
    profile: int
    direct: int
    kind: str

    def word(self):
        check(0 <= self.key < 128 and 0 <= self.profile < 3 and 0 <= self.direct < 8 and
              self.kind in ("equal", "late"), "marker")
        return self.key + (self.direct << 7) + (self.profile << 10) + ((1+(self.kind == "late")) << 12)

    @staticmethod
    def read(word):
        check(0 <= word < 16384, "word")
        if not word:
            return None
        key, direct, profile = word & 127, (word >> 7) & 7, (word >> 10) & 3
        kind = "late" if (word >> 12) == 2 else "equal"
        m = Marker(key, profile, direct, kind)
        check(word == m.word(), "marker code")
        return m
