"""Phase A registered numeric state and supported graph-change accounting.

Direct snapshots compare values rather than hashes. The candidate-only context
also records registration, public routing attributes, and mutable writes to
registered tensors, including changes later restored. This is accounting for
supported cooperating Python/PyTorch patches, not a Python security boundary.
"""
from __future__ import annotations

import contextlib
import math
import types

import torch
from torch import nn
from torch.utils._python_dispatch import TorchDispatchMode

VERSION = 'phase-a-state-20261206-2'
_MISSING = object()
_ROUTE_WORDS = ('mask', 'route', 'routing', 'connect', 'permutation', 'indices')
_MASK_CONFIG_FIELDS = ('is_causal', 'is_decoder', '_attn_implementation', '_attn_implementation_internal')


def _kind(value):
    return type(value).__module__ + '.' + type(value).__qualname__


def _scalar(value):
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    return value


def _attribute(value):
    if value is _MISSING:
        return ('absent',)
    if value is None or isinstance(value, (bool, int, float, str)):
        return ('scalar', _scalar(value))
    if isinstance(value, torch.Tensor):
        return ('tensor', value.detach().cpu().clone())
    if isinstance(value, (tuple, list)):
        return (_kind(value), tuple(_attribute(item) for item in value))
    if isinstance(value, dict):
        return ('dict', tuple((str(key), _attribute(item)) for key, item in value.items()))
    if isinstance(value, (torch.dtype, torch.device)):
        return (_kind(value), str(value))
    if isinstance(value, types.MethodType):
        return ('method', id(value.__func__), id(value.__self__))
    if callable(value):
        return ('callable', id(value))
    return ('object', _kind(value), id(value))


def _metadata_annotation(value):
    """Only the actual FrozenFeatures provenance annotation is metadata.

    Registered tensors are accounted separately. Tensor-valued or executable
    attributes are never classified as annotation-only provenance.
    """
    if value is None or isinstance(value, (bool, int, float, str)):
        return True
    if isinstance(value, (tuple, list)):
        return all(_metadata_annotation(item) for item in value)
    if isinstance(value, dict):
        return all(isinstance(key, (str, int)) and _metadata_annotation(item) for key, item in value.items())
    return False


def _provenance_owner(module):
    # FrozenFeatures uses this attribute solely for source/version annotations.
    # Other model classes retain the conservative public-attribute accounting.
    return any(cls.__name__ == 'FrozenFeatures' for cls in type(module).__mro__)


def _mask_config(config):
    """Explicit supported HF mask fields, not arbitrary object introspection."""
    result = {}
    for name in _MASK_CONFIG_FIELDS:
        if isinstance(config, dict):
            if name in config:
                result[name] = _attribute(config[name])
        else:
            try:
                result[name] = _attribute(getattr(config, name))
            except AttributeError:
                pass
    return result


def _equal(left, right):
    if isinstance(left, torch.Tensor) or isinstance(right, torch.Tensor):
        return isinstance(left, torch.Tensor) and isinstance(right, torch.Tensor) and left.dtype == right.dtype and torch.equal(left, right)
    if isinstance(left, (tuple, list)) and isinstance(right, (tuple, list)):
        return len(left) == len(right) and all(_equal(a, b) for a, b in zip(left, right))
    return left == right


def _tensor_state(value, *, persistent=None):
    if value is None:
        return {'is_none': True, 'numel': 0, 'persistent': persistent}
    return {'is_none': False, 'identity': id(value), 'value': value.detach().cpu().clone(),
            'shape': list(value.shape), 'dtype': str(value.dtype), 'numel': value.numel(),
            'persistent': persistent}


def _same_numeric(left, right):
    if left['is_none'] or right['is_none']:
        return left['is_none'] == right['is_none'] and left['persistent'] == right['persistent']
    return left['persistent'] == right['persistent'] and left['dtype'] == right['dtype'] and torch.equal(left['value'], right['value'])


def _public_tensor_state(state):
    return {key: value for key, value in state.items() if key not in {'value', 'identity'}}


