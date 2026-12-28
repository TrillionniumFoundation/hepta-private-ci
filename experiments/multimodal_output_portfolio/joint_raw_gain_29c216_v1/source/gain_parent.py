"""Full physical/raw parent with a derived, word-bound readout cache."""
import numpy as np
import natural400_learned_composed as composed
import natural400_media as media
import learned_mass_readout as readout
from natural400_common import checked, owned, seal
import gain_contract as C


def state_arrays(state):
    return tuple(getattr(state, name) for name in C.STATE_NAMES)


def same(a, b, label):
    if (type(a) is not np.ndarray or type(b) is not np.ndarray or
            a.dtype != b.dtype or a.shape != b.shape or a.tobytes() != b.tobytes()):
        raise ValueError(label + ': original words differ')


def identity(parent):
    meta = (C.PROFILE, parent['base_identity'], parent['packet_identity'],
        parent['origin_owner_identity'], parent['origin_node_identity'],
        parent['origin_path'], parent['composed'].identity, parent['kind'])
    arrays = tuple(zip(C.STATE_NAMES, state_arrays(parent['state'])))
    arrays += tuple(('raw%d' % m, a) for m, a in enumerate(parent['raws']))
    arrays += tuple(('output%d' % m, a) for m, a in enumerate(parent['outputs']))
    return seal('joint-raw-gain-parent:' + repr(meta), arrays)


def validate(base, packet, parent):
    if type(parent) is not dict or parent.get('profile') != C.PROFILE:
        raise TypeError('Explicit joint raw-gain parent')
    base.validate(); media.validate_packet(packet)
    if type(parent['state']) is not readout.StateWords:
        raise TypeError('Complete original full400 StateWords')
    parent['state'].validate()
    composed.validate(base.head_owner, base.readout_weights, parent['composed'])
    if parent['base_identity'] != base.identity or parent['packet_identity'] != packet.identity:
        raise ValueError('Same original base and observation')
    for name in C.STATE_NAMES:
        same(getattr(parent['state'], name), getattr(parent['composed'].readout_tape.state, name),
             'Parent physical/cache ' + name)
    if (type(parent['raws']) is not tuple or type(parent['outputs']) is not tuple or
            len(parent['raws']) != 4 or len(parent['outputs']) != 4):
        raise ValueError('Four complete persistent raw/output blocks')
    for m, shape in enumerate(C.SHAPES):
        checked(parent['raws'][m], shape, 'parent raw'); checked(parent['outputs'][m], shape, 'parent output')
        if np.any(np.abs(parent['raws'][m]) > 256) or (m and np.any(np.abs(parent['outputs'][m]) > 1)):
            raise ValueError('Original bounded raw/output domain, no clipping')
    same(parent['raws'][0], parent['outputs'][0], 'Unactivated text raw')
    if parent['identity'] != identity(parent):
        raise ValueError('Current parent words/cache/provenance changed')
    return parent


def from_h2_node(base, packet, node):
    """Caller first admits the actual fixed warmup with old h2_engine."""
    parent = {'profile': C.PROFILE, 'base_identity': base.identity, 'packet_identity': packet.identity,
        'origin_owner_identity': node['actuator_identity'], 'origin_node_identity': node['identity'],
        'origin_path': node['path'], 'kind': 'retained-fixed-one-edge-warmup',
        'state': node['composed'].readout_tape.state, 'composed': node['composed'],
        'raws': tuple(owned(a) for a in node['raw']['raws']),
        'outputs': tuple(owned(a) for a in node['raw']['outputs'])}
    for name, a in zip(C.STATE_NAMES, node['state'].arrays()):
        same(a, getattr(parent['state'], name), 'Actual warmup state ' + name)
    parent['identity'] = identity(parent)
    return validate(base, packet, parent)


def with_boundary(base, packet, parent, boundary, *, invoke):
    """Ambient state endpoint; cache recomputed once, persistent raw kept fixed."""
    validate(base, packet, parent)
    state = invoke('gain.parent.endpoint.state_words', readout.state_words, boundary,
                   parent['state'].active, parent['state'].age, parent['state'].escape)
    cache = invoke('gain.parent.endpoint.composed', composed.forward, base.head_owner,
                   base.readout_weights, state)
    result = dict(parent, state=state, composed=cache, kind='fixed-physical-direction-endpoint')
    result['identity'] = identity(result)
    return result


def with_raw(base, packet, parent, directions, step, *, retain):
    """Only declared raw coordinates change; no inverse tanh reconstruction."""
    validate(base, packet, parent)
    if type(directions) is not tuple or len(directions) != 4:
        raise TypeError('Four complete fixed raw directions')
    raws = []; outputs = []; partial = {'raws': raws, 'outputs': outputs}
    try:
        for m, shape in enumerate(C.SHAPES):
            checked(directions[m], shape, 'raw boundary direction')
            r = np.array(parent['raws'][m], copy=True)
            o = np.array(parent['outputs'][m], copy=True)
            changed = directions[m] != 0
            r[changed] = r[changed] + step * directions[m][changed]
            r = owned(r)
            if m == 0: o = np.array(r, copy=True)
            else: o[changed] = np.tanh(r[changed])
            raws.append(r); outputs.append(owned(o))
    except BaseException as exc:
        try: retain('gain.raw_endpoint.failed_prefix', dict(partial, error=repr(exc)))
        except BaseException as secondary: exc.add_note('Raw prefix retention also failed: '+repr(secondary))
        raise
    result = dict(parent, raws=tuple(raws), outputs=tuple(outputs), kind='fixed-raw-direction-endpoint')
    result['identity'] = identity(result)
    return result
