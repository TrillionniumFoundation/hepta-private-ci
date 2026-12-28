    let mut legal_actions = std::mem::take(&mut source.allowed_actions);
    let abstain = abstain_id()?;
    if !legal_actions.iter().any(|action| action.id == abstain) {
        legal_actions.push(ActionClass {
            id: abstain.clone(),
            confirmation: ConfirmationPolicy::NotRequired,
        });
    }
    legal_actions.sort_by(action_order);
    validate_count("compiled legal actions", legal_actions.len(), MAX_ACTIONS)?;

    let disposition = if legal_actions.len() == 1 && legal_actions[0].id == abstain {
        CompileDisposition::ExplicitAbstain
    } else {
        CompileDisposition::Compiled
    };
