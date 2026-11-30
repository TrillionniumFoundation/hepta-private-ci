"""One immutable phase of the current-checkpoint WSP comparison.

Phase A fits and evaluates every prespecified TRAIN/DEV candidate for one parent.
Phase B requires both complete A seals before any historical HELD model call.
The outer HeptaRuntime owns allocation, whole input commitments, hard timeouts,
once-only job keys, process cleanup, complete fetch, and release.
"""
import contextlib
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
import owned_io as IO
import panels
import selection as S
import parent_admission as PA

VENDOR = Path(__file__).resolve().parent / 'vendor'


def modules():
    # The entry authenticates every file before the first call to this function.
    sys.path.insert(0, str(VENDOR))
    import torch
    import model_assets, model_source, affine_readout, feature_cache
    import head_evaluation, controlled_head_training, full_bp, causal_probe, owned_metrics
    imports = {x.__name__: x for x in (model_assets, model_source, affine_readout,
        feature_cache, head_evaluation, controlled_head_training, full_bp, causal_probe, owned_metrics)}
    if any(Path(x.__file__).resolve().parent != VENDOR for x in imports.values()):
        raise ValueError('authenticated local dependency modules only')
    return torch, imports


def proposal(candidate):
    if set(candidate) != {'centers', 'heads'}:
        raise ValueError('complete four-tensor readout proposal')
    c, a = candidate['centers'], candidate['heads']
    if (c.shape != (3, 64) or a.shape != (3, 16, 64)
            or c.dtype != np.dtype('<f4') or a.dtype != np.dtype('<f4')
            or not np.isfinite(c).all() or not np.isfinite(a).all()):
        raise ValueError('finite original F32 readout layout')
    raw = np.ascontiguousarray(c).tobytes() + np.ascontiguousarray(a).tobytes()
    if len(raw) != 13056:
        raise ValueError('complete3264-word readout')
    return raw


