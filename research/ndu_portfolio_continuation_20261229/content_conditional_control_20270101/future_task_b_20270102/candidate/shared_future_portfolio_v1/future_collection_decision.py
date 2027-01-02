"""Paid fixed-plan collection for new training atoms; this is not an NDU optimizer."""
from dataclasses import asdict
import time
from state_codec import clone_tree, tree_digest
from durable_state_v1.budget_types import action_set_digest
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, sha
from .future_catalog import AXES, PaidQuery, all_plans, catalog
from .future_json import strict_json
from .future_query import paid_query
from .future_step import VALUE_SCHEMA

SCHEMA = 'hepta.future-collection-decision-state.v1'
VALUE_KEYS = {'schema', 'authority', 'selection_method', 'execution_generation', 'query',
              'query_sha256', 'objective_digest', 'selected_key', 'selected_plan',
              'feasible_catalog_keys', 'native_calls', 'optimality_claim'}


class FutureCollectionDecision:
    kind = 'decision'
    allowed_actions = ('plan', 'stop')

    def __init__(self, binding, capture_id, past_sha256, model_family_generation,
                 fixed_plan_key, past_provider):
        self.binding = asdict(binding)
        for value in (*self.binding.values(), past_sha256, model_family_generation):
            sha(value, 'fixed collection provenance')
        if (binding.legal_actions_digest != action_set_digest(self.allowed_actions) or
                fixed_plan_key not in [p['key'] for p in all_plans()]):
            raise ValueError('registered decision actions and explicit fixed future plan')
        self.capture_id, self.past_sha256 = capture_id, past_sha256
        self.model_family_generation, self.fixed_plan_key = model_family_generation, fixed_plan_key
        self.past_provider, self.joint = past_provider, None
        self.identity = digest(dict(schema=SCHEMA, binding=self.binding, capture_id=capture_id,
            past_sha256=past_sha256, model_family_generation=model_family_generation,
            fixed_plan_key=fixed_plan_key, purpose='precommitted training-data collection'))
        self.physical_calls, self.attempts, self.poisoned, self.history = 0, 0, False, []

    def attach(self, joint):
        if self.joint is not None or joint.members['decision'].adapter is not self:
            raise ValueError('one original owner decision member')
        self.joint = joint

    def initial_payload(self):
        return dict(schema=SCHEMA, phase='NEW', adapter_digest=self.identity, action_index=0,
                    value_json=None, value_digest=None)

    def validate(self, payload):
        if (type(payload) is not dict or set(payload) != set(self.initial_payload()) or
                payload['schema'] != SCHEMA or payload['adapter_digest'] != self.identity or
                type(payload['action_index']) is not int):
            raise ValueError('exact collection decision payload')
        phase, count, text = payload['phase'], payload['action_index'], payload['value_json']
        if text is None:
            if (phase, count, payload['value_digest']) != ('NEW', 0, None):
                raise ValueError('empty unplanned collection decision')
        else:
            if type(text) is not str or len(text.encode()) > 65536 or (phase, count) not in (
                    ('READY', 1), ('TERMINAL', 2)):
                raise ValueError('one bounded committed collection plan')
            value = strict_json(text)
            if (set(value) != VALUE_KEYS or digest(value) != payload['value_digest'] or
                    value['schema'] != VALUE_SCHEMA or value['authority'] != 'DENY_ALL' or
                    value['selection_method'] != 'precommitted_training_collection' or
                    value['native_calls'] != 0 or type(value['native_calls']) is not int or
                    value['optimality_claim'] is not False or
                    value['execution_generation'] != self.binding['model_generation']):
                raise ValueError('fixed collection is distinct from estimated optimal selection')
            row = dict(value['query'])
            row['remaining'] = tuple(row['remaining'])
            query = PaidQuery(**row)
            if (query.identity() != value['query_sha256'] or query.capture_id != self.capture_id or
                    query.past_rgb_sha256 != self.past_sha256 or
                    query.model_family_generation != self.model_family_generation or
                    query.objective_digest != self.binding['objective_digest'] or
                    value['objective_digest'] != query.objective_digest):
                raise ValueError('same actual request, objective and model family')
            plans = catalog(query)
            plan = next((p for p in plans if p['key'] == self.fixed_plan_key), None)
            if (plan is None or value['selected_key'] != self.fixed_plan_key or
                    canonical(plan) != canonical(value['selected_plan']) or
                    value['feasible_catalog_keys'] != [p['key'] for p in plans]):
                raise ValueError('precommitted plan must remain feasible and unchanged')
        clone_tree(payload)
        return tree_digest(payload)

    def quote(self, action, payload):
        self.validate(payload)
        if (self.poisoned or action not in self.allowed_actions or payload['phase'] == 'TERMINAL' or
                (action == 'plan' and payload['phase'] != 'NEW')):
            raise ValueError('single-use paid collection decision')
        if action == 'stop':
            if (self.joint is None or self.joint.control['phase'] != 'READY' or
                    self.joint.control.get('conditional_slot') != 8 or payload['phase'] != 'READY'):
                raise ValueError('decision stops after all eight charged slots')
            from .future_admission import authorize
            authorize(self.joint, self, action, dict.fromkeys(AXES, 0), require_pending=False)
        return dict.fromkeys(AXES, 0)

    def validate_raw_input(self, raw):
        raise ValueError('no caller-fed raw initializer for collection decisions')

    def execute_admitted(self, action, payload, raw_input=None):
        started = time.perf_counter()
        record = dict(action=action, completed=False, native_calls=0)
        self.history.append(record)
        try:
            quote = self.quote(action, payload)
            if raw_input is not None:
                raise ValueError('collection decision cannot consume future values')
            output = clone_tree(payload)
            if action == 'plan':
                self.attempts += 1
                if self.attempts != 1:
                    raise ValueError('one actual paid planning attempt')
                query = paid_query(self)
                plans = catalog(query)
                plan = next((p for p in plans if p['key'] == self.fixed_plan_key), None)
                if plan is None:
                    raise ValueError('precommitted collection plan exceeds actual budget')
                value = dict(schema=VALUE_SCHEMA, authority='DENY_ALL',
                    selection_method='precommitted_training_collection', optimality_claim=False,
                    execution_generation=self.binding['model_generation'], query=asdict(query),
                    query_sha256=query.identity(), objective_digest=query.objective_digest,
                    selected_key=self.fixed_plan_key, selected_plan=plan,
                    feasible_catalog_keys=[p['key'] for p in plans], native_calls=0)
                output.update(phase='READY', value_json=canonical(value).decode(), value_digest=digest(value))
                record['actual_admitted_batch_digest'] = query.admitted_batch_digest
            else:
                from .future_admission import authorize
                authorize(self.joint, self, action, quote, require_pending=True)
                output['phase'] = 'TERMINAL'
            output['action_index'] += 1
            state_digest = self.validate(output)
            record['completed'] = True
            return dict(payload=output, emission=None, observed_cost=quote,
                        elapsed_seconds=time.perf_counter()-started, state_digest=state_digest)
        except BaseException as error:
            self.poisoned = True
            record.update(error_type=type(error).__name__, error=str(error)[:1024], automatic_retry=False)
            raise
        finally:
            record['wall_seconds'] = time.perf_counter()-started
