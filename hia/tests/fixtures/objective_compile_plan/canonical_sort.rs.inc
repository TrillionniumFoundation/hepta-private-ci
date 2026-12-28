    source.constraints.sort_by(constraint_order);
    source.success_predicates.sort_by(predicate_order);
    source.allowed_actions.sort_by(action_order);
    source.forbidden_actions.sort();
    source.forbidden_actions.dedup();
    source.soft_preferences.sort_by(preference_order);