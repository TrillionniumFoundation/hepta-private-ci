    pub async fn next(&mut self,event:codex_hepta_types::Digest32,
                      head:codex_hepta_types::Digest32)->TestResult<()> {
        use codex_hepta_agent_protocol::ObjectiveStartOutcome;
        assert!(!event.is_zero() && !head.is_zero());
        let ledger=self.records().await?;
        assert_eq!(ledger.len(),2);
        assert_eq!(ledger[1].event_digest,event);
        assert_eq!(ledger[1].chain_digest,head);
        {
            let mut state=self.seen.lock().unwrap();
            assert_eq!(state.opens,1);
            assert!(state.prior.is_none());
            assert_eq!(state.decision.take().unwrap().decision,self.original.decision);
            assert_eq!(state.evaluation.take().unwrap().run_id,self.original.decision.episode_id);
            state.prior=Some((event,head));
        }
        let identity=&self.identity;
        let client=AgentdClient::new(identity.control_socket.clone(),identity.agent_id.clone(),1)?;
        let second=crate::record::successor(&identity.agent_id,&self.ingress.request,event,head)?;
        let episode=owners::id(crate::record::NEXT)?;
        let mut wrong=second.clone();
        wrong.body.runtime_body_digest=digest("unrelated-terminal").to_string();
        assert!(client.objective_start(wrong).await.is_err());
        assert!(self.captured.get(&episode)?.is_none());
        assert_eq!(self.records().await?,ledger);
        let (_,reference)=crate::fixture(1)?;
        let observer=Observer::new(Arc::clone(&self.signing),crate::observer::ObserverMode::Numerical {
            episode:episode.clone(),seen:Arc::clone(&self.seen),reference,
        });
        self.endpoint=Some(crate::endpoint::Endpoint::start(
            &self.root.path().join("ordinary"),Arc::clone(&observer),
            crate::endpoint::ReplyMode::Immediate,
        ).await?);
        self.observer=observer;
        eprintln!("Step20N");
        let outcome=client.objective_start(second.clone()).await?;
        let ObjectiveStartOutcome::Admitted { receipt }=outcome else {
            return Err("second publication unavailable".into());
        };
        assert!(!receipt.idempotent);
        assert_eq!(receipt.disposition,"canonical_ready");
        assert_eq!(receipt.run_id,crate::record::NEXT);
        assert_eq!(receipt.objective_digest,self.ingress.objective.to_string());
        let actual=self.captured.get(&episode)?.ok_or("absent second publication")?;
        assert_eq!(actual.owner(),&identity.agent_id);
        assert_eq!(actual.generation(),1);
        assert_eq!(actual.record().snapshot.generation,2);
        assert_eq!(actual.record().snapshot.objective_digest,self.ingress.objective);
        assert_eq!(actual.record().snapshot.model_tuple_digest.to_string(),second.body.model_tuple_digest);
        assert_eq!(actual.record().snapshot.prompt_registry_digest.to_string(),second.body.prompt_registry_digest);
        assert_eq!(actual.record_digest().to_string(),receipt.publication_digest);
        assert_eq!(actual.chain_digest().to_string(),receipt.chain_digest);
        assert_eq!(actual.publication_sequence(),2);
        assert_eq!(actual.record().admission.authority,codex_hepta_types::AuthorityPosture::DENY_ALL);
        assert_eq!(self.captured.capacity_refusals()?,0);
        assert!(client.objective_start(second).await.is_err());
        assert_eq!(self.captured.get(&episode)?.as_ref(),Some(&actual));
        let state=self.seen.lock().unwrap();
        assert_eq!(state.opens,2);
        let original=state.decision.clone().ok_or("missing successor decision")?;
        let evaluation=state.evaluation.as_ref().ok_or("missing successor qualification")?;
        assert_eq!(evaluation.run_id,episode);
        assert_eq!(original.decision.policy_digest,digest("intuition-policy"));
        assert_eq!(original.decision.selected_candidate_id.as_str(),"action.read");
        assert_eq!(original.decision.episode_id,episode);
        assert_eq!(original.decision.objective_digest,self.ingress.objective);
        assert_eq!(original.predecessor,head);
        assert_ne!(original.decision.record_id,self.original.decision.record_id);
        self.original=original;
        Ok(())
    }

