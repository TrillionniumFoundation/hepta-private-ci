use super::*;
use tokio::time::Instant as Deadline;

/// The evidence clock supplied to the proposal owner remains a separate input.
/// This deadline is created once and covers enqueue, blocking-owner handoff and
/// receipt wait. Dropping a caller never transfers ownership of a running write.
#[derive(Clone)]
pub(super) struct RuntimeRequestControlV1 {
    pub(super) cancellation: CancellationToken,
    pub(super) deadline: Deadline,
    pub(super) enqueued_at: Instant,
    absolute_deadline: Option<SystemTime>,
    estimated_bytes: usize,
    estimated_work: usize,
}

impl RuntimeRequestControlV1 {
    pub(super) fn legacy(
        cancellation: CancellationToken,
        estimated_bytes: usize,
        estimated_work: usize,
    ) -> Result<Self, PlasticityRuntimeCallErrorV1> {
        Self::new(
            Deadline::now() + Duration::from_secs(DEFAULT_PLASTICITY_DEADLINE_SECONDS),
            /*absolute_deadline*/ None,
            cancellation,
            estimated_bytes,
            estimated_work,
        )
    }

    pub(super) fn absolute(
        deadline_unix_seconds: u64,
        cancellation: CancellationToken,
        estimated_bytes: usize,
        estimated_work: usize,
    ) -> Result<Self, PlasticityRuntimeCallErrorV1> {
        let monotonic_now = Deadline::now();
        let wall_now = SystemTime::now();
        let wall_seconds = wall_now
            .duration_since(UNIX_EPOCH)
            .map_err(|_| PlasticityRuntimeCallErrorV1::Clock)?
            .as_secs();
        validate_deadline(wall_seconds, deadline_unix_seconds)?;
        let absolute_deadline = UNIX_EPOCH
            .checked_add(Duration::from_secs(deadline_unix_seconds))
            .ok_or(PlasticityRuntimeCallErrorV1::InvalidDeadline)?;
        let remaining = absolute_deadline
            .duration_since(wall_now)
            .map_err(|_| PlasticityRuntimeCallErrorV1::DeadlineExceeded)?;
        Self::new(
            monotonic_now + remaining,
            Some(absolute_deadline),
            cancellation,
            estimated_bytes,
            estimated_work,
        )
    }

    pub(super) fn new(
        deadline: Deadline,
        absolute_deadline: Option<SystemTime>,
        cancellation: CancellationToken,
        estimated_bytes: usize,
        estimated_work: usize,
    ) -> Result<Self, PlasticityRuntimeCallErrorV1> {
        validate_budget(estimated_bytes, estimated_work)?;
        Ok(Self {
            // Request expiry must not cancel the caller's broader scope.
            cancellation: cancellation.child_token(),
            deadline,
            enqueued_at: Instant::now(),
            absolute_deadline,
            estimated_bytes,
            estimated_work,
        })
    }

    pub(super) fn check(&self) -> Result<(), PlasticityRuntimeCallErrorV1> {
        if self.is_expired() {
            return Err(self.expire());
        }
        if self.cancellation.is_cancelled() {
            return Err(PlasticityRuntimeCallErrorV1::Cancelled);
        }
        validate_budget(self.estimated_bytes, self.estimated_work)
    }

    fn is_expired(&self) -> bool {
        Deadline::now() >= self.deadline
            || self
                .absolute_deadline
                .is_some_and(|deadline| SystemTime::now() >= deadline)
    }

    fn cancellation_error(&self) -> PlasticityRuntimeCallErrorV1 {
        if self.is_expired() {
            PlasticityRuntimeCallErrorV1::DeadlineExceeded
        } else {
            PlasticityRuntimeCallErrorV1::Cancelled
        }
    }

    fn expire(&self) -> PlasticityRuntimeCallErrorV1 {
        self.cancellation.cancel();
        PlasticityRuntimeCallErrorV1::DeadlineExceeded
    }
}