def snapshot_model(model):
    """Capture unique original modules, registration slots and actual values."""
    result = {'root': id(model), 'modules': {}, 'edges': {}, 'attributes': {},
              'parameters': {}, 'buffers': {}, 'mask_config': {}, 'metadata': {}}
    # named_modules removes duplicates; graph edges still preserve every slot,
    # so swapping two instances of the same class remains observable.
    for path, module in model.named_modules():
        owner = id(module)
        result['modules'][owner] = {'path': path, 'type': _kind(module)}
        result['attributes'][(owner, '<forward>')] = _attribute(module.forward)
        for hook_kind in ('_forward_hooks', '_forward_pre_hooks'):
            result['attributes'][(owner, hook_kind)] = tuple((key, _attribute(hook)) for key, hook in getattr(module, hook_kind).items())
        for name, child in module._modules.items():
            result['edges'][(owner, name)] = None if child is None else id(child)
        for name, value in module.__dict__.items():
            if name.startswith('_') or isinstance(value, nn.Module):
                continue
            if name == 'provenance' and _provenance_owner(module) and _metadata_annotation(value):
                result['metadata'][(owner, name)] = _attribute(value)
            else:
                result['attributes'][(owner, name)] = _attribute(value)
            if name == 'config':
                for field, entry in _mask_config(value).items():
                    result['mask_config'][(owner, field)] = entry
        for group in ('parameters', 'buffers'):
            source = module._parameters if group == 'parameters' else module._buffers
            for name, value in source.items():
                persistent = name not in module._non_persistent_buffers_set if group == 'buffers' else None
                state = _tensor_state(value, persistent=persistent)
                state['path'] = '.'.join(item for item in (path, name) if item)
                result[group][(owner, name)] = state
    return result


def _numeric_changes(before, after, group):
    changes = []
    changed_numel = 0
    for key in sorted(before.keys() | after.keys()):
        old, new = before.get(key), after.get(key)
        if old is None or new is None:
            operation = 'added' if old is None else 'deleted'
            item = new if old is None else old
            count = item['numel']
        elif _same_numeric(old, new):
            continue
        else:
            operation = 'rewritten'
            if not old['is_none'] and not new['is_none'] and old['shape'] == new['shape'] and old['dtype'] == new['dtype']:
                count = int(torch.count_nonzero(old['value'] != new['value']))
            else:
                count = max(old['numel'], new['numel'])
        changed_numel += count
        changes.append({'kind': group, 'operation': operation,
                        'name_before': None if old is None else old['path'],
                        'name_after': None if new is None else new['path'],
                        'changed_numel': count,
                        'before': None if old is None else _public_tensor_state(old),
                        'after': None if new is None else _public_tensor_state(new)})
    identities = {}
    for state in before.values():
        if not state['is_none']:
            identities[state['identity']] = state['numel']
    return {'original_numel': sum(identities.values()), 'changed_numel': changed_numel,
            'registrations_added': sum(row['operation'] == 'added' for row in changes),
            'registrations_deleted': sum(row['operation'] == 'deleted' for row in changes),
            'registrations_rewritten': sum(row['operation'] == 'rewritten' for row in changes),
            'changes': changes}


