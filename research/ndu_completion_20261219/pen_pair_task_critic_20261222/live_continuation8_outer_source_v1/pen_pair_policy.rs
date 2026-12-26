//! Thin fixed PEN experiment caller. No files, labels, process owner or hidden readout.
use codex_hepta_neuron::{
    HcsnPenPhaseV1, HcsnPenPointViewV1, HcsnPenPointWorkV1,
    HcsnPenPortfolioActionV1 as Action, HcsnPenPortfolioModeV1,
    HcsnPenPortfolioV1, HcsnPenPortfolioViewV1,
};
use codex_hepta_types::Digest32;

pub const MODEL_SHA: &str = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74";
pub const MENU: [[u8; 2]; 3] = [[8, 4], [6, 6], [4, 8]];
pub const CRITIC_BYTES: usize = 7776;

pub struct FixedPenV1 { model: HcsnPenPhaseV1 }
impl FixedPenV1 {
    pub fn load(bytes: &[u8]) -> Result<Self, String> {
        let pin: Digest32 = MODEL_SHA.parse().map_err(|e| format!("{e}"))?;
        HcsnPenPhaseV1::load(bytes, pin).map(|model| Self { model })
            .map_err(|e| format!("{e}"))
    }
}

#[derive(Clone, Debug)]
pub struct PrefixRowV1 {
    pub stop: u8,
    pub common_four: [u32; 96],
    pub logits: [u32; 10],
    pub predicted_class: u8,
    pub final_view: HcsnPenPointViewV1,
}
#[derive(Default, Debug)]
pub struct PrefixReceiptV1 {
    pub begin_attempts: u8,
    pub class_comparisons: u16,
    pub completed: Vec<PrefixRowV1>,
    pub current: Option<HcsnPenPointViewV1>,
    pub first_error: Option<String>,
    pub done: bool,
}
fn state_words(v: &HcsnPenPointViewV1) -> [u32; 96] {
    let mut out = [0; 96];
    for (k, part) in [&v.voltage, &v.filtered, &v.sum, &v.last].iter().enumerate() {
        out[24*k..24*(k+1)].copy_from_slice(*part);
    }
    out
}
/// Three FRESH, fully paid sessions. Emit closes; no clone/restore/free prefix head.
pub fn collect_prefixes(model: &FixedPenV1, input: [u8; 16], r: &mut PrefixReceiptV1)
    -> Result<(), String>
{
    if r.begin_attempts != 0 || !r.completed.is_empty() || r.current.is_some()
        || r.first_error.is_some() || r.class_comparisons != 0 || r.done {
        return Err("fresh_prefix_receipt".into());
    }
    let answer: Result<(), String> = (|| {
        for stop in [4, 6, 8] {
            r.begin_attempts += 1;
            let mut s = model.model.start_point_session_v1(&input,
                HcsnPenPointWorkV1::full_pass_limit()).map_err(|e| format!("{e}"))?;
            r.current = Some(s.view());
            let mut common = [0; 96];
            for k in 1..=stop {
                let attempt = s.refine();
                r.current = Some(s.view());
                attempt.map_err(|e| format!("{e}"))?;
                if k == 4 { common = state_words(&s.view()); }
            }
            if r.completed.iter().any(|row| row.common_four != common) {
                return Err("fresh_sessions_common_prefix_words".into());
            }
            let attempt = s.emit();
            r.current = Some(s.view());
            let output = attempt.map_err(|e| format!("{e}"))?;
            r.class_comparisons += 9;
            r.completed.push(PrefixRowV1 { stop, common_four: common,
                logits: output.logits.map(f32::to_bits), predicted_class: output.class(),
                final_view: s.view() });
        }
        r.done = true;
        Ok(())
    })();
    if let Err(ref e) = answer { r.first_error = Some(e.clone()); }
    answer
}

