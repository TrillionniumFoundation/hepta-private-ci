"""Exact immutable batch additions and permanent tag tombstones."""
from fractions import Fraction as F
import hashlib
from affine_exact import Budget, Work, Line, Segment, Rejected, BudgetRejected
from affine_exact import canonical_envelope, sorted_unique_lines, evaluate
from ledger_model import (Context, Addition, Removal, State, validate_context,
    validate_tag, validate_sha, canonical_json, rational_wire, payload_bytes,
    checked_state_bytes)


class ContextRejected(Rejected):
    pass


class ConflictRejected(Rejected):
    pass


def operation(context,trace,name,calculate):
    if trace is not None and (type(trace) is not dict or trace):
        raise Rejected('trace must be None or an empty ordinary dict')
    target={} if trace is None else trace
    target.update(api=name,status='running',completed=False)
    budget=context.budget if type(context) is Context and type(context.budget) is Budget else Budget()
    work=Work(budget,target)
    try:
        validate_context(context,work)
        result=calculate(work)
        target.update(status='completed',completed=True)
        return result
    except BaseException as exc:
        target.update(status='rejected',error_type=type(exc).__name__,error=str(exc))
        raise


def require_context(expected,received,w):
    w.begin('context_match')
    if expected!=received:
        raise ContextRejected('fixed context mismatch; exact conversion requires a new context')
    w.end('context_match')


def prepare_batch(context,tag,origin,raw_columns,*,trace=None):
    def calculate(w):
        validate_tag(tag,w.budget,w);validate_tag(origin,w.budget,w)
        if type(raw_columns) not in (tuple,list) or len(raw_columns)!=len(context.rows):
            raise Rejected('raw batch must have exactly the fixed selected columns')
        unique=tuple(sorted_unique_lines(lines,w,w.budget.max_batch_lines_per_column) for lines in raw_columns)
        w.begin('raw_commitment')
        raw=canonical_json([[[rational_wire(line.alpha),rational_wire(line.beta)] for line in col] for col in unique])
        w.counts['encoded_raw_bytes']+=len(raw)
        if len(raw)>w.budget.max_raw_bytes:raise BudgetRejected('canonical raw input byte cap exceeded')
        digest=hashlib.sha256(raw).hexdigest()
        w.end('raw_commitment')
        columns=tuple(canonical_envelope(lines,context.domain,w,
            w.budget.max_batch_lines_per_column,w.budget.max_batch_segments_per_column) for lines in unique)
        addition=Addition(context,tag,origin,digest,columns)
        payload_bytes(addition,w)
        return addition
    return operation(context,trace,'prepare_batch',calculate)


def validate_addition(context,addition,w):
    w.begin('addition_validation')
    if type(addition) is not Addition:raise Rejected('immutable Addition required')
    require_context(context,addition.context,w)
    validate_tag(addition.tag,w.budget,w);validate_tag(addition.origin,w.budget,w)
    validate_sha(addition.raw_sha256)
    if type(addition.columns) is not tuple or len(addition.columns)!=len(context.rows):
        raise Rejected('batch column count mismatch')
    for column in addition.columns:
        if type(column) is not tuple or not 1<=len(column)<=w.budget.max_batch_segments_per_column:
            raise BudgetRejected('batch canonical segment cap exceeded')
        lines=[]
        for segment in column:
            if type(segment) is not Segment:raise Rejected('immutable Segment required')
            for x in (segment.start,segment.end,segment.alpha,segment.beta):w.fraction(x)
            lines.append(Line(segment.alpha,segment.beta))
        canonical=canonical_envelope(lines,context.domain,w,w.budget.max_batch_segments_per_column,
                                     w.budget.max_batch_segments_per_column)
        if canonical!=column:raise Rejected('noncanonical or incomplete batch envelope')
    payload_bytes(addition,w)
    w.end('addition_validation')