def compare_model_state(before, model, *, events=()):
    after = snapshot_model(model)
    parameters = _numeric_changes(before['parameters'], after['parameters'], 'parameters')
    buffers = _numeric_changes(before['buffers'], after['buffers'], 'buffers')
    graph = []
    if before['root'] != after['root']:
        graph.append({'operation': 'root_wrapped_or_replaced'})
    for key in sorted(before['modules'].keys() | after['modules'].keys()):
        if key not in before['modules'] or key not in after['modules']:
            graph.append({'operation': 'module_added' if key in after['modules'] else 'module_deleted',
                          **(after['modules'].get(key) or before['modules'][key])})
    for key in sorted(before['edges'].keys() | after['edges'].keys()):
        old, new = before['edges'].get(key, _MISSING), after['edges'].get(key, _MISSING)
        if old != new:
            owner = after['modules'].get(key[0]) or before['modules'][key[0]]
            graph.append({'operation': 'module_binding_changed', 'owner': owner['path'], 'slot': key[1]})
    for key in sorted(before['attributes'].keys() | after['attributes'].keys()):
        old, new = before['attributes'].get(key, _MISSING), after['attributes'].get(key, _MISSING)
        if old is _MISSING or new is _MISSING or not _equal(old, new):
            owner = after['modules'].get(key[0]) or before['modules'][key[0]]
            graph.append({'operation': 'public_attribute_changed', 'owner': owner['path'], 'attribute': key[1]})
    for key in sorted(before['mask_config'].keys() | after['mask_config'].keys()):
        old, new = before['mask_config'].get(key, _MISSING), after['mask_config'].get(key, _MISSING)
        if old is _MISSING or new is _MISSING or not _equal(old, new):
            owner = after['modules'].get(key[0]) or before['modules'][key[0]]
            graph.append({'operation': 'supported_mask_config_changed', 'owner': owner['path'], 'field': key[1]})
    metadata = []
    for key in sorted(before['metadata'].keys() | after['metadata'].keys()):
        old, new = before['metadata'].get(key, _MISSING), after['metadata'].get(key, _MISSING)
        if old is _MISSING or new is _MISSING or not _equal(old, new):
            owner = after['modules'].get(key[0]) or before['modules'][key[0]]
            metadata.append({'operation': 'annotation_metadata_changed', 'owner': owner['path'], 'attribute': key[1]})
    for row in buffers['changes']:
        name = row['name_after'] or row['name_before']
        if any(word in name.lower() for word in _ROUTE_WORDS):
            graph.append({'operation': 'registered_routing_or_mask_buffer_changed', 'attribute': name})
    events = list(events)
    numeric_changed = bool(parameters['changes'] or buffers['changes'] or any(row['numeric_changed'] for row in events))
    structure_changed = bool(graph or any(row['structure_changed'] for row in events))
    parameters.update(original_parameters_numel=parameters['original_numel'],
                      changed_original_parameters_numel=sum(row['changed_numel'] for row in parameters['changes'] if row['operation'] == 'rewritten'),
                      new_parameters_numel=sum(row['after']['numel'] for row in parameters['changes'] if row['operation'] == 'added'))
    parameters['changed_original_fraction'] = parameters['changed_original_parameters_numel'] / parameters['original_numel'] if parameters['original_numel'] else 0.0
    return {'code_version': VERSION, 'numeric_changed': numeric_changed,
            'structure_changed': structure_changed, 'parameters': parameters,
            'buffers': buffers, 'structure': {'changes': graph}, 'candidate_events': events,
            'metadata_changes': metadata,
            'metadata_changed': bool(metadata or any(row.get('metadata_changed', False) for row in events)),
            'current_scope': {'supported_mask_config_fields': list(_MASK_CONFIG_FIELDS),
                              'annotation_only_metadata': 'FrozenFeatures JSON-like provenance only; no parameters or registered buffers excluded',
                              'other_public_attributes': 'conservative structural proxy, not complete arbitrary Python object semantics'},
            'comparison_scope': 'registered parameters and all registered buffers, module bindings, public attributes and candidate registered mutable writes',
            'source_context_events_cover_candidate_only': bool(events)}


