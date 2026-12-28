use std::fmt::Debug;
use std::io::Cursor;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use crate::modality_portfolio::ConfigV1;
use crate::modality_portfolio::ModalityV1;
use crate::modality_portfolio::PhaseV1;
use crate::modality_portfolio::PolicyV1;
use crate::modality_portfolio::SessionV1;
use crate::modality_portfolio::SnapshotV1;

use super::JointProtocolError;

type Row<'a> = (&'a str, &'a str, &'a str, &'a str, &'a str);

const ROWS: [Row<'static>; 5] = [
    ("s0", "EMIT", "n0", "0", "e0"),
    ("s1", "REFINE_text", "n0", "-2147483648", "e1"),
    ("s2", "REFINE_audio", "n0", "2147483648", "e2"),
    ("s3", "REFINE_image", "n0", "-1073741824", "e3"),
    ("s4", "REFINE_video", "n0", "1073741824", "e4"),
];

fn must<T, E: Debug>(value: Result<T, E>) -> T {
    value.unwrap_or_else(|error| panic!("unexpected error: {error:?}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn owner(policy: PolicyV1) -> SessionV1 {
    must(SessionV1::new(ConfigV1 {
        session_id: 1,
        q_index: 0,
        q_digest: digest("q"),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: ["l0", "l1", "l2", "l3"].map(digest),
        policy,
    }))
}

fn request(owner: &SessionV1, entries: &[(&str, &str)], rows: &[Row<'_>]) -> Vec<String> {
    let state = owner.snapshot();
    let mut fields = vec![
        "MP1".into(),
        "JOINT_CHOOSE_V1".into(),
        state.session_id.to_string(),
        state.version.to_string(),
        state.remaining_macs.to_string(),
    ];
    fields.extend(state.counts.map(|count| count.to_string()));
    fields.extend(state.latent_digests.map(|hash| hash.to_string()));
    fields.extend(["1.0".into(), digest("net-reward-contract").to_string()]);
    fields.push(entries.len().to_string());
    for (id, value) in entries {
        fields.extend([(*id).into(), (*value).into()]);
    }
    fields.push(rows.len().to_string());
    for (id, action, next, reward, evidence) in rows {
        fields.extend([
            (*id).into(),
            (*action).into(),
            (*next).into(),
            (*reward).into(),
            digest(evidence).to_string(),
        ]);
    }
    fields
}

fn call(current: &mut Option<SessionV1>, fields: &[String]) -> Result<String, JointProtocolError> {
    super::command(
        current,
        &fields.iter().map(String::as_str).collect::<Vec<_>>(),
    )
}

#[test]
fn complete_joint_menu_selects_once_and_stays_pending() {
    let initial = owner(PolicyV1::Adaptive);
    let before = initial.snapshot();
    let fields = request(&initial, &[("n0", "0")], &ROWS);
    let mut current = Some(initial);
    let reply = must(call(&mut current, &fields));
    assert_eq!(
        current.as_ref().expect("owner").snapshot(),
        SnapshotV1 {
            version: 1,
            remaining_macs: before.remaining_macs - 8_704,
            counts: [0, 1, 0, 0],
            phase: PhaseV1::AwaitRefinement(ModalityV1::Audio),
            ..before
        }
    );
    let parts = reply.split('\t').collect::<Vec<_>>();
    assert_eq!(
        (parts[13], must(parts[14].parse::<f64>()), &parts[20..25]),
        ("REFINE_audio", 0.5, &["5", "10", "15", "25", "31"][..])
    );
    let pending = current.clone();
    assert!(call(&mut current, &fields).is_err());
    assert_eq!(current, pending);
}

#[test]
fn joint_correlation_changes_choice_with_identical_marginals() {
    let initial = owner(PolicyV1::Adaptive);
    let before = initial.snapshot();
    let rows = [
        ("s0", "EMIT", "low", "-4294967296", "e0"),
        ("s1", "EMIT", "high", "4294967296", "e1"),
        ("s2", "REFINE_text", "high", "-4294967296", "e2"),
        ("s3", "REFINE_text", "low", "4294967296", "e3"),
        ("s4", "REFINE_audio", "zero", "-4294967296", "e4"),
        ("s5", "REFINE_image", "zero", "-4294967296", "e5"),
        ("s6", "REFINE_video", "zero", "-4294967296", "e6"),
    ];
    let fields = request(
        &initial,
        &[("low", "-1"), ("high", "1"), ("zero", "0")],
        &rows,
    );
    let mut current = Some(initial);
    let reply = must(call(&mut current, &fields));
    assert_eq!(
        current.as_ref().expect("owner").snapshot(),
        SnapshotV1 {
            version: 1,
            remaining_macs: before.remaining_macs - 8_704,
            counts: [1, 0, 0, 0],
            phase: PhaseV1::AwaitRefinement(ModalityV1::Text),
            ..before
        }
    );
    assert_eq!(reply.split('\t').nth(/*n*/ 13), Some("REFINE_text"));
}

#[test]
fn clean_menu_uses_one_supported_action_and_original_emit_cost() {
    let initial = owner(PolicyV1::Clean);
    let before = initial.snapshot();
    let fields = request(&initial, &[("n0", "0")], &ROWS[..1]);
    let mut current = Some(initial);
    let reply = must(call(&mut current, &fields));
    assert_eq!(
        current.as_ref().expect("owner").snapshot(),
        SnapshotV1 {
            version: 1,
            remaining_macs: before.remaining_macs - 330_240,
            phase: PhaseV1::AwaitOutputs,
            ..before
        }
    );
    let parts = reply.split('\t').collect::<Vec<_>>();
    assert_eq!(&parts[20..25], &["1", "2", "3", "5", "1"]);
    assert_eq!(&parts[25..], &["0000000000000000"; 5]);
}

#[test]
fn invalid_law_and_stale_snapshot_leave_the_entire_owner_unchanged() {
    let initial = owner(PolicyV1::Adaptive);
    let base = request(&initial, &[("n0", "0")], &ROWS);
    let mut cases = vec![request(&initial, &[("n0", "0")], &ROWS[..4])];
    for (index, value) in [
        (3, "1"),
        (4, "0"),
        (13, "NaN"),
        (15, "17"),
        (18, "33"),
        (21, "absent"),
        (22, "4294967297"),
    ] {
        let mut fields = base.clone();
        fields[index] = value.into();
        cases.push(fields);
    }
    let mut duplicate = base;
    duplicate[28] = duplicate[23].clone();
    cases.push(duplicate);
    for fields in cases {
        let mut current = Some(initial.clone());
        let before = current.clone();
        assert!(call(&mut current, &fields).is_err());
        assert_eq!(current, before);
    }
    let mut clean = Some(owner(PolicyV1::Clean));
    let before = clean.clone();
    let fields = request(clean.as_ref().expect("owner"), &[("n0", "0")], &ROWS);
    assert!(call(&mut clean, &fields).is_err());
    assert_eq!(clean, before);
}

#[test]
fn original_protocol_requires_output_ack_after_joint_choice() {
    let initial = owner(PolicyV1::Clean);
    let state = initial.snapshot();
    let [l0, l1, l2, l3] = state.latent_digests;
    let q = digest("q");
    let init = format!(
        "MP1\tINIT\t1\t0\t{q}\t351232\t3584\t2\t6656\t69632\t53248\t200704\t8704\t8704\t8704\t8704\t{l0}\t{l1}\t{l2}\t{l3}\tCLEAN\t-\n"
    );
    let choose = request(&initial, &[("n0", "0")], &ROWS[..1]).join("\t");
    let incomplete = format!("{init}{choose}\n");
    let mut output = Vec::new();
    let error = super::super::run(Cursor::new(incomplete.as_bytes()), &mut output)
        .expect_err("missing ack");
    assert_eq!(error.kind(), std::io::ErrorKind::UnexpectedEof);
    let joint = state.joint_digest();
    let [t, a, i, v] = ["text", "audio", "image", "video"].map(digest);
    let complete = format!(
        "{incomplete}MP1\tEMITTED\t1\t1\t{joint}\ttext\t{t}\taudio\t{a}\timage\t{i}\tvideo\t{v}\n"
    );
    output.clear();
    must(super::super::run(Cursor::new(complete), &mut output));
    let replies = must(String::from_utf8(output));
    assert_eq!(replies.lines().count(), 3);
    assert!(replies.lines().all(|line| line.starts_with("MP1\tOK\t")));
    assert!(replies.lines().last().expect("ack").contains("\tsealed\t"));
}
