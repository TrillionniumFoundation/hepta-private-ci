//! A shadow estimate for the selected action. This never issues a stage
//! observation or selects a deployment bundle. Each signer owns a separate
//! terminal history. The caller owns persistence, ordering and observation cost.
use super::AgentdForecastTrialV1 as Trial;
use super::AgentdSelectedForecastV1;
use super::Capture;
use super::Digest32;
use super::Error;
use super::INVALID;
use super::IntuitionPolicyLearningSink;
use super::PreparedAgentdIntuitionDecisionV3;
use super::SharedTerminalRuntimeHandleV1;
use super::Snapshot;
use super::StableId;
use super::TerminalCellProfileV1;
use super::selected_forecast_probe_v1;

const Q: u64 = 1 << 32;

/// The replica must be dispatched before either label is available.
pub fn selected_forecast_replica_v1(frozen: &Snapshot) -> Result<StableId, Error> {
    let first = selected_forecast_probe_v1(frozen)?;
    let id = Digest32::of_parts(&[
        b"hepta.agentd.forecast-bank.replica.v1",
        frozen.head_digest.as_array(),
        first.as_str().as_bytes(),
    ]);
    StableId::new(format!("forecast.{id}")).map_err(|_| INVALID)
}

/// Jeffreys predictions for a binary training value and two binary probes.
/// The first slot wins equal squared error. The action list remains canonical.
pub struct AgentdForecastBankV1 {
    first: Trial,
    replica: Trial,
    ordered: [u64; 3],
    plan: Vec<u8>,
}

/// Diagnostic only. Neither the chosen probability nor its digest grants use.
#[derive(PartialEq, Eq)]
pub struct AgentdForecastBankReadV1 {
    pub estimate_q32: u64,
    pub reference_q32: u64,
    pub evidence: Digest32,
}

impl AgentdForecastBankV1 {
    /// Both ledgers must contain just their respective signed decision.
    /// Distinct episode identities do not establish statistical independence.
    pub fn open(
        frozen: &Snapshot,
        profile: &TerminalCellProfileV1,
        fitted: &AgentdSelectedForecastV1,
        primary: (
            &PreparedAgentdIntuitionDecisionV3,
            &IntuitionPolicyLearningSink,
        ),
        secondary: (
            &PreparedAgentdIntuitionDecisionV3,
            &IntuitionPolicyLearningSink,
        ),
    ) -> Result<Self, Error> {
        let first = Trial::open(frozen, profile, fitted, primary.0, primary.1)?;
        let replica = Trial::open_for_probe(
            frozen,
            profile,
            fitted,
            secondary.0,
            secondary.1,
            selected_forecast_replica_v1(frozen)?,
        )?;
        if first.probe.run == replica.probe.run
            || first.event == replica.event
            || first.frontier == replica.frontier
            || first.context == replica.context
            || first.probe.action != replica.probe.action
            || first.forecasts() != replica.forecasts()
            || first.candidate != replica.candidate
        {
            return Err(INVALID);
        }
        let a = match first.proposed {
            0 => 0,
            Q => 1,
            _ => return Err(INVALID),
        };
        let ordered = [1_u64, 0, 2].map(|k| (2 * (a + k) + 1) * (Q / 8));
        let mut plan = b"hepta.agentd.forecast-bank.jeffreys-brier.v1\0".to_vec();
        plan.extend_from_slice(first.context.as_array());
        plan.extend_from_slice(replica.context.as_array());
        for q in ordered {
            plan.extend_from_slice(&q.to_be_bytes());
        }
        Ok(Self {
            first,
            replica,
            ordered,
            plan,
        })
    }

    /// Submit these bytes to an independent witness before either outcome.
    pub fn plan(&self) -> &[u8] {
        &self.plan
    }

    /// Recheck the externally acknowledged plan, then both original ledgers.
    /// The digest alone cannot establish the time of acknowledgement.
    pub async fn read_back(
        &self,
        acknowledged: Digest32,
        primary: (&SharedTerminalRuntimeHandleV1, &Capture),
        secondary: (&SharedTerminalRuntimeHandleV1, &Capture),
    ) -> Result<AgentdForecastBankReadV1, Error> {
        if Digest32::of_bytes(self.plan()) != acknowledged {
            return Err(INVALID);
        }
        let (x, a) = self.first.observed(primary.0, primary.1).await?;
        let (y, b) = self.replica.observed(secondary.0, secondary.1).await?;
        // Minimizing the distance to the mean gives the same first minimizer
        // as summing squared errors, including a tie. Both labels are 0 or Q.
        let target = (x + y) / 2;
        let estimate_q32 = self
            .ordered
            .iter()
            .copied()
            .min_by_key(|q| q.abs_diff(target))
            .ok_or(INVALID)?;
        let evidence = Digest32::of_parts(&[
            b"hepta.agentd.forecast-bank.observed.v1",
            acknowledged.as_array(),
            a.as_array(),
            b.as_array(),
            &estimate_q32.to_be_bytes(),
        ]);
        Ok(AgentdForecastBankReadV1 {
            estimate_q32,
            reference_q32: self.first.reference,
            evidence,
        })
    }
}
