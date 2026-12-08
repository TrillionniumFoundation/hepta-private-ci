//! A historical read/stage/read relation. Complete original-byte joins are data
//! checks; only the external owner can establish custody and pre-dispatch time.
use super::*;

/// Three ordered public bodies and the complete original owner attempts. Private
/// attempts stay in the owner audit; they are never a policy/training payload.
pub struct PolicyToolStageReadInputsV2<'a> {
    pub sources: [&'a PolicyEligibleToolExposureV2; 3],
    pub attempts: [&'a [u8]; 3],
    pub attempt_sha256: [Digest32; 3],
    pub expected_plan_sha256: Digest32,
}

/// Conditional function evidence, not a goal outcome or permission to act now.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PolicyToolStageReadFactV2 {
    context: PolicyToolContextV2, world_id: String, episode_id: String,
    object_key: String, token: String, input: i64, staged_value: i64,
    version: u64, before_stage_revision: u64, after_stage_revision: u64,
    source_ids: [String; 3], public_body_sha256: [Digest32; 3],
}
impl PolicyToolStageReadFactV2 {
    pub fn context(&self) -> &PolicyToolContextV2 { &self.context }
    pub fn world_id(&self) -> &str { &self.world_id }
    pub fn episode_id(&self) -> &str { &self.episode_id }
    pub fn object_key(&self) -> &str { &self.object_key }
    pub fn token(&self) -> &str { &self.token }
    pub fn input(&self) -> i64 { self.input }
    pub fn staged_value(&self) -> i64 { self.staged_value }
    pub fn version(&self) -> u64 { self.version }
    pub fn before_stage_revision(&self) -> u64 { self.before_stage_revision }
    pub fn after_stage_revision(&self) -> u64 { self.after_stage_revision }
    pub fn source_ids(&self) -> &[String; 3] { &self.source_ids }
    pub fn public_body_sha256(&self) -> &[Digest32; 3] { &self.public_body_sha256 }
}

/// Original private audit is separate from the public fact and original public
/// bodies. There is intentionally no Serialize, native/fresh flag or goal label.
pub struct PolicyToolStageReadEvidenceV2 {
    fact: PolicyToolStageReadFactV2,
    public_bodies: [Vec<u8>; 3],
    owner_attempts: [Vec<u8>; 3],
}
impl PolicyToolStageReadEvidenceV2 {
    pub fn from_historical_originals(input: PolicyToolStageReadInputsV2<'_>) -> Result<Self> {
        let fact = relation(input.sources)?;
        let mut attempts = Vec::with_capacity(3);
        for index in 0..3 {
            attempts.push(attempt(input.attempts[index], input.attempt_sha256[index],
                input.expected_plan_sha256, input.sources[index])?);
        }
        if attempts[0].index.checked_add(1) != Some(attempts[1].index)
            || attempts[0].index.checked_add(2) != Some(attempts[2].index)
            || attempts[0].world_commitment != attempts[1].world_commitment
            || attempts[0].world_commitment != attempts[2].world_commitment {
            return Err("one contiguous original window must bind the same private owner world".into());
        }
        Ok(Self { fact, public_bodies: input.sources.map(|source| source.original_bytes().to_vec()),
            owner_attempts: input.attempts.map(<[u8]>::to_vec) })
    }
    pub fn fact(&self) -> &PolicyToolStageReadFactV2 { &self.fact }
    pub fn original_public_bytes(&self) -> &[Vec<u8>; 3] { &self.public_bodies }
    /// Owner audit only: contains private request commitments and original PIDs.
    pub fn original_attempt_bytes_for_owner_audit(&self) -> &[Vec<u8>; 3] { &self.owner_attempts }
}