class Study:
    def __init__(self, config, protocol, store, budget):
        self.config, self.protocol, self.store, self.budget = config, protocol, store, budget
        self.torch, self.M = modules()
        self.sets, self.panel_receipt = panels.make()
        self.store.json('PANELS.json', self.panel_receipt)
        self.records, self.candidates, self.caches, self.held = {}, {}, {}, {}
        self.assets = None

    def prepare(self):
        with self.budget.phase('ASSETS') as work:
            self.assets = self.M['model_assets'].prepare(self.config['source_path'],
                self.config['checkpoint_path'], self.config['arm'], 'cuda:0',
                self.store.root / 'bank', work, self.budget)
        self.net, self.ns = self.assets['model'], self.assets['namespace']
        self.original = self.assets['original_state']
        self.state_pins = self.assets['receipt']['original_state_tensor_pins']
        self.store.adopt('bank/strict-option.json')
        self.store.json('ASSETS.json', self.assets['receipt'])
        with self.torch.no_grad():
            self.original_proposal = proposal(dict(
                centers=self.net.center.detach().cpu().numpy().copy(),
                heads=np.stack([h.weight.detach().cpu().numpy().copy() for h in self.net.head])))

    def cache(self, panel):
        if panel in self.caches:
            raise ValueError('one original cache per parent/panel')
        if panel == 'HELD' and not getattr(self, 'global_dev_gate', False):
            raise ValueError('no HELD forward before both parents DEV')
        prefix = self.store.prefix('CACHE_' + panel)
        with self.budget.phase('CACHE/' + panel) as work, self.torch.no_grad():
            result = self.M['feature_cache'].cache_and_replay(self.net, self.sets[panel],
                self.ns['collect'], work=work, prefix=prefix,
                emit=lambda row, cost: None, budget=self.budget)
        self.M['model_assets'].compare_all(self.net, self.original, self.torch, {}, self.budget)
        receipt = {k: v for k, v in result.items() if k not in ('features', 'embeddings')}
        self.store.json('cache_' + panel + '.json', receipt)
        self.caches[panel] = result
        return result

    def metric_sink(self, identity):
        def emit(kind, record):
            self.store.event('METRIC_' + kind, dict(id=identity, **record))
        return emit

    def save_metric(self, identity, panel, metrics, directions, receipt):
        if set(directions) != {'it', 'ti', 'ia', 'ai', 'at', 'ta'}:
            raise ValueError('all original six metric directions')
        record = self.store.json('metrics/' + identity + '.json', dict(
            id=identity, panel=panel, metrics=metrics, directions=directions, receipt=receipt))
        value = metrics['mean_r10']
        if type(value) is not float or not np.isfinite(value) or not 0 <= value <= 1:
            raise ValueError('finite original mean_r10')
        return dict(path=record['artifact']['path'], sha256=record['artifact']['sha256'],
                    bytes=record['artifact']['bytes'], mean_r10=value)

    def eval_readout(self, identity, panel, raw):
        if panel == 'HELD' and not getattr(self, 'global_dev_gate', False):
            raise ValueError('global two-parent DEV gate')
        cached = self.caches[panel]
        caches = [dict(indices=ids, features=self.torch.from_numpy(np.array(z, copy=True)).to('cuda:0'))
                  for ids, z in zip(self.sets[panel], cached['features'])]
        retained_work = {}
        audit = None
        with self.budget.phase('EVAL/' + panel + '/' + identity) as work:
            try:
                with self.M['owned_metrics'].retain_outputs(self.ns, retained_work,
                        self.metric_sink(panel + '/' + identity), self.budget) as audit:
                    out = self.M['head_evaluation'].evaluate(self.net, self.ns, caches,
                        self.sets[panel], self.state_pins, raw, work, self.budget)
                self.store.json('evaluation/' + panel + '/' + identity + '.json',
                    dict(receipt=out['receipt'], retained_work=retained_work,
                         retained_audit={k: v for k, v in audit.items() if k != 'prefix'}))
                if out['receipt']['status'] != 'COMPLETED' or out['result'] is None:
                    raise ValueError('failed original head evaluation; no post-failure substitution')
                result = out['result']
                return self.save_metric(panel + '/' + identity, panel, result['metrics'],
                    result['directions'], out['receipt'])
            finally:
                self.store.event('METRIC_RETAINED_PREFIX', dict(id=panel + '/' + identity,
                    work=retained_work, audit=None if audit is None else
                    {k: v for k, v in audit.items() if k != 'prefix'}))

    def eval_full(self, identity, panel):
        if panel == 'HELD' and not getattr(self, 'global_dev_gate', False):
            raise ValueError('global two-parent DEV gate')
        with self.budget.phase('EVAL/' + panel + '/' + identity) as work, self.torch.no_grad():
            result = self.M['owned_metrics'].evaluate_full(self.net, self.ns, self.sets[panel],
                work, self.metric_sink(panel + '/' + identity), self.budget)
            receipt = dict(kind='original-full-forward', work=work,
                audit={k: v for k, v in result['audit'].items() if k != 'prefix'},
                checkpoint_authority_is_outer=True)
            return self.save_metric(panel + '/' + identity, panel, result['metrics'],
                                    result['directions'], receipt)

    def record(self, identity, candidate, metric):
        if identity in self.records or identity not in S.expected():
            raise ValueError('unique prespecified DEV record')
        self.candidates[identity] = candidate
        row = dict(id=identity, panel='DEV', status='COMPLETED',
            candidate_sha256=candidate['sha256'], metric_sha256=metric['sha256'],
            candidate=candidate, metric=metric, mean_r10=metric['mean_r10'], all_state_restored=True)
        self.records[identity] = row
        self.store.json('records/' + identity + '.json', row)

    def readout_candidate(self, raw):
        return dict(kind='readout', sha256=hashlib.sha256(raw).hexdigest(),
                    raw=self.store.encode(raw))

    def state_candidate(self, state):
        if set(state) != set(self.original):
            raise ValueError('complete30 tensor snapshot')
        encoded = self.store.encode(state, 'weights')
        for name, desc in encoded.items():
            original = self.state_pins[name]
            if desc['dtype'] != '<f4' or desc['shape'] != original['shape'] or desc['bytes'] != original['bytes'] or desc['finite'] is not True:
                raise ValueError('finite original full-state shape')
            if name in dict(self.net.named_buffers()) and desc['sha256'] != original['sha256']:
                raise ValueError('full training changed an original protected buffer')
        return dict(kind='full_state', sha256=S.digest(encoded), state=encoded)

    def phase_a(self):
        self.prepare()
        self.cache('TRAIN')
        self.cache('DEV')
        with self.budget.phase('CAUSAL') as work, self.torch.no_grad():
            result = self.M['causal_probe'].causal_probe(self.net, [x[:32] for x in self.sets['TRAIN']],
                work=work, prefix=self.store.prefix('CAUSAL', 'causal'),
                emit=lambda event, cost: None, budget=self.budget)
        self.store.json('CAUSAL.json', result)
        with self.budget.phase('DIRECT_FIT') as work:
            centers = self.original['center'].numpy().copy()
            heads = np.stack([self.original['head.%d.weight' % j].numpy().copy() for j in range(3)])
            bank, metadata = self.M['affine_readout'].candidates(self.caches['TRAIN']['features'], centers, heads)
            if tuple(bank) != S.DIRECT:
                raise ValueError('exact11 frozen direct arms')
            work.update(metadata)
            self.store.json('DIRECT_FIT.json', metadata)
        for name in S.DIRECT:
            identity = 'DIRECT/' + name
            raw = proposal(bank[name])
            if name == 'KEEP' and raw != self.original_proposal:
                raise ValueError('KEEP complete original readout words')
            candidate = self.readout_candidate(raw)
            metric = self.eval_readout(identity, 'DEV', raw)
            self.record(identity, candidate, metric)
        objective = [x for x in self.assets['receipt']['definitions']['definitions'] if x['name'] == 'objective']
        if len(objective) != 1:
            raise ValueError('single original objective definition')
        for group in S.GROUPS:
            for seed in range(3):
                def head_snapshot(row, group=group, seed=seed):
                    identity = S.head_id(group, seed, row['step'])
                    raw = proposal(row['candidate'])
                    candidate = self.readout_candidate(raw)
                    if row['step'] == 0:
                        if raw != self.original_proposal:
                            raise ValueError('head snapshot0 must be whole original readout')
                        metric = self.records['DIRECT/KEEP']['metric']
                    else:
                        metric = self.eval_readout(identity, 'DEV', raw)
                    self.record(identity, candidate, metric)
                with self.budget.phase('TRAIN_HEAD/%s/%d' % (group, seed)) as work:
                    self.M['controlled_head_training'].run_trial(self.caches['TRAIN']['features'],
                        centers, heads, objective=self.ns['objective'], objective_definition=objective[0],
                        group=group, seed=seed, budget=self.budget, emit=head_snapshot,
                        prefix=self.store.prefix('HEAD_SNAPSHOT/%s/%d' % (group, seed)), work=work)
        for seed in range(3):
            pending = []
            def full_snapshot(step, state, cost, seed=seed):
                identity = S.full_id(seed, step)
                candidate = self.state_candidate(state)
                if step == 0:
                    if any(desc['sha256'] != self.state_pins[k]['sha256'] for k, desc in candidate['state'].items()):
                        raise ValueError('full snapshot0 must be every original state word')
                    metric = self.records['DIRECT/KEEP']['metric']
                else:
                    metric = self.eval_full(identity, 'DEV')
                # Only publish the completed record after fullBP has restored
                # every original tensor and removed its temporary hooks.
                pending.append((identity, candidate, metric))
            with self.budget.phase('TRAIN_FULL/%d' % seed) as work:
                outcome = self.M['full_bp'].run_trial(self.net, self.ns, self.sets['TRAIN'], seed,
                    work=work, prefix=self.store.prefix('FULL_PREFIX/%d' % seed, 'weights'),
                    emit_snapshot=full_snapshot, budget=self.budget)
            if outcome['work']['whole_model_words_restored'] is not True or len(pending) != 3:
                raise ValueError('complete restored fullBP trial')
            for identity, candidate, metric in pending:
                self.record(identity, candidate, metric)
        self.M['model_assets'].compare_all(self.net, self.original, self.torch, {}, self.budget)
        bindings = dict(arm=self.config['arm'], protocol_sha256=self.config['protocol_sha256'],
            source_closure_sha256=S.digest(self.protocol['source_files']),
            science_profile_sha256=S.digest(self.protocol['science_profile']),
            checkpoint_sha256=self.assets['receipt']['original_checkpoint']['sha256'],
            panels_sha256=S.digest(self.panel_receipt))
        seal = S.seal(self.config['arm'], self.records, bindings, dict(
            all_trials_completed=True, whole_model_restored=True,
            phases=self.budget.all_work, array_io=self.store.encoding_work))
        self.store.json('ALL_DEV_SEAL.json', seal)
        return dict(phase='A', arm=self.config['arm'], status='COMPLETED',
            all_dev_seal_sha256=S.digest(seal), held_model_calls=0,
            actual_original_model_execution=True, production_adoption=False)

    def admit_parents(self):
        if set(self.config.get('parents', {})) != set(S.ARMS):
            raise ValueError('both whole original DEV observation packs')
        admission_raw = self.config['parent_admission_canonical'].encode('utf-8')
        science = dict(protocol_sha256=self.config['protocol_sha256'],
            source_closure_sha256=S.digest(self.protocol['source_files']),
            science_profile_sha256=S.digest(self.protocol['science_profile']),
            panels_sha256=S.digest(self.panel_receipt))
        qualification = self.protocol['external_runtime_qualification']
        runtime = qualification['owner_runtime_contract']
        if runtime['supervisor_source_sha256'] != qualification['owned_supervisor_source_sha256']:
            raise ValueError('same independently qualified owner source in both runtime fields')
        external_gate = PA.admit(admission_raw,
            self.config['parent_admission_sha256'], science, runtime)
        observed = {}
        self.parent_packs, parents = {}, {}
        for arm in S.ARMS:
            item = self.config['parents'][arm]
            pack = IO.Pack(item['observations_path'], item['observations_pin'], 'observations')
            self.parent_packs[arm] = pack
            seal = pack.json('ALL_DEV_SEAL.json')
            completion_raw = self.M['model_source'].read_original(item['completion_path'], item['completion_pin'], 1 << 20)
            completion = json.loads(completion_raw)
            result = pack.json('RESULT.json')
            if (completion.get('schema') != 'hepta-scalenet-owned-phase-completion-v1'
                    or completion.get('status') != 'COMPLETED' or completion.get('phase') != 'A'
                    or completion.get('arm') != arm or completion.get('soft_budget_satisfied') is not True
                    or result.get('status') != 'COMPLETED' or result.get('phase') != 'A'
                    or result.get('arm') != arm or result['result']['all_dev_seal_sha256'] != S.digest(seal)
                    or completion['science_result_pin'] != IO.pin(pack.read('RESULT.json'))):
                raise ValueError('original complete phaseA science and packaging receipts')
            committed_packs = {p['path']: p for p in completion['packs']}
            if len(committed_packs) != 3 or set(committed_packs) != {'OBSERVATIONS.zip', 'WEIGHTS.zip', 'CAUSAL.zip'}:
                raise ValueError('all3 complete original phaseA packs')
            if {k: committed_packs['OBSERVATIONS.zip'][k] for k in ('bytes', 'sha256')} != item['observations_pin']:
                raise ValueError('completion binds the exact original observations pack')
            if arm == self.config['arm'] and {k: committed_packs['WEIGHTS.zip'][k] for k in ('bytes', 'sha256')} != item['weights_pin']:
                raise ValueError('completion binds the exact selected-parent weights pack')
            result_raw = pack.read('RESULT.json')
            self.store.write('parents/' + arm + '/RESULT.json', result_raw)
            self.store.write('parents/' + arm + '/PACKS.json', completion_raw)
            self.store.json('parents/' + arm + '/PROVENANCE.json', dict(
                original_observations_pack=item['observations_pin'],
                result_pin=IO.pin(result_raw), completion_pin=IO.pin(completion_raw),
                external_terminal_owner_chain_must_be_retained_by_controller=True))
            expected = dict(arm=arm, protocol_sha256=self.config['protocol_sha256'],
                source_closure_sha256=S.digest(self.protocol['source_files']),
                science_profile_sha256=S.digest(self.protocol['science_profile']),
                checkpoint_sha256=self.M['model_assets'].CHECKPOINTS[arm]['sha256'],
                panels_sha256=S.digest(self.panel_receipt))
            if seal['bindings'] != expected:
                raise ValueError('current scientific contract and exact original parent')
            for key, row in seal['records'].items():
                metric = row['metric']
                raw = pack.read(metric['path'])
                if IO.pin(raw) != {k: metric[k] for k in ('bytes', 'sha256')}:
                    raise ValueError('whole DEV metric commitment')
                value = pack.json(metric['path'])
                if value['panel'] != 'DEV' or value['metrics']['mean_r10'] != row['mean_r10']:
                    raise ValueError('original DEV metric binds the selected scalar')
                if set(value['directions']) != {'it', 'ti', 'ia', 'ai', 'at', 'ta'}:
                    raise ValueError('exact six original DEV direction members')
                for direction in value['directions'].values():
                    actual = pack.array(direction)
                    if actual.dtype != np.dtype('<f8') or actual.shape != (1000, 4):
                        raise ValueError('complete original six-direction DEV rows')
                candidate = row['candidate']
                if candidate['kind'] == 'readout':
                    raw = pack.read(candidate['raw']['path'])
                    if len(raw) != 13056 or hashlib.sha256(raw).hexdigest() != candidate['sha256']:
                        raise ValueError('whole original saved readout proposal')
                elif candidate['kind'] == 'full_state':
                    layout = self.M['model_assets'].layout()
                    if set(candidate['state']) != set(layout) or S.digest(candidate['state']) != candidate['sha256']:
                        raise ValueError('complete original30 full-state descriptor commitment')
                    for name, desc in candidate['state'].items():
                        if (desc.get('kind') != 'raw-array-v1' or desc.get('dtype') != '<f4'
                                or desc.get('shape') != list(layout[name])
                                or desc.get('bytes') != int(np.prod(layout[name])) * 4
                                or desc.get('finite') is not True):
                            raise ValueError('complete finite full-state descriptor layout')
                else:
                    raise ValueError('fixed original candidate kind')
                if row['candidate_sha256'] != candidate['sha256'] or row['metric_sha256'] != metric['sha256']:
                    raise ValueError('sealed record candidate/metric identity')
            parents[arm] = seal
            selected = {label: dict(selected_dev_id=key,
                candidate_sha256=seal['records'][key]['candidate_sha256'],
                metric_sha256=seal['records'][key]['metric_sha256'])
                for label, key in seal['selected'].items()}
            observed[arm] = dict(bindings=seal['bindings'],
                completion_pin=IO.pin(completion_raw),
                packs={name: {k: committed_packs[name][k] for k in ('bytes', 'sha256')}
                    for name in PA.PACK_NAMES},
                result_pin=IO.pin(result_raw), all_dev_seal_sha256=S.digest(seal),
                selected_candidate_map_sha256=S.digest(selected))
        barrier = S.global_seal(parents)
        binding = PA.match_contents(external_gate, observed, S.digest(barrier))
        self.store.write('PARENT_ADMISSION.json', admission_raw)
        self.store.json('PARENT_OWNER_BINDING.json', binding)
        for arm in S.ARMS:
            row = external_gate['admission']['parents'][arm]
            for key, basename in (('owner_launch', 'OWNER_LAUNCH.json'),
                    ('owner_final', 'OWNER_FINAL.json'), ('status', 'FORMAL_STATUS.json')):
                self.store.write('parents/' + arm + '/' + basename,
                                 row[key]['raw_utf8'].encode('utf-8'))
        written = self.store.json('ALL_DEV_GLOBAL_SEAL.json', barrier)
        if self.store.read(written['artifact']['path']) != IO.canonical(written['value']) + b'\n':
            raise ValueError('durable read-back global selection barrier')
        self.global_dev_gate = True
        self.parents, self.barrier = parents, barrier
        own = self.config['parents'][self.config['arm']]
        self.weights_pack = IO.Pack(own['weights_path'], own['weights_pin'], 'weights')

    @contextlib.contextmanager
    def full_state(self, candidate):
        if candidate['kind'] != 'full_state' or S.digest(candidate['state']) != candidate['sha256']:
            raise ValueError('fixed selected whole-state descriptor')
        state = {k: self.weights_pack.array(v) for k, v in candidate['state'].items()}
        if set(state) != set(self.original):
            raise ValueError('complete selected thirty tensor state')
        self.M['model_assets'].compare_all(self.net, self.original, self.torch, {}, self.budget)
        current = self.net.state_dict()
        buffers = set(dict(self.net.named_buffers()))
        for name, value in state.items():
            old = self.state_pins[name]
            if list(value.shape) != old['shape'] or value.dtype != np.dtype('<f4') or not np.isfinite(value).all():
                raise ValueError('complete finite selected state layout')
            if name in buffers and hashlib.sha256(value.tobytes()).hexdigest() != old['sha256']:
                raise ValueError('selected fullBP protected buffer differs')
        modes = [(m, bool(m.training)) for m in self.net.modules()]
        try:
            with self.torch.no_grad():
                for name, value in state.items():
                    current[name].copy_(self.torch.from_numpy(np.array(value, copy=True)).to(current[name].device))
                for name, value in state.items():
                    if self.M['model_assets'].raw_words(current[name], self.torch) != value.tobytes():
                        raise ValueError('selected full-state write parity')
            self.net.eval()
            yield
            if any(self.M['model_assets'].raw_words(current[k], self.torch) != x.tobytes() for k, x in state.items()):
                raise ValueError('original evaluation changed selected full-state words')
        finally:
            with self.torch.no_grad():
                for name, value in self.original.items():
                    current[name].copy_(value.to(current[name].device))
            for module, mode in modes:
                module.training = mode
            self.M['model_assets'].compare_all(self.net, self.original, self.torch, {}, lambda: None)
            self.store.event('FULL_STATE_RESTORED', dict(candidate_sha256=candidate['sha256'],
                all30_original_tensor_words_equal=True))

    def phase_b(self):
        self.admit_parents()
        self.prepare()
        self.cache('HELD')
        selected = self.parents[self.config['arm']]['selected']
        order = ['DIRECT/' + name for name in S.DIRECT] + ['HEAD/%s/%d' % (g, s)
            for g in S.GROUPS for s in range(3)] + ['FULL/%d' % s for s in range(3)]
        if set(selected) != set(order):
            raise ValueError('exact23 fixed historical HELD arms')
        done_by_words = {}
        own_pack = self.parent_packs[self.config['arm']]
        for label in order:
            chosen = self.parents[self.config['arm']]['records'][selected[label]]
            candidate = chosen['candidate']
            original = (candidate['sha256'] == hashlib.sha256(self.original_proposal).hexdigest()
                if candidate['kind'] == 'readout' else all(
                    v['sha256'] == self.state_pins[k]['sha256'] for k, v in candidate['state'].items()))
            identity = 'ORIGINAL' if original else candidate['kind'] + '/' + candidate['sha256']
            if identity in done_by_words:
                metric, reused = done_by_words[identity]
            else:
                reused = None
                if candidate['kind'] == 'readout':
                    raw = own_pack.read(candidate['raw']['path'])
                    metric = self.eval_readout(label, 'HELD', raw)
                else:
                    with self.full_state(candidate):
                        metric = self.eval_full(label, 'HELD')
                done_by_words[identity] = (metric, label)
            self.held[label] = dict(id=label, selected_dev_id=selected[label],
                candidate_sha256=candidate['sha256'], status='COMPLETED',
                panel='HELD', metric=metric, reused_identical_words_from=reused,
                all30_original_tensor_words_restored=True)
            self.store.json('held/' + label + '.json', self.held[label])
        if len(self.held) != 23:
            raise ValueError('no missing historical HELD report')
        self.M['model_assets'].compare_all(self.net, self.original, self.torch, {}, self.budget)
        self.store.json('HELD_RESULTS.json', dict(arm=self.config['arm'], results=self.held,
            global_dev_barrier_sha256=S.digest(self.barrier), no_post_held_reselection=True,
            historical_panel=True, fresh_confirmation=False, production_adoption=False))
        return dict(phase='B', arm=self.config['arm'], status='COMPLETED',
            selected_held_arms=23, unique_full_word_evaluations=len(done_by_words),
            global_dev_barrier_sha256=S.digest(self.barrier),
            actual_original_model_execution=True, production_adoption=False)

    def close(self):
        for pack in getattr(self, 'parent_packs', {}).values():
            pack.close()
        if getattr(self, 'weights_pack', None) is not None:
            self.weights_pack.close()