/// Values are a learned conditional terminal-moment estimate, not production NDU Q.
pub struct PairCriticV1 { mean: [f64; 192], scale: [f64; 192], weights: [[f64; 193]; 3] }
impl PairCriticV1 {
    /// The external owner authenticates both expected digests. No label field is accepted.
    pub fn load(bytes: &[u8], expected: Digest32, expected_data: Digest32)
        -> Result<Self, String>
    {
        let mp: Digest32 = MODEL_SHA.parse().map_err(|e| format!("{e}"))?;
        if bytes.len() != CRITIC_BYTES || expected.is_zero() || expected_data.is_zero()
            || Digest32::of_bytes(bytes) != expected || &bytes[..8] != b"PNPCR001"
            || bytes[8..40] != mp.into_array() || bytes[40..72] != expected_data.into_array() {
            return Err("critic_exact_format_model_data_identity".into());
        }
        let mut p = 72;
        let mut take = || {
            let value = f64::from_le_bytes(bytes[p..p+8].try_into().expect("fixed checked size"));
            p += 8; value
        };
        let mean = std::array::from_fn(|_| take());
        let scale = std::array::from_fn(|_| take());
        let weights = std::array::from_fn(|_| std::array::from_fn(|_| take()));
        let value = Self { mean, scale, weights };
        if value.mean.iter().chain(value.scale.iter()).chain(value.weights.iter().flatten())
            .any(|v| !v.is_finite()) || value.scale.iter().any(|v| *v < 1e-6) {
            return Err("finite_critic_and_fixed_scale_floor".into());
        }
        Ok(value)
    }
    fn choose(&self, words: [u32; 192], work: &mut [u64; 6])
        -> Result<(usize, [f64; 3]), String>
    {
        // work: f32->f64, subtraction, division, multiplication, addition, comparison.
        let mut z = [0.0; 192];
        for i in 0..192 {
            work[0] += 1;
            let x = f64::from(f32::from_bits(words[i]));
            if !x.is_finite() { return Err("finite_observed_state".into()); }
            work[1] += 1; let centered = x - self.mean[i];
            work[2] += 1; z[i] = centered / self.scale[i];
            if !z[i].is_finite() { return Err("finite_standardized_state".into()); }
        }
        let mut scores = [0.0; 3];
        for a in 0..3 {
            let mut value = self.weights[a][192];
            for (j, feature) in z.iter().enumerate() {
                work[3] += 1; let term = self.weights[a][j] * feature;
                work[4] += 1; value += term;
            }
            if !value.is_finite() { return Err("finite_moment_estimate".into()); }
            scores[a] = value;
        }
        let mut best = 0;
        for a in 1..3 { work[5] += 1; if scores[a] < scores[best] { best = a; } }
        Ok((best, scores))
    }
}
#[derive(Clone, Copy)]
pub enum PairPolicyV1<'a> { Fixed(usize), Learned(&'a PairCriticV1) }
#[derive(Default, Debug)]
pub struct PairReceiptV1 {
    pub started: bool,
    pub start_failure: Option<String>,
    pub start_used: Option<[u64; 15]>,
    pub start_held: Option<[u64; 15]>,
    pub common_words: Option<[u32; 192]>,
    pub selected: Option<usize>,
    pub estimated_moments: Option<[f64; 3]>,
    pub critic_work: [u64; 6],
    pub latest: Option<HcsnPenPortfolioViewV1>,
    pub output_classes: Option<[u8; 2]>,
    pub class_comparisons: u8,
    pub first_error: Option<String>,
    pub done: bool,
}
fn step(s: &mut HcsnPenPortfolioV1<'_>, a: Action, r: &mut PairReceiptV1)
    -> Result<(), String>
{
    let result = s.step(a);
    r.latest = Some(s.view());
    result.map_err(|e| format!("{e}"))
}
/// Inputs have no label or ID. One shared 12-point budget; two actual paid Emits.
pub fn run_pair(model: &FixedPenV1, inputs: [[u8; 16]; 2], policy: PairPolicyV1<'_>,
                r: &mut PairReceiptV1) -> Result<(), String>
{
    if r.started || r.first_error.is_some() || r.done || r.start_failure.is_some()
        || r.start_used.is_some() || r.start_held.is_some() || r.common_words.is_some()
        || r.selected.is_some() || r.estimated_moments.is_some() || r.critic_work != [0; 6]
        || r.latest.is_some() || r.output_classes.is_some() || r.class_comparisons != 0 {
        return Err("fresh_pair_receipt".into());
    }
    if matches!(policy, PairPolicyV1::Fixed(a) if a >= MENU.len()) {
        return Err("fixed_three_actions_only".into());
    }
    r.started = true;
    let limit = HcsnPenPortfolioV1::limit_for_points(12).expect("fixed twelve");
    let mut s = match HcsnPenPortfolioV1::start([&model.model, &model.model], inputs, limit) {
        Ok(s) => s,
        Err(e) => {
            r.start_used = Some(e.used.units); r.start_held = Some(e.held.units);
            r.start_failure = Some(format!("{e}")); r.first_error = Some(format!("{e}"));
            return Err(format!("{e}"));
        }
    };
    r.latest = Some(s.view());
    let answer: Result<(), String> = (|| {
        for _ in 0..4 { step(&mut s, Action::Refine(0), r)?; step(&mut s, Action::Refine(1), r)?; }
        let v = s.view();
        let mut words = [0; 192];
        words[..96].copy_from_slice(&state_words(&v.children[0]));
        words[96..].copy_from_slice(&state_words(&v.children[1]));
        if v.children.iter().any(|c| c.completed_points != 4 || c.attempted_logits.is_some())
            || v.paid_mask != 0 { return Err("common_state_before_any_readout".into()); }
        r.common_words = Some(words);
        let choice = match policy {
            PairPolicyV1::Fixed(a) => a,
            PairPolicyV1::Learned(c) => {
                let (a, values) = c.choose(words, &mut r.critic_work)?;
                r.estimated_moments = Some(values); a
            }
        };
        r.selected = Some(choice);
        for output in 0..2 {
            for _ in 4..MENU[choice][output] { step(&mut s, Action::Refine(output as u8), r)?; }
        }
        for output in 0..2 { step(&mut s, Action::Emit(output), r)?; }
        let v = s.view();
        if v.mode != HcsnPenPortfolioModeV1::Complete || v.paid_mask != 3
            || v.used.units[13] != 12 || v.used.units[9] != 960
            || v.used.units[10] != 48 || v.held.units != [0; 15] {
            return Err("complete_actual_twelve_points_two_heads".into());
        }
        let mut classes = [0; 2];
        for output in 0..2 {
            let logits = v.output_words[output].ok_or("paid_output_words")?;
            let mut best = 0;
            for k in 1..10 {
                r.class_comparisons += 1;
                if f32::from_bits(logits[k]) > f32::from_bits(logits[best]) { best = k; }
            }
            classes[output] = best as u8;
        }
        r.latest = Some(v); r.output_classes = Some(classes); r.done = true;
        Ok(())
    })();
    if let Err(ref e) = answer { r.first_error = Some(e.clone()); }
    answer
}

#[path = "continuation.rs"]
pub mod continuation;