fn relation(sources: [&PolicyEligibleToolExposureV2; 3]) -> Result<PolicyToolStageReadFactV2> {
    let [before, stage, after] = sources;
    for source in sources {
        if source.resolution() != PolicyToolResolutionV2::New || source.context() != before.context()
            || source.world_id() != before.world_id() || source.episode_id() != before.episode_id() {
            return Err("one historical new-read window, context, world and episode required".into());
        }
    }
    for left in 0..3 { for right in left+1..3 {
        if sources[left].source_id() == sources[right].source_id() || sources[left].request_id() == sources[right].request_id() {
            return Err("distinct original public source and request identities required".into());
        }
    }}
    let (PolicyToolOperationV2::Read { object_key: before_key },
        PolicyToolOperationV2::Stage { object_key, token, expected_version, expected_stage_revision },
        PolicyToolOperationV2::Read { object_key: after_key }) =
        (before.operation(), stage.operation(), after.operation()) else { return Err("read/stage/read operations required".into()); };
    let (PolicyToolObservationV2::Read { value: x, version: v, stage_revision: r, staged_value: None, staged_base: None },
        PolicyToolObservationV2::Accepted { version: ack_v, stage_revision: ack_r },
        PolicyToolObservationV2::Read { value: observed_x, version: observed_v, stage_revision: observed_r,
            staged_value: Some(y), staged_base: Some(base) }) =
        (before.observation(), stage.observation(), after.observation()) else { return Err("clean initial read, stage ACK and complete staged read required".into()); };
    let successor = r.checked_add(1).filter(|next| *next <= i64::MAX as u64).ok_or("stage revision exhausted")?;
    if object_key != before_key || object_key != after_key || !before.context().tokens.contains(token)
        || x.unsigned_abs() > 1_000_000 || expected_version != v || expected_stage_revision != r
        || ack_v != v || *ack_r != successor || observed_v != v || *observed_r != successor
        || observed_x != x || base != v {
        return Err("both CAS counters, original input and exact successor stage must agree".into());
    }
    Ok(PolicyToolStageReadFactV2 { context: before.context().clone(), world_id: before.world_id().into(),
        episode_id: before.episode_id().into(), object_key: object_key.clone(), token: token.clone(), input: *x,
        staged_value: *y, version: *v, before_stage_revision: *r, after_stage_revision: successor,
        source_ids: sources.map(|source| source.source_id().to_owned()), public_body_sha256: sources.map(PolicyEligibleToolExposureV2::digest) })
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct AttemptWire {
    index: u64, pid: u64, plan_sha256: String, previous_public_decision_sha256: Option<String>,
    public_ids: Value, raw_request_sha256: String, raw_request_utf8: String, read_intent: Value,
}
struct BoundAttempt { index: u64, world_commitment: String }

fn digest_text(text: &str) -> Result<()> {
    if text.parse::<Digest32>()?.to_string() != text { return Err("canonical full digest required".into()); }
    Ok(())
}
fn attempt(bytes: &[u8], expected: Digest32, plan: Digest32, source: &PolicyEligibleToolExposureV2) -> Result<BoundAttempt> {
    if !(1..=16384).contains(&bytes.len()) || Digest32::of_bytes(bytes) != expected {
        return Err("bounded complete original attempt bytes required".into());
    }
    let line = bytes.strip_suffix(b"\n").ok_or("original attempt newline required")?;
    let value: Value = serde_json::from_slice(line)?;
    if canonical(&value)? != line { return Err("canonical complete original attempt required".into()); }
    exact(&value, &["index", "pid", "plan_sha256", "previous_public_decision_sha256", "public_ids",
        "raw_request_sha256", "raw_request_utf8", "read_intent"])?;
    let a: AttemptWire = serde_json::from_slice(line)?;
    if a.index == 0 || a.pid == 0 || a.plan_sha256 != plan.to_string() || !(1..=4096).contains(&a.raw_request_utf8.len())
        || a.raw_request_sha256 != Digest32::of_bytes(a.raw_request_utf8.as_bytes()).to_string() {
        return Err("original attempt plan, index and full raw request must bind".into());
    }
    if let Some(digest) = &a.previous_public_decision_sha256 { digest_text(digest)?; }
    let public: Value = serde_json::from_slice(source.original_bytes())?;
    exact(&a.public_ids, &["context", "world_id", "episode_id", "source_id"])?;
    for key in ["context", "world_id", "episode_id", "source_id"] {
        if a.public_ids[key] != public[key] { return Err("attempt does not bind this original public source".into()); }
    }
    let request_line = a.raw_request_utf8.strip_suffix('\n').ok_or("original request newline required")?;
    let mut request: Value = serde_json::from_str(request_line)?;
    if canonical(&request)? != request_line.as_bytes() { return Err("canonical original tool request required".into()); }
    exact(&request, &["schema", "profile", "request_id", "deployment_id", "revision", "environment_commitment", "operation", "arguments"])?;
    if request["schema"] != "hepta.sqlite-tool-request.v2" { return Err("original stage-CAS v2 request required".into()); }
    let commitment = request["environment_commitment"].as_str().ok_or("private owner commitment required")?.to_owned();
    digest_text(&commitment)?;
    let object = request.as_object_mut().ok_or("request object required")?;
    object.remove("schema"); object.remove("environment_commitment");
    if request != public["request"] { return Err("original private request changed its public operation or arguments".into()); }
    let wanted = match source.operation() {
        PolicyToolOperationV2::Read { object_key } => serde_json::json!({"schema":"hepta.current-tool-read-intent.v2",
            "context_id":source.context().context_id.as_str(),"world_id":source.world_id(),"episode_id":source.episode_id(),
            "request_id":source.request_id(),"object_key":object_key}),
        PolicyToolOperationV2::Stage { .. } => Value::Null,
        _ => return Err("attempt belongs to another operation".into()),
    };
    if a.read_intent != wanted { return Err("complete original pre-dispatch read intent differs or is missing".into()); }
    Ok(BoundAttempt { index: a.index, world_commitment: commitment })
}

#[cfg(test)]
#[path = "policy_tool_stage_read_evidence_v2_tests.rs"]
mod tests;
