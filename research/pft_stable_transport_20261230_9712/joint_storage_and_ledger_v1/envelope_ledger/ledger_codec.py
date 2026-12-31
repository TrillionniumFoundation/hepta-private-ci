"""Strict decoding with canonical rational strings and retained partial traces."""
from dataclasses import fields
from fractions import Fraction as F
from affine_exact import Budget, Work, Segment, Rejected, BudgetRejected
from ledger_model import Context, Addition, Removal, State, validate_context, validate_tag
from envelope_ledger import operation, require_context, validate_addition, validate_state


def shape(value,keys,label):
    if type(value) is not dict or set(value)!=set(keys):
        raise Rejected(label+' has unknown or missing fields')


def budget_object(data):
    shape(data,[f.name for f in fields(Budget)],'budget')
    return Budget(**data)


def read_fraction(data,w):
    w.begin('rational_decode')
    if type(data) is not list or len(data)!=2 or any(type(x) is not str for x in data):
        raise Rejected('rational encoding must be [numerator_string,denominator_string]')
    if any(not x or len(x)>w.budget.max_fraction_bits//3+5 for x in data):
        raise BudgetRejected('rational text length cap exceeded')
    try:n,d=(int(x,10) for x in data)
    except ValueError as exc:raise Rejected('invalid rational integer string') from exc
    if str(n)!=data[0] or str(d)!=data[1] or d<=0:
        raise Rejected('rational integer strings are not canonical')
    q=F(n,d)
    if q.numerator!=n or q.denominator!=d:
        raise Rejected('rational pair is not reduced')
    w.fraction(q)
    w.end('rational_decode')
    return q


def read_context(data,w):
    shape(data,('identities','rows','domain','budget'),'context')
    budget=budget_object(data['budget'])
    if type(data['identities']) is not dict:raise Rejected('context identities must be an object')
    if type(data['rows']) is not list or len(data['rows'])>budget.max_columns:
        raise BudgetRejected('decoded row count cap exceeded')
    if type(data['domain']) is not list or len(data['domain'])!=2:
        raise Rejected('two closed-domain endpoints required')
    context=Context(tuple(sorted(data['identities'].items())),tuple(data['rows']),
                    tuple(read_fraction(x,w) for x in data['domain']),budget)
    validate_context(context,w)
    return context


def read_columns(data,context,w,segment_cap):
    if type(data) is not list or len(data)!=len(context.rows):
        raise Rejected('decoded column count mismatch')
    columns=[]
    for column in data:
        if type(column) is not list or not 1<=len(column)<=segment_cap:
            raise BudgetRejected('decoded segment count cap exceeded')
        parsed=[]
        for segment in column:
            if type(segment) is not list or len(segment)!=4:
                raise Rejected('segment needs start,end,alpha,beta')
            parsed.append(Segment(*(read_fraction(x,w) for x in segment)))
        columns.append(tuple(parsed))
    return tuple(columns)


def read_addition(payload,context,w):
    shape(payload,('tag','origin','raw_sha256','columns'),'addition payload')
    addition=Addition(context,payload['tag'],payload['origin'],payload['raw_sha256'],
        read_columns(payload['columns'],context,w,w.budget.max_batch_segments_per_column))
    validate_addition(context,addition,w)
    return addition


def restore_message(data,context,*,trace=None):
    def calculate(w):
        shape(data,('schema','context','kind','payload'),'message')
        if data['schema']!='hepta.affine-ledger.message.v1':raise Rejected('unknown message schema')
        incoming=read_context(data['context'],w)
        require_context(context,incoming,w)
        if data['kind']=='add':return read_addition(data['payload'],context,w)
        if data['kind']=='remove':
            shape(data['payload'],('tag',),'removal payload')
            tag=data['payload']['tag'];validate_tag(tag,w.budget,w)
            return Removal(context,tag)
        raise Rejected('unknown message kind; individual-line deletion is unsupported')
    return operation(context,trace,'restore_message',calculate)


def restore_state(data,*,expected_context=None,trace=None):
    if trace is not None and (type(trace) is not dict or trace):raise Rejected('empty trace required')
    target={} if trace is None else trace
    target.update(api='restore_state',status='running',completed=False)
    w=Work(expected_context.budget if type(expected_context) is Context else Budget(),target)
    try:
        shape(data,('schema','context','additions','tombstones','visible'),'state')
        if data['schema']!='hepta.affine-ledger.state.v1':raise Rejected('unknown state schema')
        if expected_context is None:
            shape(data['context'],('identities','rows','domain','budget'),'context')
            w.budget=budget_object(data['context']['budget'])
        context=read_context(data['context'],w)
        if expected_context is not None:require_context(expected_context,context,w)
        if type(data['additions']) is not list or len(data['additions'])>w.budget.max_additions:
            raise BudgetRejected('decoded permanent addition cap exceeded')
        if type(data['tombstones']) is not list or len(data['tombstones'])>w.budget.max_tombstones:
            raise BudgetRejected('decoded permanent tombstone cap exceeded')
        additions=tuple(read_addition(x,context,w) for x in data['additions'])
        tombstones=tuple(data['tombstones'])
        visible=read_columns(data['visible'],context,w,w.budget.max_global_segments_per_column)
        state=State(context,additions,tombstones,visible)
        validate_state(state,w)
        target.update(status='completed',completed=True)
        return state
    except BaseException as exc:
        target.update(status='rejected',error_type=type(exc).__name__,error=str(exc))
        raise


def restore_query(data,context,*,trace=None):
    return operation(context,trace,'restore_query',lambda w:read_fraction(data,w))
