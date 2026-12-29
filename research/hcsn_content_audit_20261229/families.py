"""One navigational topic per selected path, not an efficacy ranking."""


def topic(path):
    stem = path.lower()
    def contains(*patterns):
        return any(t in stem for t in patterns)
    if contains('/hcsn_qvi', '/qvi_sensitivity'):
        return 'qvi'
    if contains('pen-phase', 'pen_phase', 'hcsn_pen_', 'phase_repair'):
        return 'pen_phase'
    if stem.startswith('codex-rs/'):
        return 'native_interfaces'
    if contains('initial_state_hcsn', 'ndu_portfolio_audit'):
        return 'feature_portfolio'
    if contains('hcsn_unknown_generator','/digital_', '/identified_content', '/native_owner','/planner_r19',
                '/production_bridge','/reachable_state', '/native_task_bridge','/task_native_loop'):
        return 'content_and_planning'
    if contains('/continuous_task', '/calibrated_operator', '/native_kernel', '/native_value_channels',
                '/native_financial', '/native_numeric', '/full_parameters', '/learned_native', '/unified_cell',
                '/wsp_native_value', '/round8', '/round9', '/round10'):
        return 'early_native_cells'
    if contains('/fixed_upper_moving', '/fixed_upper_phase'):
        return 'moving_and_phase'
    if contains('/fixed_upper_'):
        return 'fixed_upper'
    if contains('/reflected_', '/boundary_channels', '/feedback_edit', '/inverse_force', '/reachable_inverse'):
        return 'reflected_and_inverse'
    if contains('/frozen_readout'):
        return 'fitted_head'
    if contains('/oscillation/', '/oscillatory_'):
        return 'oscillator'
    if contains('/encoder/', '/event_encoder_task', '/har/', '/har_result', '/plot_har', '/review_har'):
        return 'sensor'
    if contains('/editing/', '/editing_continuation'):
        return 'adoption'
    if contains('/hia', '/native_exp_', '/runtime/', '/runtime_continuation', '/native_return_retention'):
        return 'low_level'
    if contains('/direct_stem/', '/direct_stem_', '/linear_work_scan', '/scan/'):
        return 'renewal'
    if contains('/curvature_pareto', '/feasible_target', '/forward_reverse', '/forward_tangent', '/pareto_shared',
                '/moving_contraction', '/scaled_cascade', '/sequential_preserved', '/supervised_target',
                '/temporal_target', '/rollover_oracle', '/preserved_', '/temporal_editor', '/supervised_editor'):
        return 'local_control'
    if contains('/hcsn_foundation_', '/foundation_'):
        return 'numeric_field_and_review'
    return 'audit_and_index'
