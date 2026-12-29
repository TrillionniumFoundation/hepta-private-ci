"""Generate a test-only patch against the exact timed-response fixture."""
from pathlib import Path
from hashlib import sha256
import difflib
import runpy


HERE = Path(__file__).resolve().parent
BASE = HERE.with_name("causal_timed_20261229")/"build.py"
FILE = "codex-rs/hepta-neuron/src/causal_reopen.rs"
if sha256(BASE.read_bytes()).hexdigest() != "dd2044d9b5fc9c1fd6edb2f384a5f0d47e9073e9e503bad15387cc52ce1e3d50":
    raise ValueError("unexpected timed builder")
before = runpy.run_path(str(BASE))["code"]
if sha256(before.encode()).hexdigest() != "0fc444a56c9f5a6f4077f83d9c3abac9d37baff476db4a63cbf5f56a8612a041":
    raise ValueError("unexpected timed source")
code = before.replace("registered_timed_response", "registered_bound_clock")
code = code.replace("HCSN_TIMED_CHILD_V1", "HCSN_BOUND_CLOCK_CHILD_V1")


def replace(old, new):
    global code
    if code.count(old) != 1:
        raise ValueError(old)
    code = code.replace(old, new)


replace("struct Saved {", """struct Saved {
    tag: ClockTag,""")
start = code.index("impl Saved {")
end = code.index("        assert_eq!(r.authority", start)
code = code[:start] + r'''// A fixed, trusted test-clock epoch. No claim about OS or device continuity.
const CLOCK_EPOCH: u64 = 2026122901;

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct ClockTag {
    epoch: u64,
    scope: String,
    operation: String,
    semantic: String,
    request_id: String,
    feature: String,
    model_input: String,
    generation: u64,
    definition: String,
    frontier: String,
    writer_epoch: u64,
    revision: u64,
    deadline: u64,
}

impl ClockTag {
    fn new(snapshot: &crate::CellOwnerSnapshotV1, req: &CellStepInputV1,
           semantic: Digest32, feature: &NeuronFeatureRequestV1) -> Self {
        assert_eq!(snapshot.scope, req.scope);
        assert_eq!(snapshot.source_frontier, req.source_frontier);
        Self {
            epoch: CLOCK_EPOCH,
            scope: req.scope.digest().to_string(),
            operation: req.operation_id.as_str().to_owned(),
            semantic: semantic.to_string(),
            request_id: feature.request_id.as_str().to_owned(),
            feature: checked(codex_hepta_infer_core::neuron_feature_request_digest_v1(feature)).to_string(),
            model_input: feature.input_digest.to_string(),
            generation: feature.generation.get(),
            definition: snapshot.definition_digest.to_string(),
            frontier: snapshot.source_frontier.to_string(),
            writer_epoch: snapshot.writer_epoch,
            revision: snapshot.revision,
            deadline: req.deadline_micros,
        }
    }
}

// Separate recorded evidence for the dispatch sample. The test trusts this
// file's owner. A checksum is not an independent signature or device clock.
#[derive(Clone)]
struct ClockGuard {
    expected: ClockTag,
    admitted: u64,
    settled: Option<u64>,
    witness: Vec<u8>,
}

impl ClockGuard {
    fn load(files: &Files, owner: &Journal, spec: &Spec, req: &CellStepInputV1,
            pending: &crate::CellInferenceAdmissionV1) -> Self {
        assert_eq!(pending.snapshot, checked(owner.snapshot(&req.scope)));
        assert_eq!(pending.operation_id, req.operation_id);
        assert_eq!(pending.deadline_micros, req.deadline_micros);
        assert_eq!(pending.semantic_request_digest,
                   checked(canonical_cell_step_request_digest_v1(&spec.definition, req)));
        let feature = crate::cell_inference::feature_request(&pending.model_request);
        Self {
            expected: ClockTag::new(&pending.snapshot, req, pending.semantic_request_digest, &feature),
            admitted: pending.admitted_at_micros,
            settled: pending.host_queue_age_micros,
            witness: checked(fs::read(files.0.join("clock"))),
        }
    }

    fn verify(&self, bytes: &[u8], c: &NeuronRuntimeConfigV1, request: &NeuronFeatureRequestV1,
              max: u64) -> Option<(NeuronFeatureReceiptV1, u64)> {
        let r = Saved::decode(bytes, c, request).ok()?;
        let saved: Saved = serde_json::from_slice(bytes).ok()?;
        let [start, stop] = saved.sampled;
        let age = stop.checked_sub(start)?;
        if saved.tag != self.expected || start != self.admitted || age > max
            || stop >= self.expected.deadline || self.settled.is_some_and(|v| v != age)
            || saved.tag.feature != r.request_digest.to_string()
            || self.witness.as_slice() != saved.checksum.as_bytes()
        {
            return None;
        }
        Some((r, age))
    }

    fn negative_cases(&self, good: &[u8], c: &NeuronRuntimeConfigV1,
                      request: &NeuronFeatureRequestV1, max: u64) {
        // All hostile-to-consistency variants are re-encoded with a VALID
        // checksum. The feature receipt remains valid. First 16 cases also
        // supply a matching file to isolate admission checks from file checks.
        for index in 0..17 {
            let mut w: Saved = checked(serde_json::from_slice(good));
            match index {
                0 => w.sampled = [w.sampled[0]+1, w.sampled[1]+1], // Same interval.
                1 => w.tag.epoch += 1,
                2 => w.tag.operation.push_str("-other"),
                3 => w.tag.scope = d("other-scope").to_string(),
                4 => w.tag.semantic = d("other-request").to_string(),
                5 => w.tag.request_id.push_str("-other"),
                6 => w.tag.feature = d("other-feature").to_string(),
                7 => w.tag.model_input = d("other-input").to_string(),
                8 => w.tag.generation += 1,
                9 => w.tag.definition = d("other-definition").to_string(),
                10 => w.tag.frontier = d("other-frontier").to_string(),
                11 => w.tag.writer_epoch += 1,
                12 => w.tag.revision += 1,
                13 => w.tag.deadline += 1,
                14 => w.sampled[1] = w.sampled[0]-1,
                15 => w.sampled[1] = w.tag.deadline,
                16 => w.sampled[1] += 1, // In bounds but not the host sample.
                _ => unreachable!(),
            }
            w.checksum = Saved::bind(checked(w.receipt.parse()), w.sampled, &w.tag);
            let encoded = checked(serde_json::to_vec(&w));
            assert!(Saved::decode(&encoded, c, request).is_ok());
            let mut g = self.clone();
            if index != 16 {
                g.witness = w.checksum.into_bytes();
            }
            assert!(g.verify(&encoded, c, request, max).is_none(), "accepted case {index}");
        }
        let mut missing = self.clone();
        missing.witness.clear();
        assert!(missing.verify(good, c, request, max).is_none());
        assert!(self.verify(good, c, request, 0).is_none());
    }
}

impl Saved {
    fn bind(d: Digest32, pair: [u64;2], tag: &ClockTag) -> String {
        let mut b = b"hepta.test.timed.response.v2".to_vec();
        b.extend_from_slice(d.as_array());
        for value in pair { b.extend_from_slice(&value.to_le_bytes()); }
        b.extend_from_slice(&checked(serde_json::to_vec(tag)));
        Digest32::of_bytes(&b).to_string()
    }

    fn persist(name: &str, r: &NeuronFeatureReceiptV1, pair: [u64; 2], tag: &ClockTag) {
''' + code[end:]
replace("            checksum: Self::bind(r.receipt_digest,pair),", """            checksum: Self::bind(r.receipt_digest,pair,tag),
            tag: tag.clone(),""")
