"""Pinned tool-domain invariants and UUID observational coupling; no policy fit."""
import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open('xb') as stream:
        stream.write(encoded(value)+b'\n')


def snapshot(w):
    return [w.tools.db.model_dump(mode='json'), w.user_tools.db.model_dump(mode='json')]


def closure(source, classname, roots):
    cls = next(q for q in ast.parse(source).body if isinstance(q, ast.ClassDef) and q.name == classname)
    definitions = {q.name:q for q in cls.body if isinstance(q, ast.FunctionDef)}
    todo, reached, edges = list(roots), set(), {}
    while todo:
        name = todo.pop()
        if name in reached:
            continue
        assert name in definitions
        reached.add(name)
        children = {q.func.attr for q in ast.walk(definitions[name])
                    if isinstance(q, ast.Call) and isinstance(q.func, ast.Attribute) and
                    isinstance(q.func.value, ast.Name) and q.func.value.id == 'self'}
        assert children <= definitions.keys()
        edges[name] = sorted(children)
        todo.extend(children-reached)
    sensitive_stores = []
    for name in reached:
        for q in ast.walk(definitions[name]):
            if isinstance(q, ast.Attribute) and isinstance(q.ctx, ast.Store) and q.attr in ('paid','status','payment_request'):
                sensitive_stores.append([name, ast.unparse(q)])
    return sorted(reached), edges, sensitive_stores


def rewrite(value, names):
    if isinstance(value, str):
        return names.get(value, value)
    if isinstance(value, list):
        return [rewrite(q,names) for q in value]
    if isinstance(value, dict):
        return {k:rewrite(q,names) for k,q in value.items()}
    return value


def payment_guard(tree):
    calls = [q for q in ast.walk(tree) if isinstance(q,ast.Call) and isinstance(q.func,ast.Attribute)
             and q.func.attr=='_set_bill_to_paid']
    guarded = [q for branch in ast.walk(tree) if isinstance(branch,ast.If)
               and ast.unparse(branch.test)=='current_payment_request.paid'
               for statement in branch.body for q in ast.walk(statement)
               if isinstance(q,ast.Call) and isinstance(q.func,ast.Attribute) and q.func.attr=='_set_bill_to_paid']
    return len(calls)==len(guarded)==1 and calls[0] is guarded[0]


