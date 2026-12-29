// Temporary handoff context on a replayed seed. No checkpoint fields are relabelled.
// It is never carried over to a tick produced by sparse_tick().
impl SparseCheckpoint {
    pub(crate) fn expected_next_context(&self) -> (Digest32,Digest32) {
        self.next_context.unwrap_or((self.config,self.body))
    }

    pub(crate) fn next_pred_seed(&self,old:&SparseConfig,new:&SparseConfig)
        -> Result<Self,SparseError> {
        let mut intended=old.clone();
        intended.model_digest=new.model_digest;
        intended.generation=new.generation;
        let binding=|cfg:&SparseConfig| {
            let gen_bytes=cfg.generation.get().to_be_bytes();
            Digest32::of_parts(&[b"hepta.neuron.body-binding.v1",cfg.model_digest.as_array(),
                               &gen_bytes,&gen_bytes])
        };
        if self.next_context.is_some() || self.calculate_digest()!=self.digest ||
            self.config!=old.digest()? || self.body!=binding(old) ||
            old.generation.get()!=1 || new.generation.get()!=2 ||
            old.model_digest.to_string()!="@head@" || new.model_digest.to_string()!="@head2@" ||
            self.sequence!=8 || self.digest.to_string()!="@anchor@" || intended!=*new {
            return Err(SparseError::InvalidCheckpoint);
        }
        let mut copy=self.clone();
        copy.next_context=Some((new.digest()?,binding(new)));
        Ok(copy)
    }
}