def assemble(context,additions,tombstones,w):
    w.begin('state_assembly')
    if len(additions)>w.budget.max_additions:raise BudgetRejected('permanent addition history cap exceeded')
    if len(tombstones)>w.budget.max_tombstones:raise BudgetRejected('permanent tombstone cap exceeded')
    ordered=tuple(additions[tag] for tag in sorted(additions))
    removed=tuple(sorted(tombstones))
    active=tuple(batch for batch in ordered if batch.tag not in tombstones)
    visible=[]
    for j in range(len(context.rows)):
        lines=[]
        for batch in active:
            w.begin('active_batch_column')
            if len(lines)+len(batch.columns[j])>w.budget.max_union_lines_per_column:
                raise BudgetRejected('union input line cap exceeded')
            lines.extend(Line(segment.alpha,segment.beta) for segment in batch.columns[j])
            w.end('active_batch_column')
        visible.append(canonical_envelope(lines,context.domain,w,
            w.budget.max_union_lines_per_column,w.budget.max_global_segments_per_column))
    result=State(context,ordered,removed,tuple(visible))
    checked_state_bytes(result,w)
    w.counts.update(active_batches=len(active),additions_retained=len(ordered),tombstones_retained=len(removed))
    w.end('state_assembly')
    return result


def validate_state(state,w):
    w.begin('state_validation')
    if type(state) is not State:raise Rejected('immutable State required')
    validate_context(state.context,w)
    if type(state.additions) is not tuple or len(state.additions)>w.budget.max_additions:
        raise BudgetRejected('invalid retained addition history')
    additions={}
    for addition in state.additions:
        validate_addition(state.context,addition,w)
        if addition.tag in additions:raise Rejected('duplicate tag in retained state')
        additions[addition.tag]=addition
    if tuple(additions)!=tuple(sorted(additions)):raise Rejected('retained additions are not canonical')
    tombs=state.tombstones
    if type(tombs) is not tuple or len(tombs)>w.budget.max_tombstones:
        raise BudgetRejected('invalid permanent tombstones')
    for tag in tombs:validate_tag(tag,w.budget,w)
    if tuple(sorted(set(tombs)))!=tombs:raise Rejected('tombstones are not a canonical set')
    recomputed=assemble(state.context,additions,set(tombs),w)
    if recomputed!=state:raise Rejected('stored visible cache does not match retained batches')
    w.end('state_validation')


def empty(context,*,trace=None):
    return operation(context,trace,'empty',lambda w:assemble(context,{},set(),w))


def apply(state,message,*,trace=None):
    context=state.context
    def calculate(w):
        if type(message) not in (Addition,Removal):raise Rejected('unsupported message type')
        require_context(context,message.context,w)
        validate_state(state,w)
        adds={batch.tag:batch for batch in state.additions}
        removes=set(state.tombstones)
        if type(message) is Addition:
            validate_addition(context,message,w)
            w.begin('tag_conflict_check')
            if message.tag in adds:
                if adds[message.tag]!=message:raise ConflictRejected('same tag has a different immutable payload')
                w.end('tag_conflict_check')
                return state
            w.end('tag_conflict_check')
            adds[message.tag]=message
        elif type(message) is Removal:
            validate_tag(message.tag,w.budget,w)
            if message.tag in removes:return state
            removes.add(message.tag)
        else:raise Rejected('only immutable batch additions and whole-tag removals are supported')
        return assemble(context,adds,removes,w)
    return operation(context,trace,'apply',calculate)


def join(left,right,*,trace=None):
    context=left.context
    def calculate(w):
        require_context(context,right.context,w)
        validate_state(left,w);validate_state(right,w)
        adds={batch.tag:batch for batch in left.additions}
        for batch in right.additions:
            w.begin('tag_conflict_check')
            if batch.tag in adds and adds[batch.tag]!=batch:
                raise ConflictRejected('join has conflicting immutable payloads for one tag')
            adds[batch.tag]=batch
            w.end('tag_conflict_check')
        return assemble(context,adds,set(left.tombstones)|set(right.tombstones),w)
    return operation(context,trace,'join',calculate)


def query(state,u,*,trace=None):
    def calculate(w):
        validate_state(state,w)
        return tuple(evaluate(column,state.context.domain,u,w) for column in state.visible)
    return operation(state.context,trace,'query',calculate)
