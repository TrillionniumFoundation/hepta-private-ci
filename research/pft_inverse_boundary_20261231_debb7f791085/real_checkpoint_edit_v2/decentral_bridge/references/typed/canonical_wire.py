"""Canonical exact JSON with an expected axis family and admitted context."""
from dataclasses import fields
from fractions import Fraction
import json
import re

import data_axis
import parameter_axis
from contexts import validate_context, digest_id, identifier
from contexts import DATA_CONTEXT_SCHEMA, PARAMETER_CONTEXT_SCHEMA
from limits_work import MAX_BYTES, MAX_BITS, MAX_DIM, MAX_AXIS, MAX_PARTS
from limits_work import ContractError, canonical_bytes, operation
from records import SharedBindings, DataPartition, ParameterPartition
from records import DataContext, ParameterContext, DataNormalStat, ParameterGramianStat
from records import DataPrimalSolution, ParameterDualSolution

INTEGER_TEXT = re.compile(r"(?:0|-?[1-9][0-9]*)\Z")
POSITIVE_TEXT = re.compile(r"[1-9][0-9]*\Z")


def _reject_number(text):
    raise ContractError("JSON floating/nonfinite numbers forbidden")


def _small_integer(text):
    if len(text) > 20:
        raise ContractError("JSON integer length cap")
    return int(text)


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate JSON object key")
        result[key] = value
    return result


def _parse(raw, work):
    work.check(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "wire byte cap/type")
    work.count("wire_parse_attempted")
    work.count("wire_input_bytes", len(raw))
    try:
        obj = json.loads(raw.decode("ascii"), object_pairs_hook=_unique_pairs,
                         parse_int=_small_integer, parse_float=_reject_number,
                         parse_constant=_reject_number)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise ContractError("invalid bounded canonical JSON") from error
    work.check(type(obj) is dict, "wire root must be object")
    work.check(canonical_bytes(obj) == raw, "noncanonical wire spelling")
    work.count("wire_parse_completed")
    return obj


def _keys(obj, expected, work):
    work.check(type(obj) is dict and set(obj) == set(expected), "wire fields")


def _q(value, work):
    work.check(type(value) is list and len(value) == 2
               and all(type(x) is str for x in value), "rational wire pair")
    numerator, denominator = value
    work.check(len(numerator) <= 1235 and len(denominator) <= 1234,
               "rational decimal length cap")
    work.check(INTEGER_TEXT.fullmatch(numerator) is not None
               and POSITIVE_TEXT.fullmatch(denominator) is not None,
               "rational integer spelling")
    n, d = int(numerator), int(denominator)
    work.check(n.bit_length() <= MAX_BITS and d.bit_length() <= MAX_BITS,
               "wire rational bit cap")
    result = Fraction(n, d)
    work.check(result.numerator == n and result.denominator == d,
               "unreduced rational spelling")
    return result


def _vector(value, work, cap=MAX_DIM):
    work.check(type(value) is list and 1 <= len(value) <= cap, "wire vector bound")
    return tuple(_q(x, work) for x in value)


def _matrix(value, work):
    work.check(type(value) is list and 1 <= len(value) <= MAX_DIM, "wire matrix bound")
    return tuple(_vector(row, work) for row in value)


def _ids(value, work, cap=MAX_DIM):
    work.check(type(value) is list and 1 <= len(value) <= cap, "wire identity axis bound")
    for item in value:
        identifier(item, work)
    return tuple(value)


def _contribution_ids(value, work):
    work.check(type(value) is list and 1 <= len(value) <= MAX_PARTS,
               "solution contribution count")
    out = []
    for item in value:
        work.check(type(item) is list and len(item) == 2, "contribution identity pair")
        identifier(item[0], work)
        digest_id(item[1], work)
        out.append(tuple(item))
    return tuple(out)


def decode_context(raw, expected_context_digest, trace):
    with operation(trace, "decode_context") as work:
        digest_id(expected_context_digest, work)
        obj = _parse(raw, work)
        common = {"schema", "binding", "axis"}
        is_data = obj.get("schema") == DATA_CONTEXT_SCHEMA
        if is_data:
            _keys(obj, common | {"data_partitions", "regularizer", "prior_metric",
                                 "prior_point"}, work)
            _keys(obj["axis"], {"kind", "ids"}, work)
            work.check(obj["axis"]["kind"] == "shared-primal-coordinate", "context axis")
            partition_key = "data_partitions"
        else:
            work.check(obj.get("schema") == PARAMETER_CONTEXT_SCHEMA, "context schema")
            _keys(obj, common | {"parameter_partitions", "target"}, work)
            _keys(obj["axis"], {"kind", "ids", "parameter_ids"}, work)
            work.check(obj["axis"]["kind"] == "shared-residual-coordinate", "context axis")
            partition_key = "parameter_partitions"
        _keys(obj["binding"], {x.name for x in fields(SharedBindings)}, work)
        binding = SharedBindings(**obj["binding"])
        raw_parts = obj[partition_key]
        work.check(type(raw_parts) is list and 1 <= len(raw_parts) <= MAX_PARTS,
                   "wire partition bound")
        parts = []
        for item in raw_parts:
            _keys(item, {"tag", "ids", "raw_digest"}, work)
            ids = _ids(item["ids"], work)
            cls = DataPartition if is_data else ParameterPartition
            parts.append(cls(item["tag"], ids, item["raw_digest"]))
        axis = _ids(obj["axis"]["ids"], work)
        if is_data:
            context = DataContext(binding, axis, tuple(parts), _q(obj["regularizer"], work),
                                  _matrix(obj["prior_metric"], work),
                                  _vector(obj["prior_point"], work))
        else:
            context = ParameterContext(
                binding, axis, _ids(obj["axis"]["parameter_ids"], work, MAX_AXIS),
                tuple(parts), _vector(obj["target"], work))
        observed, _, _, _ = validate_context(context, work)
        work.check(observed == expected_context_digest, "admitted bootstrap identity")
        return context


