"""Common-context admission. Axis family is part of the hashed context."""
from dataclasses import fields
import re

from exact_reference import matrix, vector, psd
from limits_work import MAX_DIM, MAX_PARTS, MAX_AXIS
from limits_work import canonical_bytes, matrix_wire, operation, rational_wire, vector_wire
from records import SharedBindings, DataContext, ParameterContext
from records import DataPartition, ParameterPartition

DATA_CONTEXT_SCHEMA = "hepta.cell-stats.data-primal-context.v1"
PARAMETER_CONTEXT_SCHEMA = "hepta.cell-stats.parameter-dual-context.v1"
IDENTIFIER = re.compile(r"[A-Za-z0-9._:-]{1,64}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def identifier(value, work):
    work.check(type(value) is str and IDENTIFIER.fullmatch(value) is not None,
               "identifier syntax")
    return value


def digest_id(value, work):
    work.check(type(value) is str and DIGEST.fullmatch(value) is not None
               and value != "0" * 64, "nonzero digest syntax")
    return value


def axis(value, work, cap=MAX_DIM):
    work.check(type(value) is tuple and 1 <= len(value) <= cap, "axis bound/type")
    for entry in value:
        identifier(entry, work)
    work.check(len(set(value)) == len(value), "duplicate axis identifier")


def binding_object(binding, work):
    work.check(type(binding) is SharedBindings, "exact shared binding type")
    result = {}
    for field in fields(SharedBindings):
        value = getattr(binding, field.name)
        if field.name == "version":
            work.check(type(value) is int and 1 <= value < 2**63, "version")
        else:
            digest_id(value, work)
        result[field.name] = value
    return result


def validate_context(context, work):
    """Returns (canonical context digest, axis digest, canonical tag roster)."""
    work.count("context_validations_attempted")
    work.check(type(context) in (DataContext, ParameterContext), "context family")
    common = binding_object(context.binding, work)
    work.check(type(context.partitions) is tuple
               and 1 <= len(context.partitions) <= MAX_PARTS, "partition roster")
    tags = []
    all_ids = []
    partitions = []
    is_data = type(context) is DataContext
    for item in context.partitions:
        expected = DataPartition if is_data else ParameterPartition
        work.check(type(item) is expected, "partition axis family")
        identifier(item.tag, work)
        digest_id(item.raw_digest, work)
        ids = item.sample_ids if is_data else item.parameter_ids
        axis(ids, work)
        tags.append(item.tag)
        all_ids.extend(ids)
        partitions.append({"tag": item.tag, "ids": list(ids),
                           "raw_digest": item.raw_digest})
    work.check(len(tags) == len(set(tags)), "duplicate partition tag")
    work.check(len(all_ids) == len(set(all_ids)), "overlapping partition identities")
    if is_data:
        axis(context.primal_axis, work)
        n = len(context.primal_axis)
        work.rational(context.regularizer)
        work.check(context.regularizer >= 0, "negative regularizer")
        matrix(context.prior_metric, n, n, work)
        psd(context.prior_metric, work)
        vector(context.prior_point, n, work)
        axis_object = {"kind": "shared-primal-coordinate", "ids": list(context.primal_axis)}
        obj = {"schema": DATA_CONTEXT_SCHEMA, "binding": common,
               "axis": axis_object, "data_partitions": partitions,
               "regularizer": rational_wire(context.regularizer),
               "prior_metric": matrix_wire(context.prior_metric),
               "prior_point": vector_wire(context.prior_point)}
    else:
        axis(context.residual_axis, work)
        axis(context.parameter_axis, work, cap=MAX_AXIS)
        work.check(tuple(all_ids) == context.parameter_axis,
                   "parameter blocks must exactly partition ordered global axis")
        vector(context.target, len(context.residual_axis), work)
        axis_object = {"kind": "shared-residual-coordinate",
                       "ids": list(context.residual_axis),
                       "parameter_ids": list(context.parameter_axis)}
        obj = {"schema": PARAMETER_CONTEXT_SCHEMA, "binding": common,
               "axis": axis_object, "parameter_partitions": partitions,
               "target": vector_wire(context.target)}
    context_digest = work.digest(obj)
    axis_digest = work.digest(axis_object)
    work.count("context_validations_completed")
    return context_digest, axis_digest, tuple(tags), obj


def context_bytes(context, trace):
    with operation(trace, "context_bytes") as work:
        _, _, _, obj = validate_context(context, work)
        raw = canonical_bytes(obj)
        work.count("context_bytes_returned", len(raw))
        return raw


def partition(context, tag, work):
    identifier(tag, work)
    matches = [item for item in context.partitions if item.tag == tag]
    work.check(len(matches) == 1, "unknown partition tag")
    return matches[0]


def ordered_contributions(context, contributions, expected_type, work):
    work.check(type(contributions) is tuple
               and len(contributions) == len(context.partitions),
               "complete contribution tuple required")
    tags = []
    by_tag = {}
    for contribution in contributions:
        work.check(type(contribution) is expected_type, "statistic family mismatch")
        identifier(contribution.tag, work)
        tags.append(contribution.tag)
        by_tag[contribution.tag] = contribution
    work.check(len(set(tags)) == len(tags), "duplicate contribution")
    expected_tags = tuple(item.tag for item in context.partitions)
    work.check(set(tags) == set(expected_tags), "incomplete/foreign contribution roster")
    return tuple(by_tag[tag] for tag in expected_tags)


def contribution_id_tuple(value, count, work):
    work.check(type(value) is tuple and len(value) == count, "contribution identity tuple")
    for item in value:
        work.check(type(item) is tuple and len(item) == 2, "contribution identity pair")
        identifier(item[0], work)
        digest_id(item[1], work)
