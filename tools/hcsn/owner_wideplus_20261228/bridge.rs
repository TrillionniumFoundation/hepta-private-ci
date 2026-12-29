// Research-only constructor. The trusted supervisor pins the serialized history before opening it.
// No generation drift is accepted by the existing bootstrap/recovery entry points.
impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    #[allow(clippy::too_many_arguments)]
    pub fn test_pred_transition(
        old_file: File, next_file: File, old: SparseConfig, native: SparseConfig,
        scope: JournalScope, config: NeuronRuntimeConfigV1, anchor: JournalAnchor, mut witness: W
    ) -> Result<Self,NeuronRuntimeError> {
        config.validate_native(&native)?;
        if witness.current()?!=Some(anchor) || anchor.sequence!=8 ||
            anchor.checkpoint_digest.to_string()!="@anchor@" ||
            config.weights_digest.to_string()!="@second@" {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        let history=SparseJournal::open_anchored(old_file,old.clone(),scope,8,anchor)?;
        let seed=history.current()?.ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        // Control: the unmodified seed cannot be used in a new config.
        let test_file=next_file.try_clone().map_err(JournalError::from)?;
        if !matches!(SparseJournal::open_successor_anchored(test_file,native.clone(),scope,8,seed,anchor),
                     Err(JournalError::ContextMismatch)) {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        let approved=seed.next_pred_seed(&old,&native).map_err(JournalError::Mechanism)?;
        let journal=SparseJournal::open_successor_anchored(next_file,native,scope,8,&approved,anchor)?;
        let restored=journal.current_anchor()?.ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        if restored!=anchor {
            if restored.sequence!=9 {
                return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
            }
            witness.compare_and_swap(Some(anchor),restored)?;
        }
        Ok(Self{config,journal,witness,pending:None,owner_incarnation:std::sync::Arc::new(()),binding:None})
    }
}
