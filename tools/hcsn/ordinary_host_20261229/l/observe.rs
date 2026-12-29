            if let ObserverMode::Parity { episode, word } = &self.mode {
                if &binding.observation.run_id != episode {
                    return Err("unexpected test episode".to_owned());
                }
                let parity = match output.output.as_str() {
                    "EVEN" => 0u32,
                    "ODD" => 1u32,
                    _ => return Err("not a one-token parity result".to_owned()),
                };
                let correct = (word.count_ones() & 1) == parity;
                outcome.unit_profile_digest = digest("fixture.parity8.exact-bit");
                outcome.observed_at = Some(now);
                outcome.watermark.terminality = OutcomeTerminalityV1::Terminal;
                outcome.watermark.censoring_reason = None;
                outcome.value = Some(if correct {
                    codex_hepta_types::FixedQ32::ONE
                } else {
                    codex_hepta_types::FixedQ32::ZERO
                });
            }