replace("        let mut out = checked(OpenOptions::new()", """        if name == "second" {
            let mut evidence = checked(OpenOptions::new().create_new(true).write(true).open("clock"));
            checked(evidence.write_all(wire.checksum.as_bytes()));
            checked(evidence.sync_all());
        }
        let mut out = checked(OpenOptions::new()""")
replace("Self::bind(r.receipt_digest,w.sampled)", "Self::bind(r.receipt_digest,w.sampled,&w.tag)")
replace("struct ChildPort<'a> {", """struct ChildPort<'a> {
    tag: ClockTag,""")
replace("&r, self.samples.get());", "&r, self.samples.get(), &self.tag);")
replace("            samples: &samples,", """            tag: ClockTag::new(&prepared.snapshot, &prepared.input,
                checked(canonical_cell_step_request_digest_v1(def, &prepared.input)),
                &crate::cell_inference::feature_request(&prepared.model_request)),
            samples: &samples,""")
replace('for name in ["first", "second"]', 'for name in ["first", "second", "clock"]')
replace("struct ReadOnly<'a> {", """struct ReadOnly<'a> {
    guard: Option<&'a ClockGuard>,
    max: u64,""")
replace("        self.response.map(|b| Saved::decode(b, self.runtime, request)).transpose()", """        self.response.map(|b| {
            self.guard.and_then(|g| g.verify(b, self.runtime, request, self.max))
                .map(|pair| pair.0).ok_or(NeuronModelError::Rejected)
        }).transpose()""")
replace("        let parse = |b:&[u8]| Saved::recover_age(b,&def.runtime,&feature,req.deadline_micros,\n                                                def.max_queue_age_micros);",
        """        let guard = ClockGuard::load(files, &owner, &spec, &req, saved);
        let parse = |b:&[u8]| guard.verify(b, &def.runtime, &feature, def.max_queue_age_micros)
            .map(|(r, age)| (r.request_digest, age));
        guard.negative_cases(&good, &def.runtime, &feature, def.max_queue_age_micros);
        assert_eq!(checked(owner.pending_inference(&req.scope)), pending);""")
replace("            let mut port = ReadOnly { runtime:", """            assert!(!files.0.join("clock").exists());
            let mut port = ReadOnly { guard: None, max: def.max_queue_age_micros, runtime:""")
replace("        let good = checked(fs::read(&second));", """        let guard = ClockGuard::load(files, &owner, &spec, &req, saved);
        let good = checked(fs::read(&second));
        let feature = crate::cell_inference::feature_request(&saved.model_request);
        guard.negative_cases(&good, &def.runtime, &feature, def.max_queue_age_micros);""")
if code.count("let mut ro = ReadOnly { runtime:") != 2:
    raise ValueError("readback construction")
code = code.replace("let mut ro = ReadOnly { runtime:",
                    "let mut ro = ReadOnly { guard: Some(&guard), max: def.max_queue_age_micros, runtime:")

patch = "".join(difflib.unified_diff(before.splitlines(True), code.splitlines(True),
                                     fromfile="a/"+FILE, tofile="b/"+FILE))
if __name__ == "__main__":
    target = HERE/"clockbind.patch"
    if target.exists():
        if patch.encode() != target.read_bytes():
            raise ValueError("unexpected existing patch")
    else:
        with target.open("xb") as f:
            f.write(patch.encode())
    print(sha256(code.encode()).hexdigest())
