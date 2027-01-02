"""Independent neural-entry observations and committed future-frame serialization."""
from dataclasses import asdict
import os
import time
from video_forward_owner_v1.forward_meter import ForwardMeter
from shared_capture_conditional_data_v1.trace_files import Emissions
from shared_capture_conditional_data_v1.bank_io import identity
from .future_catalog import AXES


class FutureMeter(ForwardMeter):
    def __init__(self, session, deadline):
        super().__init__(dict(session.registry.models))
        self.observations = []
        self.deadline = deadline
        joint = session.joint
        for kind, model in session.registry.models.items():
            def check(module, args, kind=kind, model=model):
                if time.monotonic() > self.deadline:
                    raise TimeoutError('future collection activity deadline')
                slot = joint.control.get('conditional_slot')
                if type(slot) is not int or not 0 <= slot < 8 or joint.pending is None:
                    raise ValueError('neural entry requires a current paid generation slot')
                value = session.value()
                if value['selected_plan'][kind+'_mode'] != 'learned':
                    raise ValueError('persistence or absent plan forbids every neural root entry')
                step = value['selected_plan']['steps'][slot]
                actions = [tuple(a) for a in step['actions']]
                action = next((a for k, a in actions if k == kind), None)
                allowed = ('initialize', 'advance') if module is model.stem else ('readout',)
                if action not in allowed:
                    raise ValueError('actual neural root differs from the selected action')
                batch_id, tickets = joint.pending
                view = joint.owner.inspect(joint.frontier.run_id)
                rows = {r['process_id']: r for r in view['processes']}
                batch = joint.owner.inspect_batch(joint.frontier.run_id, batch_id)
                expected = [('controller', 'dispatch')] + actions
                if (batch_id != 'future.slot.'+str(slot) or set(rows) !=
                        {'controller', 'decision', 'image', 'video'} or batch['outcome'] != 'pending' or
                        [(r['frontier']['process_id'], r['action']) for r in batch['tickets']] != expected or
                        batch['tickets'] != [asdict(t) for t in tickets]):
                    raise ValueError('complete original pending model batch')
                own_ticket = next(t for t in tickets if t.frontier.process_id == kind)
                if own_ticket.cost.neural_calls != 1:
                    raise ValueError('actual neural root requires its own reserved neural call')
                for member, _ in expected:
                    if (rows[member]['status'] != 'pending' or
                            rows[member]['pending_operation'] != batch_id+':'+member):
                        raise ValueError('each selected original owner member is pending')
                remaining = dict(zip(AXES, (a-b for a, b in zip(
                    value['query']['remaining'], step['cumulative_physical']))))
                operations = value['query']['used_operations_post_admit']+step['cumulative_owner_operations']
                if view['run']['remaining'] != remaining or view['run']['used_operations'] != operations:
                    raise ValueError('whole physical reservation precedes actual neural entry')
                self.observations.append(dict(kind=kind, action=action, slot=slot, batch_id=batch_id,
                    pending_members=[k for k, _ in expected], used_operations=operations,
                    remaining=remaining, actual_root_entry_observed=True))
            for module in (model.stem, model.head if kind == 'video' else model.decoder):
                self.handles.append(module.register_forward_pre_hook(check))

    def totals(self):
        return {axis: sum(row[axis] for row in self.rows.values()) for axis in AXES[:3]}


class FutureEmissions(Emissions):
    def append(self, kind, frame, tensor):
        import torch
        shape = (1, 28, 28) if kind == 'image' else (1, 3, 32, 32)
        if (kind not in ('image', 'video') or frame not in ((4,) if kind == 'image' else (4, 5, 6, 7)) or
                not isinstance(tensor, torch.Tensor) or tensor.dtype != torch.float32 or
                tensor.device.type != 'cpu' or tuple(tensor.shape) != shape or
                not bool(torch.isfinite(tensor).all()) or bool((tensor < 0).any()) or
                bool((tensor > 1).any()) or
                any((r['kind'], r['frame']) == (kind, frame) for r in self.entries)):
            raise ValueError('one exact actual committed future-targeted frame')
        raw = tensor.detach().contiguous().numpy().astype('<f4', copy=False).tobytes()
        if self.bytes+len(raw) > 52288:
            raise ValueError('five-output logical byte cap')
        row = dict(kind=kind, frame=frame, offset=self.bytes, shape=list(shape),
                   encoding='float32-little-endian-C', **identity(raw))
        self.stream.write(raw)
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.entries.append(row)
        self.bytes += len(raw)
        return row