def encode_stat(context, stat, trace):
    with operation(trace, "encode_stat") as work:
        cd, ad, _, _ = validate_context(context, work)
        if type(context) is DataContext:
            data_axis.check_stat(context, stat, work, cd, ad)
            obj = data_axis.stat_object(stat)
        else:
            parameter_axis.check_stat(context, stat, work, cd, ad)
            obj = parameter_axis.stat_object(stat)
        raw = canonical_bytes(obj)
        work.count("wire_output_bytes", len(raw))
        return raw


def decode_stat(context, raw, expected_stat_digest, trace):
    with operation(trace, "decode_stat") as work:
        cd, ad, _, _ = validate_context(context, work)
        digest_id(expected_stat_digest, work)
        obj = _parse(raw, work)
        work.check(work.digest(obj) == expected_stat_digest, "admitted statistic identity")
        common = {"schema", "axis", "context_digest", "axis_digest", "tag", "raw_digest"}
        if type(context) is DataContext:
            _keys(obj, common | {"sample_count", "normal_matrix", "normal_vector",
                                 "constant"}, work)
            work.check(obj["schema"] == data_axis.DATA_STAT_SCHEMA
                       and obj["axis"] == "shared-primal-coordinate", "data wire family")
            stat = DataNormalStat(
                obj["context_digest"], obj["axis_digest"], obj["tag"], obj["raw_digest"],
                obj["sample_count"], _matrix(obj["normal_matrix"], work),
                _vector(obj["normal_vector"], work), _q(obj["constant"], work))
            data_axis.check_stat(context, stat, work, cd, ad)
        else:
            _keys(obj, common | {"parameter_count", "gramian"}, work)
            work.check(obj["schema"] == parameter_axis.PARAMETER_STAT_SCHEMA
                       and obj["axis"] == "shared-residual-coordinate",
                       "parameter wire family")
            stat = ParameterGramianStat(
                obj["context_digest"], obj["axis_digest"], obj["tag"], obj["raw_digest"],
                obj["parameter_count"], _matrix(obj["gramian"], work))
            parameter_axis.check_stat(context, stat, work, cd, ad)
        return stat


def encode_solution(context, contributions, solution, trace):
    with operation(trace, "encode_solution") as work:
        validate_context(context, work)
        if type(context) is DataContext:
            data_axis.verify_solution(context, contributions, solution, work)
            obj = data_axis.solution_object(solution)
        else:
            parameter_axis.verify_solution(context, contributions, solution, work)
            obj = parameter_axis.solution_object(solution)
        raw = canonical_bytes(obj)
        work.count("wire_output_bytes", len(raw))
        return raw


def decode_solution(context, contributions, raw, trace):
    with operation(trace, "decode_solution") as work:
        validate_context(context, work)
        obj = _parse(raw, work)
        common = {"schema", "axis", "context_digest", "axis_digest", "contribution_digests",
                  "rank", "selection_rule"}
        work.check(obj.get("selection_rule") == "rref-free-coordinates-zero",
                   "solution selection rule")
        if type(context) is DataContext:
            _keys(obj, common | {"point", "objective_value"}, work)
            work.check(obj["schema"] == data_axis.DATA_SOLUTION_SCHEMA
                       and obj["axis"] == "shared-primal-coordinate", "data solution family")
            solution = DataPrimalSolution(
                obj["context_digest"], obj["axis_digest"],
                _contribution_ids(obj["contribution_digests"], work),
                _vector(obj["point"], work), obj["rank"], _q(obj["objective_value"], work))
            return data_axis.verify_solution(context, contributions, solution, work)
        _keys(obj, common | {"dual", "energy"}, work)
        work.check(obj["schema"] == parameter_axis.PARAMETER_SOLUTION_SCHEMA
                   and obj["axis"] == "shared-residual-coordinate", "parameter solution family")
        solution = ParameterDualSolution(
            obj["context_digest"], obj["axis_digest"],
            _contribution_ids(obj["contribution_digests"], work),
            _vector(obj["dual"], work), obj["rank"], _q(obj["energy"], work))
        return parameter_axis.verify_solution(context, contributions, solution, work)


def statistic_digest(context, stat, trace):
    """Identity to retain after independent raw-source verification."""
    with operation(trace, "statistic_digest") as work:
        cd, ad, _, _ = validate_context(context, work)
        if type(context) is DataContext:
            data_axis.check_stat(context, stat, work, cd, ad)
            obj = data_axis.stat_object(stat)
        else:
            parameter_axis.check_stat(context, stat, work, cd, ad)
            obj = parameter_axis.stat_object(stat)
        return work.digest(obj)
