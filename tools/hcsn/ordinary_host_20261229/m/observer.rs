            if let ObserverMode::Numerical { episode, prompt, reference } = &self.mode {
                if &binding.observation.run_id != episode ||
                    binding.decision_support_digest != Digest32::of_bytes(prompt.as_bytes()) {
                    return Err("unexpected event identity".to_owned());
                }
                let exact = &output.output == reference;
                outcome.unit_profile_digest = digest("fixture.hcsn.full-frame-equality");
                outcome.observed_at = Some(now);
                outcome.watermark.terminality = OutcomeTerminalityV1::Terminal;
                outcome.watermark.censoring_reason = None;
                outcome.value = Some(if exact {
                    codex_hepta_types::FixedQ32::ONE
                } else {
                    codex_hepta_types::FixedQ32::ZERO
                });
            }