pub(super) async fn send_and_receive<C, T>(
    sender: &mpsc::Sender<C>,
    command: C,
    receive: oneshot::Receiver<Result<T, PlasticityRuntimeCallErrorV1>>,
    control: &RuntimeRequestControlV1,
) -> Result<T, PlasticityRuntimeCallErrorV1> {
    control.check()?;
    tokio::select! {
        biased;
        _ = tokio::time::sleep_until(control.deadline) => return Err(control.expire()),
        _ = control.cancellation.cancelled() => return Err(control.cancellation_error()),
        result = sender.send(command) => result.map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?,
    }
    control.check()?;
    tokio::select! {
        biased;
        _ = tokio::time::sleep_until(control.deadline) => Err(control.expire()),
        _ = control.cancellation.cancelled() => Err(control.cancellation_error()),
        result = receive => result.map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?,
    }
}

pub(super) fn validate_deadline(
    now: u64,
    deadline_unix_seconds: u64,
) -> Result<(), PlasticityRuntimeCallErrorV1> {
    let horizon = deadline_unix_seconds
        .checked_sub(now)
        .ok_or(PlasticityRuntimeCallErrorV1::InvalidDeadline)?;
    if horizon == 0 || horizon > MAX_PLASTICITY_DEADLINE_SECONDS {
        return Err(PlasticityRuntimeCallErrorV1::InvalidDeadline);
    }
    Ok(())
}

pub(super) fn validate_budget(
    estimated_bytes: usize,
    estimated_work: usize,
) -> Result<(), PlasticityRuntimeCallErrorV1> {
    if estimated_bytes > MAX_PLASTICITY_ESTIMATED_BYTES
        || estimated_work > MAX_PLASTICITY_ESTIMATED_WORK
    {
        return Err(PlasticityRuntimeCallErrorV1::BudgetExceeded);
    }
    Ok(())
}

pub(super) fn estimate_parameter_request(
    request: &ParameterPlasticityProductRequestV1,
) -> Result<(usize, usize), PlasticityRuntimeCallErrorV1> {
    let generator_work = request
        .generator_profile
        .signals
        .len()
        .checked_mul(
            request
                .generator_profile
                .update_scales
                .len()
                .max(/*other*/ 1),
        )
        .ok_or(PlasticityRuntimeCallErrorV1::BudgetExceeded)?;
    let delta_work = request
        .generated
        .candidates
        .iter()
        .try_fold(/*init*/ 0_usize, |sum, candidate| {
            sum.checked_add(candidate.parameter_deltas.len())
        })
        .ok_or(PlasticityRuntimeCallErrorV1::BudgetExceeded)?;
    let work = generator_work
        .checked_add(delta_work)
        .and_then(|value| value.checked_add(request.evaluations.len()))
        .ok_or(PlasticityRuntimeCallErrorV1::BudgetExceeded)?;
    let bytes = work
        .checked_mul(/*rhs*/ 256)
        .and_then(|value| value.checked_add(8 * 1024))
        .ok_or(PlasticityRuntimeCallErrorV1::BudgetExceeded)?;
    validate_budget(bytes, work)?;
    Ok((bytes, work))
}

pub(super) fn estimate_topology_request(
    request: &TopologyPlasticityProductRequestV1,
) -> Result<(usize, usize), PlasticityRuntimeCallErrorV1> {
    let work = request
        .changes
        .len()
        .checked_add(request.handoffs.len())
        .and_then(|value| value.checked_add(/*rhs*/ 1))
        .ok_or(PlasticityRuntimeCallErrorV1::BudgetExceeded)?;
    let bytes = work
        .checked_mul(/*rhs*/ 1024)
        .and_then(|value| value.checked_add(8 * 1024))
        .ok_or(PlasticityRuntimeCallErrorV1::BudgetExceeded)?;
    validate_budget(bytes, work)?;
    Ok((bytes, work))
}