def run(args):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.telecom))
    import world
    from repair import features
    assert not args.output.exists()
    args.output.mkdir()
    source_files = {name:sha((args.telecom/name).read_bytes()) for name in ('world.py','repair.py','manifest.json')}
    source_files.update({p.name:sha(p.read_bytes()) for p in Path(__file__).resolve().parent.iterdir()
                         if p.is_file() and (p.suffix=='.py' or p.name=='PROTOCOL.md')})
    save(args.output/'FROZEN.json', dict(files=source_files,
        tau_sources={k:v for k,v in world.M.items() if '/results/' not in k}))
    s = world.Suite(args.tau)
    user_raw = world.fetch(args.tau, world.SRC+'user_tools.py')
    tools_raw = world.fetch(args.tau, world.SRC+'tools.py')
    user_roots = [a if not a.startswith('grant_') else 'grant_app_permission'
                  for a in world.ACTIONS if a not in ('enable_roaming','refuel_data')]
    ur, ue, us = closure(user_raw, 'TelecomUserTools', user_roots)
    tr, te, ts = closure(tools_raw, 'TelecomTools', ['enable_roaming','refuel_data'])
    assert not {'make_payment','_make_payment','resume_line','send_payment_request','_set_bill_to_paid'} & set(ur+tr)
    assert us == [] and ts == []
    env = ast.parse(world.fetch(args.tau, world.SRC+'environment.py'))
    sync = next(q for q in ast.walk(env) if isinstance(q, ast.FunctionDef) and q.name=='sync_tools')
    assert payment_guard(sync)
    assert payment_guard(ast.parse('if current_payment_request.paid:\n self.tools._set_bill_to_paid(key)\n'))
    assert not payment_guard(ast.parse('if current_payment_request.paid:\n pass\nelse:\n self.tools._set_bill_to_paid(key)\n'))
    assert s.ns['PaymentRequest'].model_fields['paid'].default is False

    blocked = []
    counts = {}
    samples = {}
    for group, keys in s.groups.items():
        c = Counter(total=len(keys))
        for key in keys:
            goal = s.goal(key)
            samples.setdefault((group,*goal),key)
            initial = s.reset(key)
            assert 'B1003' in initial.tools.get_customer_by_id('C1001').bill_ids
            assert str(initial.tools._get_bill_by_id('B1003').status)=='BillStatus.DRAFT'
            c['initial_existing_draft'] += 1
            q = s.tasks[key]['evaluation_criteria']
            reference = [world.project(a['name'],a['arguments']) for a in q['actions']]
            if q['reward_basis'] != ['ENV_ASSERTION']:
                assert any(a['name']=='transfer_to_human_agents' for a in q['actions'])
                c['transfer_forced_false'] += 1
            elif None in reference:
                assert any(a['func_name']=='assert_no_overdue_bill' and a['arguments']=={'overdue_bill_id':'B1234321'}
                           and a['assert_value'] is True for a in q['env_assertions'])
                blocked.append((group,key))
                c['overdue_invariant_false'] += 1
            else:
                c['reference_projected'] += 1
        c['structural_success_upper_bound'] = c['total']-c['transfer_forced_false']-c['overdue_invariant_false']
        assert c['structural_success_upper_bound'] == c['reference_projected']
        counts[group] = dict(c)

    def invariant(w):
        bill = w.tools._get_bill_by_id('B1234321')
        request = w.user_tools.db.surroundings.payment_request
        assert str(bill.status)=='BillStatus.OVERDUE'
        assert request is None or request.paid is False
        assert w.tools.assert_no_overdue_bill('B1234321') is False
        assert str(w.tools.get_details_by_id('L1002').status)=='LineStatus.SUSPENDED'
        return dict(bill_status=str(bill.status), paid_request=False,
                    bill_assertion=False,line_status='LineStatus.SUSPENDED')

    controls = []
    checks = 0
    for group,key in blocked:
        baseline = invariant(s.reset(key))
        for action in world.ACTIONS:
            w = s.reset(key)
            world.act(w,action)
            assert invariant(w)==baseline and s.score(w,key) is False
            checks += 1
        for sequence in (world.ACTIONS, tuple(reversed(world.ACTIONS))):
            w = s.reset(key)
            for action in sequence:
                world.act(w,action)
                assert invariant(w)==baseline and s.score(w,key) is False
                checks += 1
        controls.append(dict(group=group,task_sha256=sha(key.encode()),initial=baseline,
                             checked_steps=3*len(world.ACTIONS)))

    selected = sorted(set(samples.values())|{key for _,key in blocked})
    coupling = []
    paired_steps = 0
    uuid_replacements = 0
    cases = [(key, mode) for key in selected for mode in ('official-existing-draft','additional-no-draft-state')]
    for key, mode in cases:
        left,right = s.reset(key),s.reset(key)
        removed = []
        if mode == 'additional-no-draft-state':
            for w in (left,right):
                customer = w.tools.get_customer_by_id('C1001')
                draft_ids = {bill_id for bill_id in customer.bill_ids
                             if str(w.tools._get_bill_by_id(bill_id).status)=='BillStatus.DRAFT'}
                assert draft_ids == {'B1003'}
                w.tools.db.bills = [bill for bill in w.tools.db.bills if bill.bill_id not in draft_ids]
                customer.bill_ids = [bill_id for bill_id in customer.bill_ids if bill_id not in draft_ids]
            removed = sorted(draft_ids)
        before = snapshot(left)
        assert before == snapshot(right)
        original = {b.bill_id for b in left.tools.db.bills}
        assert all(len(v)!=9 for v in original)
        gl = left.tools._apply_one_time_charge.__func__.__globals__
        uuid_original = gl['uuid']
        uuid_calls = [0,0]
        for arm,(w,tag) in enumerate(((left,'a'*32),(right,'b'*32))):
            def fixed_uuid(arm=arm,tag=tag):
                uuid_calls[arm] += 1
                return SimpleNamespace(hex=tag)
            gl['uuid'] = SimpleNamespace(uuid4=fixed_uuid)
            try:
                world.act(w,'refuel_data')
            finally:
                gl['uuid'] = uuid_original
        ids = [{b.bill_id for b in w.tools.db.bills}-original for w in (left,right)]
        different = mode=='additional-no-draft-state'
        if different:
            assert ids == [{'Baaaaaaaa'},{'Bbbbbbbbb'}] and uuid_calls == [1,1]
            names = [{next(iter(x)):'<fresh-draft-id>'} for x in ids]
        else:
            assert ids == [set(),set()] and uuid_calls == [0,0]
            names = [{},{}]
        uuid_replacements += sum(uuid_calls)
        initial_physical = snapshot(left),snapshot(right)
        assert (initial_physical[0] != initial_physical[1]) == different
        sequence = [None]+[a for a in world.ACTIONS if a!='refuel_data']
        traces = []
        for action in sequence:
            if action is not None:
                world.act(left,action)
                world.act(right,action)
            snapshots = snapshot(left),snapshot(right)
            assert (snapshots[0] != snapshots[1]) == different
            assert rewrite(snapshots[0],names[0]) == rewrite(snapshots[1],names[1])
            z = [world.observe(w) for w in (left,right)]
            assert z[0] == z[1]
            assert snapshot(left)==snapshots[0] and snapshot(right)==snapshots[1]
            features_pair = [features(s.goal(key),q) for q in z]
            assert features_pair[0]==features_pair[1]
            score = [s.score(w,key) for w in (left,right)]
            assert score[0] == score[1]
            traces.append(dict(action=action or 'refuel_data',observation_sha256=sha(encoded(z[0])),
                               quotient_state_sha256=sha(encoded(rewrite(snapshots[0],names[0]))),score=score[0]))
            paired_steps += 1
        coupling.append(dict(task_sha256=sha(key.encode()),mode=mode,removed_draft_ids=removed,
                             uuid_calls=uuid_calls,new_ids=[sorted(a) for a in ids],
                             physical_states_differ=different,traces=traces))
    result = dict(schema='r20-tool-bound-and-projection-v1',passed=True,split_counts=counts,
                  proof_checks=dict(user_call_closure=ur,tools_call_closure=tr,
                       user_edges=ue,tools_edges=te,sensitive_stores=us+ts,
                       sync_payment_calls=1,all_payment_calls_paid_guarded=True,new_payment_default_false=True,
                       true_branch_guard_control=True,false_branch_control_rejected=True),
                  overdue_cases=controls,overdue_step_controls=checks,
                  coupling_cases=coupling,coupling_task_count=len(selected),coupling_variants=len(coupling),coupled_prefixes=paired_steps,
                  uuid_replacements=uuid_replacements,actual_new_policy_trials=0,new_training=0,native_operations=0,
                  exhaustive_all_action_paths=False,formal_full_framework_equivalence=False,
                  proof_scope='fixed-14-action-profile-and-fixed-task-reward-projection')
    save(args.output/'result.json',result)
    print(json.dumps({k:result[k] for k in ('passed','split_counts','overdue_step_controls','coupling_task_count',
                                          'coupled_prefixes','uuid_replacements','exhaustive_all_action_paths')}))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('telecom','tau','output'):
        p.add_argument('--'+name,type=lambda s:Path(s).resolve(),required=True)
    run(p.parse_args())
