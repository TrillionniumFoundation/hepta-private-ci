"""Exact bounded metadata grammar for the inherited readback return only.

No model/codec/array/float is accepted here. Container types, mapping order,
all scalar values and every alias are checked; current observed zero aliases
is not silently generalized to future reports.
"""
import hashlib
import json

CLASS_NAMES = frozenset(('initial_walsh_field.Owner', 'initial_walsh_field.Tape', 'learned_mass_readout.Owner', 'learned_mass_readout.Tape', 'memory_codec.Memory', 'modal_actuators.OutputState', 'modal_actuators.Owner', 'modal_execution.Frame', 'natural400_adaptive_actor_core.Owner', 'natural400_heads.HeadOwner', 'natural400_heads.HeadTape', 'natural400_input.Tape', 'natural400_input.Weights', 'natural400_kernel.FrozenInnovationKernel', 'natural400_kernel.SignalStep', 'natural400_learned_composed.Tape', 'natural400_media.ObservedPacket', 'natural400_readout.StateWords', 'natural400_readout.Tape', 'ndu_weighted_driver.Coefficients', 'ndu_weighted_driver.ContinuationBox', 'qvi_batch.Rollout', 'qvi_batch.State', 'qvi_batch.Step', 'text_block.BlockOwner', 'text_block.BlockTape', 'visible_modal_critic.Owner'))

REPORTS_PER_PAGE = 64
MAX_REPORTS = 32768
PAGE_NODE_BYTES = 1 << 20
ROOT_KEYS = {'passed', 'reports', 'complete_external_graphs',
    'complete_dense_tuple_contents', 'logical_captures', 'model_or_codec_replays', 'live_constructors'}
TYPED_KEYS = {'passed', 'visits', 'nodes', 'alias_refs', 'arrays', 'array_bytes',
    'bytes_values', 'byte_value_bytes', 'max_depth', 'mapping_keys', 'class_counts',
    'full_typed_graph_checked', 'numerical_replay_calls', 'live_classes_restored'}
DENSE_KEYS = {'passed', 'instances', 'expanded_scalar_words', 'inert_containers',
    'visits', 'tuple_aliases_preserved', 'live_constructors', 'numerical_replay_calls'}


def uint(v):
    if type(v) is not int or not 0 <= v < 1 << 63:
        raise ValueError('Exact bounded original metadata integer')


def typed(v):
    if type(v) is not dict or set(v) != TYPED_KEYS:
        raise ValueError('Complete inherited typed readback return')
    for k in ('passed', 'full_typed_graph_checked'):
        if v[k] is not True: raise ValueError('Original typed readback success required')
    for k in TYPED_KEYS - {'passed', 'full_typed_graph_checked', 'class_counts'}: uint(v[k])
    if v['numerical_replay_calls'] != 0 or v['live_classes_restored'] != 0:
        raise ValueError('No numerical or live-constructor replay')
    counts = v['class_counts']
    if type(counts) is not dict or not set(counts) <= CLASS_NAMES:
        raise ValueError('Bounded complete original class counts')
    for name, count in counts.items():
        if type(name) is not str or not 1 <= len(name.encode('utf-8')) <= 128:
            raise ValueError('Complete bounded class name')
        uint(count)


def report(v):
    if type(v) is not dict: raise TypeError('Original report is a mapping')
    if 'dense_tuple' in v:
        if set(v) != {'dense_tuple', 'kind', 'count', 'raw_bytes', 'complete_word_readback'}:
            raise ValueError('Full original dense-content report')
        if (type(v['dense_tuple']) is not str or len(v['dense_tuple']) > 128
                or v['kind'] not in ('i64-le','f64-le') or v['complete_word_readback'] is not True):
            raise ValueError('Exact dense-content metadata')
        uint(v['count']); uint(v['raw_bytes']); return 'dense_tuple'
    if 'stencil' in v:
        if set(v) != {'stencil', 'typed'} or type(v['stencil']) is not str or len(v['stencil']) > 128:
            raise ValueError('Full original stencil report')
        typed(v['typed']); return 'stencil'
    if set(v) != {'entry', 'typed', 'stencil_instances', 'dense_tuple_expansion'}:
        raise ValueError('Full original capture report')
    uint(v['entry']); uint(v['stencil_instances']); typed(v['typed'])
    d = v['dense_tuple_expansion']
    if type(d) is not dict or set(d) != DENSE_KEYS:
        raise ValueError('Full original dense-expansion report')
    if d['passed'] is not True or d['tuple_aliases_preserved'] is not True:
        raise ValueError('Original alias/word readback required')
    for k in DENSE_KEYS - {'passed', 'tuple_aliases_preserved'}: uint(d[k])
    if d['live_constructors'] != 0 or d['numerical_replay_calls'] != 0:
        raise ValueError('No live/number replay in readback report')
    return 'entry'


