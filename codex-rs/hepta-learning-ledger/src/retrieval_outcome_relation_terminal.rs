//! Read the unchanged, fixed-width terminal v1 capture. This decoder validates
//! every original field before retaining only the coordinates needed by Ledger.

use codex_hepta_contracts::AgentId;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::Error;

pub(crate) struct TerminalCapture {
    pub(crate) agent_id: AgentId,
    pub(crate) spawn_generation: u64,
    pub(crate) run_id: StableId,
    pub(crate) operation_id: StableId,
    pub(crate) decision_id: StableId,
    pub(crate) decision_event: Digest32,
    pub(crate) decision_support: Digest32,
    pub(crate) decision_snapshot: Digest32,
}

pub(super) fn decode(bytes: &[u8]) -> Result<TerminalCapture, Error> {
    if bytes.len() > 4096 {
        return Err(Error::Binding("retrieval relation terminal bounds"));
    }
    let mut input = Decoder(
        bytes
            .strip_prefix(b"hepta.agentd.native-terminal-capture.v1\0")
            .ok_or(Error::Binding("retrieval relation terminal domain"))?,
    );
    let mut strings = Vec::with_capacity(12);
    for _ in 0..12 {
        strings.push(input.string()?);
    }
    let [
        agent,
        run,
        operation,
        thread,
        turn,
        _model,
        _provider,
        decision,
        owner,
        consumer,
        artifact,
        scope,
    ]: [String; 12] = strings
        .try_into()
        .map_err(|_| Error::Binding("retrieval relation terminal string count"))?;
    for value in [&agent, &owner, &consumer, &artifact] {
        let parsed = AgentId::parse(value)
            .map_err(|_| Error::Binding("retrieval relation terminal agent"))?;
        if parsed.as_str() != value {
            return Err(Error::Binding(
                "retrieval relation canonical terminal agent",
            ));
        }
    }
    for value in [&run, &operation, &thread, &turn, &decision] {
        let parsed = StableId::new(value.to_owned())
            .map_err(|_| Error::Binding("retrieval relation terminal identity"))?;
        if parsed.as_str() != value {
            return Err(Error::Binding(
                "retrieval relation canonical terminal identity",
            ));
        }
    }
    if consumer != agent || artifact != consumer || scope.len() > 128 {
        return Err(Error::Binding("retrieval relation terminal consumer"));
    }
    let mut digests = [Digest32::ZERO; 14];
    for value in &mut digests {
        *value = Digest32::from_array(
            input
                .take(/*length*/ 32)?
                .try_into()
                .map_err(|_| Error::Binding("retrieval relation terminal digest"))?,
        );
        if value.is_zero() {
            return Err(Error::Binding("retrieval relation zero terminal digest"));
        }
    }
    let mut numbers = [0_u64; 7];
    for value in &mut numbers {
        *value = input.number()?;
    }
    let [
        spawn,
        handoff,
        terminal,
        generation,
        epoch,
        deadline,
        policy_revision,
    ] = numbers;
    if [spawn, handoff, generation, epoch, deadline, policy_revision].contains(&0)
        || terminal <= handoff
    {
        return Err(Error::Binding("retrieval relation terminal revision"));
    }
    match input.byte()? {
        0 => {}
        1 => {
            input.number()?;
        }
        _ => {
            return Err(Error::Binding(
                "retrieval relation terminal output token option",
            ));
        }
    }
    if input.byte()? > 2 || !matches!(input.byte()?, 0 | 1 | 2 | 3 | 6) || !input.0.is_empty() {
        return Err(Error::Binding("retrieval relation physical terminal tags"));
    }
    // Fixed-width integers, strict option/tag bytes, bounded UTF-8 and canonical
    // AgentId/StableId representations make this the exact original v1 encoding.
    Ok(TerminalCapture {
        agent_id: AgentId::parse(&agent)
            .map_err(|_| Error::Binding("retrieval relation terminal agent"))?,
        spawn_generation: spawn,
        run_id: StableId::new(run)
            .map_err(|_| Error::Binding("retrieval relation terminal run"))?,
        operation_id: StableId::new(operation)
            .map_err(|_| Error::Binding("retrieval relation terminal operation"))?,
        decision_id: StableId::new(decision)
            .map_err(|_| Error::Binding("retrieval relation terminal Decision"))?,
        decision_event: digests[8],
        decision_support: digests[9],
        decision_snapshot: digests[10],
    })
}

struct Decoder<'a>(&'a [u8]);

impl Decoder<'_> {
    fn take(&mut self, length: usize) -> Result<&[u8], Error> {
        if length > self.0.len() {
            return Err(Error::Binding("retrieval relation truncated terminal"));
        }
        let (value, rest) = self.0.split_at(length);
        self.0 = rest;
        Ok(value)
    }

    fn byte(&mut self) -> Result<u8, Error> {
        Ok(self.take(/*length*/ 1)?[0])
    }

    fn number(&mut self) -> Result<u64, Error> {
        Ok(u64::from_be_bytes(
            self.take(/*length*/ 8)?
                .try_into()
                .map_err(|_| Error::Binding("retrieval relation terminal number"))?,
        ))
    }

    fn string(&mut self) -> Result<String, Error> {
        let length = usize::try_from(self.number()?)
            .map_err(|_| Error::Binding("retrieval relation terminal string bound"))?;
        if length == 0 || length > 256 {
            return Err(Error::Binding("retrieval relation terminal string bound"));
        }
        let value = std::str::from_utf8(self.take(length)?)
            .map_err(|_| Error::Binding("retrieval relation terminal UTF-8"))?;
        if value.trim().is_empty() || value.as_bytes().contains(&0) {
            return Err(Error::Binding("retrieval relation terminal string"));
        }
        Ok(value.to_string())
    }
}
