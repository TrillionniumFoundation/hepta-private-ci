    let forbidden: BTreeSet<_> = source.forbidden_actions.iter().cloned().collect();
    // Each allowed/forbidden overlap is independently sufficient to prove that
    // the requested action set is inconsistent. Because allowed actions were
    // canonically sorted above, selecting the first overlap produces a stable
    // inclusion-minimal singleton rather than publishing every independent
    // overlap as one non-minimal conflict core.
    let mut overlaps = source
        .allowed_actions
        .iter()
        .filter(|action| forbidden.contains(&action.id))
        .map(|action| action.id.clone());