def validate(value):
    if type(value) is not dict or set(value) != ROOT_KEYS or type(value['reports']) is not tuple:
        raise ValueError('Exact original full readback schema and tuple')
    if value['passed'] is not True or value['model_or_codec_replays'] != 0 or value['live_constructors'] != 0:
        raise ValueError('Complete original inert readback, not scientific replay')
    for k in ROOT_KEYS - {'passed', 'reports'}: uint(value[k])
    rows = value['reports']
    if not 1 <= len(rows) <= MAX_REPORTS: raise ValueError('Fixed 32768-report envelope')
    seen = {id(value), id(rows)}
    def walk(v):
        if type(v) is dict:
            if id(v) in seen: raise ValueError('Cross-report or repeated metadata container is not admitted')
            seen.add(id(v))
            for k, x in v.items():
                if type(k) is not str: raise ValueError('Exact string metadata keys')
                walk(x)
        elif v is None or type(v) in (str, int, bool): pass
        else: raise TypeError('No omitted list/tuple/array/float/opaque metadata')
    kinds = {'dense_tuple': [], 'stencil': [], 'entry': []}
    order = []
    for item in rows:
        kind = report(item); walk(item); kinds[kind].append(item[kind]); order.append(kind)
    nd, ns, ne = map(len, (kinds['dense_tuple'], kinds['stencil'], kinds['entry']))
    if (order != ['dense_tuple']*nd + ['stencil']*ns + ['entry']*ne
            or kinds['dense_tuple'] != sorted(set(kinds['dense_tuple']))
            or kinds['stencil'] != sorted(set(kinds['stencil']))
            or kinds['entry'] != list(range(1, ne+1))
            or (nd, ns, ne) != (value['complete_dense_tuple_contents'],
                               value['complete_external_graphs'], value['logical_captures'])):
        raise ValueError('Every original report and exact inherited order/count')
    return {'dense_tuple': nd, 'stencil': ns, 'entry': ne, 'container_aliases': 0}


def shape(value):
    """Exact mm4_typed scalar/container node text; no operator evaluations.

    Its canonical compact JSON is inherited verbatim for this restricted
    primitive grammar. Graph IDs never occur in node lines.
    """
    memo = {}; active = set(); digest = hashlib.sha256(); node_bytes = visits = depth_max = 0
    def walk(v, depth):
        nonlocal node_bytes, visits, depth_max
        visits += 1; depth_max = max(depth_max, depth)
        if visits > 16000000 or depth > 128: raise ValueError('Original typed metadata visits/depth')
        if v is None or type(v) is bool: return v
        if type(v) is int: uint(v); return v
        if type(v) is str:
            if len(v.encode('utf-8')) > 256: raise ValueError('Bounded metadata scalar text')
            return v
        if type(v) not in (dict, tuple, list): raise TypeError('Pure metadata container subset only')
        token = id(v)
        if token in active: raise ValueError('No cyclic report metadata')
        if token in memo: return {'ref': memo[token]}
        if len(memo) >= 1000000: raise ValueError('Original typed node count')
        number = len(memo); memo[token] = number; active.add(token)
        items = ([[walk(k,depth+1),walk(x,depth+1)] for k,x in v.items()]
                 if type(v) is dict else [walk(x,depth+1) for x in v])
        raw = (json.dumps({'id':number,'kind':type(v).__name__,'items':items},
            ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode('utf-8')
        digest.update(raw); node_bytes += len(raw); active.remove(token); return {'ref':number}
    walk(value,0)
    return {'node_bytes':node_bytes,'nodes':len(memo),'visits':visits,'max_depth':depth_max,
            'node_lines_sha256':digest.hexdigest()}


def page_shape(value):
    result = shape(value)
    if result['node_bytes'] > PAGE_NODE_BYTES or result['nodes'] > 32700:
        raise ValueError('Each fixed metadata page must fit original envelope with margin')
    return result
