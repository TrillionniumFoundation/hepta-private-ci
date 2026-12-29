"""Exact support functions of a binary probability interval."""
from dataclasses import dataclass
from fractions import Fraction as F
from robust_contracts import ProbabilityBand, rational


@dataclass(frozen=True)
class UpperBackup:
    moment: F
    worst_probability_plus: F
    endpoint_moments: tuple


def upper_backup(band, branch_values):
    if type(band) is not ProbabilityBand or len(branch_values) != 2:
        raise ValueError("Checked binary interval and two branch values required")
    values = []
    for possible, value in zip(band.possible, branch_values):
        if possible:
            if value is None:
                raise ValueError("A possibly positive branch lacks its promised moment")
            values.append(rational(value, "weighted child promise", positive=True))
        else:
            if value is not None:
                raise ValueError("A universally impossible branch must remain absent")
            values.append(None)
    rows = []
    for plus in band.endpoints:
        moment = rational(sum((p*v for p, v in zip((1-plus, plus), values)
                               if v is not None), F(0)), "robust composed moment", positive=True)
        rows.append((plus, moment))
    worst = max(rows, key=lambda row: row[1])
    return UpperBackup(worst[1], worst[0], tuple(rows))
