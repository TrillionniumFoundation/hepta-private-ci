"""Exact rational propagation, conditional on supplied joint-law and fee bounds."""
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Profile:
    box: Fraction
    rho: Fraction
    lam: Fraction
    beta: Fraction
    fee_cap: Fraction


@dataclass(frozen=True)
class LeafError:
    error: Fraction | None


@dataclass(frozen=True)
class BranchError:
    children: tuple
    law_tv: Fraction | None
    fee_difference: Fraction | None


def rational(value, label, bits=1024):
    if (type(value) is not Fraction or abs(value.numerator).bit_length() > bits
            or value.denominator.bit_length() > bits):
        raise TypeError(label + ": bounded exact Fraction required")
    return value


def checked(value):
    return rational(value, "derived bound", 32768)


def constants(profile):
    if type(profile) is not Profile:
        raise TypeError("exact Profile required")
    m, rho, lam, beta, fee = (rational(x, "profile") for x in
        (profile.box, profile.rho, profile.lam, profile.beta, profile.fee_cap))
    if not (m > 0 and rho > lam >= 0 and beta >= 0 and beta * m <= 1
            and 0 <= fee <= (rho - lam) * m):
        raise ValueError("profile does not prove the common invariant root box")
    return 1 / (1 + rho - lam), m + beta * m * m / 2


def optional_bound(value, maximum, label):
    if value is None:
        return None
    value = rational(value, label, 32768)
    if not 0 <= value <= maximum:
        raise ValueError(label + ": out of declared range")
    return value


def propagate(profile, nodes, *, checkpoint):
    """Missing quantitative inputs stay unknown; range-only bounds remain separate."""
    a, c = constants(profile)
    if not callable(checkpoint) or type(nodes) is not tuple or not 1 <= len(nodes) <= 257:
        raise TypeError("shared checkpoint and bounded tuple DAG required")
    checkpoint()
    values, unknown, records, edges = [], [], [], 0
    for index, node in enumerate(nodes):
        checkpoint()
        if type(node) is LeafError:
            value = optional_bound(node.error, profile.box, "leaf error")
            missing = (("leaf", index),) if value is None else ()
            children = ()
        elif type(node) is BranchError:
            children = node.children
            if (type(children) is not tuple or not 1 <= len(children) <= 256
                    or any(type(i) is not int or not 0 <= i < index for i in children)
                    or len(set(children)) != len(children)):
                raise ValueError("ordered distinct complete child axis required")
            edges += len(children)
            if edges > 512:
                raise ValueError("DAG edge cap")
            law = optional_bound(node.law_tv, Fraction(1), "joint law TV")
            fee = optional_bound(node.fee_difference, profile.fee_cap, "fee difference")
            missing_set = {item for i in children for item in unknown[i]}
            if law is None:
                missing_set.add(("law", index))
            if fee is None:
                missing_set.add(("fee", index))
            missing = tuple(sorted(missing_set))
            if missing:
                value = None
            else:
                raw = checked(a * (max(values[i] for i in children) + c * law + fee))
                value = min(profile.box, raw)
        else:
            raise TypeError("exact LeafError or BranchError required")
        values.append(value); unknown.append(missing)
        records.append(dict(index=index, bound=value, unknown_sources=missing,
                            conditional_range_only_bound=profile.box, children=children))
    seen, pending = set(), [len(nodes) - 1]
    while pending:
        checkpoint()
        index = pending.pop()
        if index not in seen:
            seen.add(index)
            if type(nodes[index]) is BranchError:
                pending.extend(nodes[index].children)
    if len(seen) != len(nodes):
        raise ValueError("all declared nodes must reach the root")
    checkpoint()
    return dict(root_bound=values[-1], nodes=tuple(records),
        unknown_sources=unknown[-1], contraction=a, law_coefficient=c,
        conditional_range_only_bound=profile.box,
        semantics="CONDITIONAL_ON_VALID_INPUT_LAW_FEE_AND_LEAF_BOUNDS",
        sampling_confidence_computed=False, real_world_calibration_verified=False)


def regret_bound(profile, intervals, errors, selected, *, checkpoint):
    """Finite complete catalog only; selected lower is never replaced by max lower."""
    constants(profile)
    if (not callable(checkpoint) or type(intervals) is not tuple
            or not 1 <= len(intervals) <= 4096 or type(errors) is not tuple
            or len(errors) != len(intervals) or type(selected) is not int
            or not 0 <= selected < len(intervals)):
        raise TypeError("complete bounded finite catalog, selected index and checkpoint required")
    rows, missing = [], []
    for index, (interval, error) in enumerate(zip(intervals, errors)):
        checkpoint()
        if type(interval) is not tuple or len(interval) != 2:
            raise TypeError("exact lower/upper tuple required")
        lo, hi = (rational(x, "computed value interval") for x in interval)
        if not -profile.box <= lo <= hi <= 0:
            raise ValueError("ordered interval inside the common value box required")
        error = optional_bound(error, profile.box, "value error")
        rows.append((lo, hi, error))
        if error is None:
            missing.append(index)
    if missing:
        bound, raw = None, None
    else:
        raw = checked(max(hi + error for lo, hi, error in rows)
                      - (rows[selected][0] - rows[selected][2]))
        bound = min(profile.box, raw)
    checkpoint()
    return dict(bound=bound, untruncated_bound=raw, selected=selected,
        selected_computed_lower=rows[selected][0], unknown_candidates=tuple(missing),
        conditional_range_only_bound=profile.box, complete_finite_catalog_required=True,
        continuous_action_extension=False, real_world_calibration_verified=False)
