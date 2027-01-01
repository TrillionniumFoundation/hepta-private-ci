"""Explicit outward RHS compression and bounded access to the pinned real H."""
from fractions import Fraction

from variance_history_types import Band, ZERO, require, wire
from r381_general_h_bridge import enclose_h, inverse_enclosure
from nonlinear_history_types import inside, local_spec, slope_bounds

MAX_H_CALLS = 256
MAX_GRID_OPERATIONS = 256000000


def _height(value):
    return max(abs(value.numerator).bit_length(), value.denominator.bit_length())


class HAccess:
    def __init__(self, profile, arithmetic, journal):
        self.profile = profile
        self.arithmetic = arithmetic
        self.journal = journal
        journal.update(h_calls=[], rhs_compressions=[], h_entered=0,
                       h_returned=0, h_grid_operations_known=0,
                       h_calls_without_final_work=0)

    def compress(self, rhs, label, force=False):
        """Retain exact endpoints; no silent 512-bit truncation."""
        row = dict(label=label, status="STARTED", original=wire(rhs),
                   grid_bits=self.profile.rhs_grid_bits, force=force)
        self.journal["rhs_compressions"].append(row)
        a = self.arithmetic
        a.q(rhs.lo)
        a.q(rhs.hi)
        require(rhs.lo <= rhs.hi, "ordered exact RHS")
        needed = force or max(_height(rhs.lo), _height(rhs.hi)) > 512
        if needed:
            scale = 1 << self.profile.rhs_grid_bits
            low_n = a.integer(rhs.lo.numerator * scale)
            high_n = a.integer(rhs.hi.numerator * scale)
            lo = a.q(Fraction(low_n // rhs.lo.denominator, scale))
            hi = a.q(Fraction(-((-high_n) // rhs.hi.denominator), scale))
            result = Band(lo, hi)
        else:
            result = rhs
        error = (a.sub(rhs.lo, result.lo), a.sub(result.hi, rhs.hi))
        require(ZERO <= error[0] and ZERO <= error[1],
                "outward RHS compression sign")
        if needed:
            unit = Fraction(1, 1 << self.profile.rhs_grid_bits)
            require(error[0] < unit and error[1] < unit,
                    "outward RHS compression error budget")
        require(max(_height(result.lo), _height(result.hi)) <= 512,
                "compressed RHS still exceeds H admission")
        row.update(status="COMPLETE", compressed=wire(result),
                   endpoint_outward_errors=wire(error), applied=needed)
        return result

    def _failure(self, row, error, field):
        try:
            row.update(status="FAILED")
            row[field] = dict(type=type(error).__name__, message=str(error))
        except BaseException as secondary:
            try:
                error.add_note("H-call prefix also failed: " + type(secondary).__name__)
            except BaseException:
                pass

    def _call(self, mode, spec, arguments, bits, label):
        row = dict(index=len(self.journal["h_calls"]), label=label,
                   mode=mode, status="STARTED", entered=False, returned=False,
                   h_journal={}, first_error=None, accounting_error=None)
        self.journal["h_calls"].append(row)
        require(self.journal["h_entered"] < MAX_H_CALLS, "nonlinear H call cap")
        row["entered"] = True
        self.journal["h_entered"] += 1
        primary = None
        try:
            if mode == "POINT":
                result = enclose_h(spec, arguments[0], bits, row["h_journal"])
            else:
                result = inverse_enclosure(spec, arguments[0], arguments[1],
                                           bits, row["h_journal"])
            row["returned"] = True
            self.journal["h_returned"] += 1
            row["status"] = "COMPLETE"
        except BaseException as error:
            primary = error
            self._failure(row, error, "first_error")
            raise
        finally:
            try:
                work = row["h_journal"].get("work")
                if work is None:
                    self.journal["h_calls_without_final_work"] += 1
                else:
                    grid = work["grid"]
                    if grid is not None:
                        self.journal["h_grid_operations_known"] += grid["operations"]
                    require(self.journal["h_grid_operations_known"] <=
                            MAX_GRID_OPERATIONS, "aggregate H grid work cap")
            except BaseException as error:
                self._failure(row, error, "accounting_error")
                if primary is None:
                    raise
                try:
                    primary.add_note("H accounting also failed: " + type(error).__name__)
                except BaseException:
                    pass
        return result

    def domain(self, domain, label):
        spec = local_spec(self.profile, domain)
        lower = self._call("POINT", spec, (domain.lo,),
                           self.profile.domain_point_bits, label + ".LOW")
        upper = self._call("POINT", spec, (domain.hi,),
                           self.profile.domain_point_bits, label + ".HIGH")
        return dict(domain=domain, spec=spec,
                    lower_h=Band(*lower["interval"]), upper_h=Band(*upper["interval"]),
                    slopes=slope_bounds(self.profile, domain))

    def certify_rhs(self, rhs, domain_record, label):
        rounded = self.compress(rhs, label + ".COARSE", force=True)
        require(domain_record["lower_h"].hi <= rounded.lo <= rounded.hi <=
                domain_record["upper_h"].lo, "whole-action H root domain not certified")
        return rounded

    def invert(self, rhs, domain_record, coarse, label):
        require(inside(rhs, coarse), "backup RHS outside admitted coarse envelope")
        rounded = self.compress(rhs, label + ".ACTUAL")
        require(inside(rounded, coarse), "compressed RHS outside admitted coarse envelope")
        result = self._call(
            "INVERSE", domain_record["spec"], (rounded.lo, rounded.hi),
            self.profile.inverse_bits, label)
        bracket = Band(*result["bracket"])
        require(inside(bracket, domain_record["domain"]), "H result outside node domain")
        return bracket
