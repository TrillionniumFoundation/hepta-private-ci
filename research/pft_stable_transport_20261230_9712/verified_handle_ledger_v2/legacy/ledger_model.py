"""Immutable ledger types and unambiguous JSON encodings; no file or network I/O."""
from dataclasses import asdict, dataclass
from fractions import Fraction as F
import hashlib
import json
import re
from affine_exact import Budget, Rejected, BudgetRejected, Segment, validate_domain

IDENTITY_KEYS=frozenset(('parent_sha256','field_layout_sha256','basis_sha256',
    'constraint_mapping_sha256','threshold_sha256','source_version_sha256',
    'storage_semantics_sha256','strict_audit_sha256','u_semantics_sha256',
    'coefficient_semantics_sha256'))


@dataclass(frozen=True, slots=True)
class Context:
    identities: tuple
    rows: tuple
    domain: tuple
    budget: Budget


@dataclass(frozen=True, slots=True)
class Addition:
    context: Context
    tag: str
    origin: str
    raw_sha256: str
    columns: tuple


@dataclass(frozen=True, slots=True)
class Removal:
    context: Context
    tag: str


@dataclass(frozen=True, slots=True)
class State:
    context: Context
    additions: tuple
    tombstones: tuple
    visible: tuple


def canonical_json(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')


def rational_wire(x):
    return [str(x.numerator),str(x.denominator)]


def segment_wire(segment):
    return [rational_wire(getattr(segment,key)) for key in ('start','end','alpha','beta')]


def columns_wire(columns):
    return [[segment_wire(segment) for segment in column] for column in columns]


def context_wire(context):
    return dict(identities=dict(context.identities),rows=list(context.rows),
                domain=[rational_wire(x) for x in context.domain],budget=asdict(context.budget))


def addition_payload(addition):
    return dict(tag=addition.tag,origin=addition.origin,raw_sha256=addition.raw_sha256,
                columns=columns_wire(addition.columns))


def message_wire(message):
    result=dict(schema='hepta.affine-ledger.message.v1',context=context_wire(message.context))
    if type(message) is Addition:result.update(kind='add',payload=addition_payload(message))
    elif type(message) is Removal:result.update(kind='remove',payload={'tag':message.tag})
    else:raise Rejected('unknown message type')
    return result


def state_wire(state):
    return dict(schema='hepta.affine-ledger.state.v1',context=context_wire(state.context),
                additions=[addition_payload(x) for x in state.additions],
                tombstones=list(state.tombstones),visible=columns_wire(state.visible))


def state_digest(state):
    return hashlib.sha256(canonical_json(state_wire(state))).hexdigest()


def validate_sha(value):
    if type(value) is not str or re.fullmatch('[0-9a-f]{64}',value) is None:
        raise Rejected('lowercase SHA256 identity required')


def validate_tag(value,budget,w):
    w.begin('tag_validation')
    if type(value) is not str or not 1<=len(value)<=budget.max_tag_bytes or re.fullmatch('[A-Za-z0-9_.:-]+',value) is None:
        raise Rejected('invalid immutable tag or origin')
    w.end('tag_validation')


def validate_context(context,w):
    w.begin('context_validation')
    if type(context) is not Context or type(context.budget) is not Budget:
        raise Rejected('typed fixed Context required')
    ids=context.identities
    if type(ids) is not tuple or len(ids)!=len(IDENTITY_KEYS):
        raise Rejected('complete context identity tuple required')
    if any(type(pair) is not tuple or len(pair)!=2 for pair in ids):
        raise Rejected('malformed context identity pair')
    if tuple(sorted(ids))!=ids or {x[0] for x in ids}!=IDENTITY_KEYS:
        raise Rejected('context identity keys must be complete and canonical')
    for key,value in ids:
        w.begin('identity_validation');validate_sha(value);w.end('identity_validation')
    if type(context.rows) is not tuple or not 1<=len(context.rows)<=context.budget.max_columns:
        raise BudgetRejected('selected-row count cap exceeded')
    if any(type(row) is not int or not 0<=row<2**31 for row in context.rows) or len(set(context.rows))!=len(context.rows):
        raise Rejected('selected rows must be unique nonnegative integer identities')
    validate_domain(context.domain,w)
    w.end('context_validation')


def payload_bytes(addition,w):
    w.begin('payload_encoding')
    data=canonical_json(message_wire(addition))
    w.counts['encoded_payload_bytes']+=len(data)
    if len(data)>w.budget.max_payload_bytes:
        raise BudgetRejected('encoded payload byte cap exceeded')
    w.end('payload_encoding')
    return data


def checked_state_bytes(state,w):
    w.begin('state_encoding')
    data=canonical_json(state_wire(state))
    w.counts['encoded_state_bytes']+=len(data)
    if len(data)>w.budget.max_state_bytes:
        raise BudgetRejected('encoded retained-state byte cap exceeded')
    w.end('state_encoding')
    return data
