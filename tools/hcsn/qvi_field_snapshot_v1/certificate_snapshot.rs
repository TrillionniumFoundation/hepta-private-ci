//! Additive field snapshot interface. No model update or forward call.
#[derive(Clone, Debug)]
pub struct Snapshot {
    pub physical: [f64; 11],
    pub span: f64,
    pub dt: f64,
    pub k: f64,
    pub call_scale: f64,
    pub call: [f64; super::ACTIVE],
    pub psi: [f64; super::ACTIVE],
    pub waiting: [f64; super::AGE],
    pub delta: f64,
    pub missing: f64,
}

fn copy_fields(fields: &super::PhaseFields) -> Snapshot {
    Snapshot {
        physical: super::CONSTANTS,
        span: super::SPAN,
        dt: super::DT,
        k: fields.k,
        call_scale: fields.call_scale,
        call: fields.call,
        psi: fields.psi,
        waiting: fields.waiting,
        delta: fields.delta,
        missing: fields.missing,
    }
}

/// Exact bit copies of the fields already stored in this live Model.
/// Does not call PhaseFields::new, exp, forward, or any derivative routine.
pub fn from_model(model: &super::Model) -> Snapshot {
    copy_fields(&model.fields)
}

/// A NEW native constructor instance, not recovery of a previous run's fields.
/// The standalone collector uses this once, without constructing a Model.
pub fn capture_fresh() -> Snapshot {
    let fields = super::PhaseFields::new();
    copy_fields(&fields)
}
