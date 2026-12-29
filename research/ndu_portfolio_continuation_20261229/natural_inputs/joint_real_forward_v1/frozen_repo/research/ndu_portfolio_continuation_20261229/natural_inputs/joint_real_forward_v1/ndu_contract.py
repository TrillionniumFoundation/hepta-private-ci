"""A distinct joint-ownership profile with the original finite utility fees."""
import contract as prior
from phase_graph import build

from joint_state_v1.joint_owner import PROFILE as OWNER_PROFILE


def cost_schema():
    return dict(prior.cost_schema(), schema='hepta.joint-completion-costs.v1',
        owner_profile=OWNER_PROFILE, setup_owner_operations=1,
        wait_owner_operations=1, dispatch_owner_operations=2,
        unfinished_cleanup_owner_operations='one coordinator plus one per unfinished model',
        close_owner_operations=1,
        terminal_fee='original one fee per unfinished service plus one close fee',
        extra_cleanup_coordinator_has_zero_physical_and_utility_fee=True,
        successful_owner_operation_upper_bound=75,
        serialized_storage_limit_bytes=64*1024*1024)


def objective(mac_budget):
    return dict(prior.objective(mac_budget), schema='hepta.joint-completion-objective.v1',
        cost_schema=cost_schema(), atomic_controller_model_completion=True,
        persisted_native_plan_reused_after_restore=True,
        maximum_owner_operations=80, utility_objective_unchanged_from_prior=True)


def compile_graph(mac_budget):
    graph = build(mac_budget)
    graph.pop('semantic_graph_digest')
    graph['schema'] = 'hepta.joint-completion-phase-dag.v1'
    graph['objective'] = objective(mac_budget)
    graph['bindings']['objective_digest'] = prior.digest(graph['objective'])
    graph['bindings']['cost_schema_digest'] = prior.digest(cost_schema())
    for node in graph['nodes']:
        incomplete = sum(p < m for p, m in zip(node['progress'], prior.MAX_PROGRESS))
        node['charged_cleanup_fee_units'] = incomplete+1
        node['cleanup_operations'] = incomplete+2 if incomplete else 1
        if node['owner_operations_remaining'] < prior.HORIZON-node['layer']+node['cleanup_operations']:
            raise ValueError('joint cleanup is not feasible within the unchanged hard quota')
    graph['bindings']['state_map_digest'] = prior.digest(graph['nodes'])
    graph['semantic_graph_digest'] = prior.digest(graph)
    return graph


def state_key(slot, progress):
    prior.integer(slot, 0, prior.HORIZON, 'slot')
    prior.validate_progress(tuple(progress))
    return ':'.join(map(str, (slot, *progress)))


def charged_operations(phase, slot, progress):
    prior.validate_progress(tuple(progress))
    if phase == 'NEW':
        if slot or any(progress):
            raise ValueError('new controller already has progress')
        return 0
    count = 1+slot+sum(progress)
    incomplete = sum(p < m for p, m in zip(progress, prior.MAX_PROGRESS))
    if phase in ('CLEANED', 'TERMINAL') and incomplete:
        count += incomplete+1
    if phase == 'TERMINAL':
        count += 1
    return count
