fn constraint_order(left: &Constraint, right: &Constraint) -> std::cmp::Ordering {
    (left.class, &left.axis, &left.id).cmp(&(right.class, &right.axis, &right.id))
}

fn predicate_order(left: &SuccessPredicate, right: &SuccessPredicate) -> std::cmp::Ordering {
    (&left.axis, &left.id).cmp(&(&right.axis, &right.id))
}

fn action_order(left: &ActionClass, right: &ActionClass) -> std::cmp::Ordering {
    left.id.cmp(&right.id)
}

fn preference_order(left: &SoftPreference, right: &SoftPreference) -> std::cmp::Ordering {
    left.dimension.cmp(&right.dimension)
}