def _tensors(value):
    if isinstance(value, torch.Tensor):
        yield value
    elif isinstance(value, (tuple, list)):
        for item in value:
            yield from _tensors(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _tensors(item)


class _RegisteredMutableWrites(TorchDispatchMode):
    def __init__(self, audit):
        super().__init__()
        self.audit = audit

    def __torch_dispatch__(self, func, types, args=(), kwargs=None):
        kwargs = kwargs or {}
        if self.audit.paused or not func._schema.is_mutable:
            return func(*args, **kwargs)
        self.audit.paused = True
        try:
            registered = self.audit.registered_tensors()
            arguments = tuple(_tensors((args, kwargs)))
            touched = []
            for tensor, kind, path in registered:
                if any(torch._C._is_alias_of(tensor, argument) for argument in arguments):
                    touched.append((tensor, kind, path, tensor.detach().cpu().clone()))
            result = func(*args, **kwargs)
            for tensor, kind, path, old in touched:
                if old.dtype != tensor.dtype or not torch.equal(old, tensor.detach().cpu()):
                    self.audit.events.append({'operation': 'registered_tensor_mutable_write',
                        'kind': kind, 'name': path, 'operator': str(func),
                        'numeric_changed': True,
                        'structure_changed': kind == 'buffers' and any(word in path.lower() for word in _ROUTE_WORDS)})
            return result
        finally:
            self.audit.paused = False


class ModelStateAudit(contextlib.AbstractContextManager):
    """Candidate-only mutable accounting; compare again after trusted replay."""
    def __init__(self, model):
        self.model = model
        self.before = snapshot_model(model)
        self.events = []
        self.paused = False
        self.receipt = None
        self.original_numeric_ids = {state['identity'] for group in ('parameters', 'buffers') for state in self.before[group].values() if not state['is_none']}

    def registered_tensors(self):
        rows = []
        seen = set()
        for path, module in self.model.named_modules():
            for kind, values in (('parameters', module._parameters), ('buffers', module._buffers)):
                for name, tensor in values.items():
                    if tensor is not None and id(tensor) not in seen:
                        seen.add(id(tensor))
                        rows.append((tensor, kind, '.'.join(item for item in (path, name) if item)))
        return rows

    def _slot(self, module, name):
        for kind, values in (('parameters', module._parameters), ('buffers', module._buffers)):
            if name in values:
                return kind, _tensor_state(values[name], persistent=(name not in module._non_persistent_buffers_set) if kind == 'buffers' else None)
        if name in module._modules:
            return 'module', None if module._modules[name] is None else id(module._modules[name])
        return 'attribute', _attribute(module.__dict__.get(name, _MISSING))

    def _mutate(self, operation, original, module, name, *args, **kwargs):
        if self.paused or id(module) not in {id(value) for value in self.model.modules()}:
            return original(module, name, *args, **kwargs)
        self.paused = True
        try:
            old_kind, old = self._slot(module, name)
            old_annotation = name == 'provenance' and _provenance_owner(module) and old_kind == 'attribute' and (name not in module.__dict__ or _metadata_annotation(module.__dict__[name]))
            result = original(module, name, *args, **kwargs)
            new_kind, new = self._slot(module, name)
            same = old_kind == new_kind and (_same_numeric(old, new) if old_kind in {'parameters', 'buffers'} else _equal(old, new))
            if not same:
                numeric = old_kind in {'parameters', 'buffers'} or new_kind in {'parameters', 'buffers'}
                metadata_only = old_annotation and new_kind == 'attribute' and (name not in module.__dict__ or _metadata_annotation(module.__dict__[name]))
                structural = old_kind == 'module' or new_kind == 'module' or (not name.startswith('_') and not numeric and not metadata_only)
                if (old_kind == 'buffers' or new_kind == 'buffers') and any(word in name.lower() for word in _ROUTE_WORDS):
                    structural = True
                self.events.append({'operation': operation, 'name': name,
                    'before_kind': old_kind, 'after_kind': new_kind,
                    'numeric_changed': numeric, 'structure_changed': structural,
                    'metadata_changed': metadata_only})
                if new_kind == 'module' and module._modules.get(name) is not None:
                    child = module._modules[name]
                    if any(id(tensor) not in self.original_numeric_ids for tensor in (*child.parameters(), *child.buffers())):
                        self.events.append({'operation': 'attached_module_numeric_state', 'name': name,
                            'numeric_changed': True, 'structure_changed': True})
            return result
        finally:
            self.paused = False

    def __enter__(self):
        self.saved = {}
        for name in ('__setattr__', '__delattr__', 'register_parameter', 'register_buffer', 'add_module'):
            original = getattr(nn.Module, name)
            self.saved[name] = original
            def wrapper(module, slot, *args, _original=original, _name=name, **kwargs):
                return self._mutate(_name, _original, module, slot, *args, **kwargs)
            setattr(nn.Module, name, wrapper)
        self.dispatch = _RegisteredMutableWrites(self)
        self.dispatch.__enter__()
        return self

    def compare(self, model=None):
        if model is not None:
            self.model = model
        self.receipt = compare_model_state(self.before, self.model, events=self.events)
        self.receipt['source_context_events_cover_candidate_only'] = True
        return self.receipt

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            self.dispatch.__exit__(exc_type, exc_value, traceback)
        finally:
            for name, original in self.saved.items():
                setattr(nn.Module, name, original)
        # Failed candidate source still leaves an auditable mutation record.
        self.compare()
        return False
