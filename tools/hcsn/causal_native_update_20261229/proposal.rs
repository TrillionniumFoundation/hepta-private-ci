//! Explicit single-parameter edit. Generation 2 is a file-only proposal.
use super::*;
use std::time::Instant;
const TARGET: f32 = 0.75;
const LIMIT: f32 = 0.125;
const PARAM: &str = "head.pred.0.bias";

fn scalar(key: &[f32], head: &[f32]) -> f32 {
    let d = key.len();
    let row = &head[8 * (d + 1)..9 * (d + 1)];
    let mut s = 0_f32;
    for (a, b) in row.iter().zip(key) {
        s += a * b;
    }
    s + row[d]
}
fn request(def: &Def, data: &[u8]) -> CellUpdateRequestV1 {
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    mask.extend((PARAM.len() as u32).to_be_bytes());
    mask.extend(PARAM.as_bytes());
    CellUpdateRequestV1 {
        proposal_id: id("local-predictor-edit"),
        scope: scope("run1"),
        base_bundle_digest: def.bundle_digest,
        source_frontier: d("fixed.synthetic.frontier"),
        dataset_digest: digest(data),
        dataset_bytes: data.len() as u64,
        credit_profile_digest: d("single-fixture.target-0.75.step-limit-0.125"),
        trainable_mask_digest: digest(&mask),
        trainable_parameters: vec![id(PARAM)],
        from_generation: Generation::new(1).unwrap(),
        candidate_generation: Generation::new(2).unwrap(),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: 1 << 17,
            maximum_steps: 1,
            maximum_elapsed_micros: 60_000_000,
            maximum_working_bytes: 1 << 21,
        },
    }
}
fn dataset(def: &Def, checkpoint: Digest32, key: &[f32]) -> Vec<u8> {
    let mut b = b"HCSNDAT1".to_vec();
    b.extend(def.bundle_digest.as_array());
    b.extend(checkpoint.as_array());
    b.extend(TARGET.to_le_bytes());
    b.extend(floats(key));
    b
}
fn edited(
    def: &Def,
    r: &CellUpdateRequestV1,
    base: &[f32],
    key: &[f32],
) -> (Vec<u8>, Value, usize) {
    assert_eq!(r.trainable_parameters, [id(PARAM)]);
    let width = key.len();
    assert_eq!(base.len(), 28 * (width + 1));
    let offset = 8 * (width + 1) + width;
    let old = scalar(key, base);
    let mut new = base.to_vec();
    new[offset] += (TARGET - old).clamp(-LIMIT, LIMIT);
    let v = scalar(key, &new);
    assert!((v - TARGET).abs() < (old - TARGET).abs());
    assert!((base[offset] - new[offset]).abs() <= LIMIT);
    assert_eq!(
        base.iter()
            .zip(&new)
            .enumerate()
            .filter(|(_, (a, b))| a.to_bits() != b.to_bits())
            .map(|(i, _)| i)
            .collect::<Vec<_>>(),
        [offset]
    );
    let mut artifact = Vec::with_capacity(256 + base.len() * 4);
    artifact.extend(b"HCSNCAN1");
    artifact.extend(2_u64.to_le_bytes());
    for h in [
        def.bundle_digest,
        def.runtime.weights_digest,
        def.runtime.head_digest,
        r.dataset_digest,
        r.trainable_mask_digest,
        r.credit_profile_digest,
    ] {
        artifact.extend(h.as_array());
    }
    artifact.extend((offset as u64).to_le_bytes());
    artifact.extend(floats(&new));
    let info = json!({"parameter":PARAM,"index":offset,"old_bias":base[offset],"new_bias":new[offset],
    "old_score":old,"new_score":v,"target":TARGET,"limit":LIMIT,"different_scalars":1,
    "original_head":def.runtime.head_digest.to_string(),"candidate_head":digest(&floats(&new)).to_string(),
    "candidate":digest(&artifact).to_string(),"bytes":artifact.len()});
    // Explicit numerical buffer bound for the test port, not allocator or process RSS.
    let cost = artifact.capacity() + 4 * (new.capacity() + new.len()) + 4096;
    (artifact, info, cost)
}
struct Edit<'a> {
    def: &'a Def,
    base: &'a [f32],
    key: &'a [f32],
    cp: Digest32,
    calls: usize,
    write: bool,
    info: Value,
}
impl CellUpdatePortV1 for Edit<'_> {
    fn propose(
        &mut self,
        r: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        self.calls += 1;
        if !self.write {
            return Ok(CellUpdateOutcomeV1::NoUpdate);
        }
        let start = Instant::now();
        let b = dataset(self.def, self.cp, self.key);
        assert_eq!(digest(&b), r.dataset_digest);
        let (artifact, info, n) = edited(self.def, r, self.base, self.key);
        self.info = info;
        write_new("proposal/dataset", &b);
        write_new("proposal/candidate", &artifact);
        let reread = fs::read("proposal/candidate").unwrap();
        assert_eq!(reread, artifact);
        let candidate_artifact_digest = digest(&artifact);
        let peak_working_bytes = (n + b.capacity() + reread.capacity()) as u64;
        let elapsed_micros = start.elapsed().as_micros() as u64;
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(
            CellUpdateCandidateV1 {
                proposal_id: r.proposal_id.clone(),
                base_bundle_digest: r.base_bundle_digest,
                dataset_digest: r.dataset_digest,
                credit_profile_digest: r.credit_profile_digest,
                trainable_mask_digest: r.trainable_mask_digest,
                candidate_generation: r.candidate_generation,
                candidate_artifact_digest,
                changed_parameters: vec![id(PARAM)],
                executed_steps: 1,
                elapsed_micros,
                peak_working_bytes,
                authority: AuthorityPosture::DENY_ALL,
            },
        )))
    }
}
pub fn exercise(
    def: &Def,
    owner: &Owner,
    key: &[f32],
    base: &[f32],
    phase: &str,
    enabled: bool,
) -> Value {
    let before = owner.snapshot(&scope("run1")).unwrap();
    let cp = before.checkpoint.as_ref().unwrap().digest();
    let b = dataset(def, cp, key);
    let r = request(def, &b);
    let mut learner = Edit {
        def,
        base,
        key,
        cp,
        calls: 0,
        write: phase == "resume",
        info: Value::Null,
    };
    assert_eq!(learner.write, phase == "resume");
    let mut bad = r.clone();
    bad.candidate_generation = bad.from_generation;
    assert_eq!(
        propose_cell_update(def, owner, &mut learner, &bad),
        Err(CellExecutionError::IncompatibleBundle)
    );
    bad = r.clone();
    bad.source_frontier = d("stale");
    assert_eq!(
        propose_cell_update(def, owner, &mut learner, &bad),
        Err(CellExecutionError::StaleSource)
    );
    bad = r.clone();
    bad.trainable_mask_digest = d("wrong.mask");
    assert_eq!(
        propose_cell_update(def, owner, &mut learner, &bad),
        Err(CellExecutionError::InvalidInput)
    );
    assert_eq!(learner.calls, 0);
    let out = propose_cell_update(def, owner, &mut learner, &r);
    let mut proposal = Value::Null;
    let status = if !enabled {
        assert_eq!(out, Err(CellExecutionError::InvalidInput));
        assert_eq!(learner.calls, 0);
        assert_eq!(fs::read_dir("proposal").unwrap().count(), 0);
        "inference_only_refused"
    } else if phase == "resume" {
        let CellUpdateOutcomeV1::Candidate(c) = out.unwrap() else {
            panic!("expected candidate")
        };
        assert_eq!(learner.calls, 1);
        assert_eq!(
            c.candidate_artifact_digest.to_string(),
            learner.info["candidate"].as_str().unwrap()
        );
        assert_eq!(c.authority, AuthorityPosture::DENY_ALL);
        proposal = json!({"artifact":learner.info,"dataset":r.dataset_digest.to_string(),"generation":c.candidate_generation.get(),
    "elapsed_micros":c.elapsed_micros,"numerical_buffer_bound":c.peak_working_bytes});
        "candidate_only"
    } else {
        assert_eq!(out, Ok(CellUpdateOutcomeV1::NoUpdate));
        assert_eq!(learner.calls, 1);
        if phase == "verify" {
            let (expected, info, _) = edited(def, &r, base, key);
            assert!(
                fs::read("proposal/candidate").unwrap() == expected,
                "candidate mismatch"
            );
            assert!(
                fs::read("proposal/dataset").unwrap() == b,
                "dataset mismatch"
            );
            proposal = info;
        }
        "no_update"
    };
    assert_eq!(before, owner.snapshot(&scope("run1")).unwrap());
    json!({"outcome":status,"port_calls":learner.calls,"proposal":proposal,"pre_dispatch_refusals":3,
 "snapshot_unchanged":true,"live_generation":def.runtime.generation.get()})
}
