//! Call counts are emitted directly to the test harness diagnostic stream.
use super::*;
use crate::hcsn_role_editor::{self as guard, HostPolicy, Ticket};
use pretty_assertions::assert_eq;
use std::io::Write;

struct Case {
    definition: guard::Definition,
    owner: guard::Owner,
    fixture: Fixture,
    calibration: Calibration,
    req: CellUpdateRequestV1,
    policy: HostPolicy,
}

impl Case {
    fn prepare(index: usize, mode: CellUpdateModeV1) -> Self {
        let (family, role) = MAP[index];
        let base = base_with_bank();
        let (mut desc, metrics) = super::super::super::super::roles::describe(&base, role);
        desc.capability_profile.update_mode = mode;
        let definition = checked(base.bind_role(family, &scope("run1"), desc, metrics));
        let policy = HostPolicy {
            family,
            role,
            mode,
            principal: scope("run1").principal_digest,
            module: id("proposal"),
            role_definition: checked(definition.semantic_digest()),
        };
        let fixture = Fixture::new();
        put_once(&fixture.0.join(PARENT), &bank_bytes());
        checked(fs::create_dir(fixture.0.join("candidates")));
        let mut owner = checked(open_typed(&fixture, definition.clone()));
        let enc = EventEncoder(Cell::new(0));
        let mut model = RecordedModel::default();
        commit(
            &mut owner,
            &definition,
            &CellRoleEncoderV1(&enc),
            &mut model,
            request("start", 10, 0),
        );
        let prior = checked(owner.snapshot(&scope("run1")))
            .checkpoint
            .unwrap_or_else(|| panic!("prior"));
        commit(
            &mut owner,
            &definition,
            &CellRoleEncoderV1(&enc),
            &mut model,
            request("calibrate", 23, 7),
        );
        let current = checked(owner.snapshot(&scope("run1")))
            .checkpoint
            .unwrap_or_else(|| panic!("state"));
        let signal = current
            .signals_q24()
            .next()
            .unwrap_or_else(|| panic!("signal"));
        assert_eq!(signal, 3_195_232);
        let calibration = Calibration {
            previous: prior.state_q30()[0],
            drive: model.features[1][0],
            before: signal,
            target: signal + DELTA_Q24,
        };
        let req = proposal(&definition, &calibration, "approved");
        assert_eq!((model.calls, model.reads, enc.0.get()), (2, 0, 2));
        Self {
            definition,
            owner,
            fixture,
            calibration,
            req,
            policy,
        }
    }

    fn ticket(&self) -> Result<Ticket, CellExecutionError> {
        Ticket::bind(
            &self.definition,
            &self.owner,
            self.policy.clone(),
            &self.req,
        )
    }

    fn call(
        &self,
        label: &str,
        ticket: Result<Ticket, CellExecutionError>,
        req: &CellUpdateRequestV1,
        data: &Calibration,
        expectation: &str,
    ) {
        let before = image(&self.fixture, &self.owner);
        assert!(artifacts(&self.fixture).is_empty());
        let mut counts = guard::Calls::default();
        let reads = Cell::new(0_u32);
        let mut writes = 0;
        let result = ticket.and_then(|ticket| {
            guard::propose_bound(
                &self.definition,
                &self.owner,
                ticket,
                req,
                &checked(data.bytes().try_into()),
                || {
                    reads.set(reads.get() + 1);
                    let b = fs::read(self.fixture.0.join(PARENT))
                        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
                    if expectation == "bad_parent" {
                        let mut altered = b;
                        altered[0] ^= 1;
                        Ok(altered)
                    } else {
                        Ok(b)
                    }
                },
                &mut counts,
            )
        });
        assert_eq!(reads.get(), counts.parent_load);
        let dimensions = (
            counts.learner,
            counts.parent_load,
            counts.external_start,
            counts.candidate_return,
        );
        match expectation {
            "deny" => {
                assert!(result.is_err());
                assert_eq!(dimensions, (0, 0, 0, 0));
            }
            "no_update" => {
                assert!(matches!(result, Ok(None)));
                assert_eq!(dimensions, (1, 0, 0, 0));
            }
            "bad_parent" => {
                assert!(matches!(
                    result,
                    Err(CellExecutionError::IncompatibleBundle)
                ));
                assert_eq!(dimensions, (1, 1, 0, 0));
            }
            "cost" => {
                assert!(matches!(result, Err(CellExecutionError::InvalidInput)));
                assert_eq!(dimensions, (1, 1, 1, 0));
            }
            "candidate" => {
                let detached = checked(result).unwrap_or_else(|| panic!("candidate"));
                assert_eq!(dimensions, (1, 1, 1, 1));
                verify_edit(&before.parent_bytes, &detached.bytes, data);
                let c = &detached.candidate;
                assert_eq!(c.authority, AuthorityPosture::DENY_ALL);
                assert_eq!(
                    c.candidate_artifact_digest,
                    Digest32::of_bytes(&detached.bytes)
                );
                assert_eq!(c.changed_parameters, vec![id(PARAMETER)]);
                guard::check_mutations(req, c, &detached.bytes);
                let path = self.fixture.0.join("candidates").join("detached");
                put_once(&path, &detached.bytes);
                writes += 1;
                assert_eq!(checked(fs::read(path)), detached.bytes);
            }
            _ => panic!("case"),
        }
        assert_eq!(artifacts(&self.fixture).len(), writes);
        assert_eq!(image(&self.fixture, &self.owner), before);
        checked(writeln!(
            std::io::stderr().lock(),
            "HCSN31C,{label},{expectation},{},{},{},{},{},{}",
            counts.learner,
            reads.get(),
            counts.parent_load,
            counts.external_start,
            counts.candidate_return,
            writes
        ));
    }
}

const MODES: [CellUpdateModeV1; 4] = [
    CellUpdateModeV1::InferenceOnly,
    CellUpdateModeV1::OutcomeProposal,
    CellUpdateModeV1::OnlineConstrained,
    CellUpdateModeV1::BatchCandidate,
];

#[test]
fn bound_policy_68_call_receipts_across_reopen() {
    for i in 0..MAP.len() {
        for (j, mode) in MODES.into_iter().enumerate() {
            let mut case = Case::prepare(i, mode);
            let before = image(&case.fixture, &case.owner);
            let ticket = case.ticket();
            let denied = j == 0;
            assert_eq!(ticket.is_err(), denied);
            drop(case.owner);
            case.owner = checked(open_typed(&case.fixture, case.definition.clone()));
            assert_eq!(image(&case.fixture, &case.owner), before);
            case.call(
                &format!("binding-{i}-{j}"),
                ticket,
                &case.req,
                &case.calibration,
                if denied { "deny" } else { "candidate" },
            );
            drop(case.owner);
            let recovered = checked(open_typed(&case.fixture, case.definition.clone()));
            assert_eq!(image(&case.fixture, &recovered), before);
        }
    }
}

#[test]
fn policy_request_and_owner_mismatches_never_open_parent() {
    let case = Case::prepare(2, MODES[1]);
    for i in 0..6 {
        let mut claim = case.policy.clone();
        match i {
            0 => claim.mode = MODES[3],
            1 => claim.family = CellFamilyV1::Verification,
            2 => claim.role = CellRoleV1::Communication,
            3 => claim.principal = d("other"),
            4 => claim.module = id("observer"),
            _ => claim.role_definition = d("other-role"),
        }
        let rejected = Ticket::bind(&case.definition, &case.owner, claim, &case.req);
        assert!(rejected.is_err());
        case.call(
            &format!("claim-{i}"),
            rejected,
            &case.req,
            &case.calibration,
            "deny",
        );
    }
    for i in 0..17 {
        let mut req = case.req.clone();
        match i {
            0 => req.proposal_id = id("misrouted"),
            1 => req.scope.run_id = id("other-run"),
            2 => req.scope.principal_digest = d("other-principal"),
            3 => req.base_bundle_digest = d("other-bank"),
            4 => req.source_frontier = d("other-frontier"),
            5 => req.dataset_digest = d("other-packet"),
            6 => req.credit_profile_digest = d("other-credit"),
            7 => req.trainable_mask_digest = d("other-mask"),
            8 => req.trainable_parameters[0] = id("unlisted"),
            9 => req.from_generation = req.candidate_generation,
            10 => req.candidate_generation = req.from_generation,
            11 => req.dataset_bytes += 1,
            12 => req.budget.maximum_dataset_bytes += 1,
            13 => req.budget.maximum_steps += 1,
            14 => req.budget.maximum_elapsed_micros -= 1,
            15 => req.budget.maximum_working_bytes -= 1,
            _ => req.trainable_parameters.push(id(PARAMETER)),
        }
        case.call(
            &format!("request-{i}"),
            case.ticket(),
            &req,
            &case.calibration,
            "deny",
        );
    }
    for (i, other) in [
        Case::prepare(2, MODES[0]),
        Case::prepare(2, MODES[2]),
        Case::prepare(3, MODES[1]),
    ]
    .into_iter()
    .enumerate()
    {
        assert_eq!(case.req, other.req);
        other.call(
            &format!("old-seal-{i}"),
            case.ticket(),
            &case.req,
            &case.calibration,
            "deny",
        );
        let rejected = Ticket::bind(
            &case.definition,
            &other.owner,
            case.policy.clone(),
            &case.req,
        );
        assert!(rejected.is_err());
        case.call(
            &format!("owner-{i}"),
            rejected,
            &case.req,
            &case.calibration,
            "deny",
        );
    }
    let mut altered = case.calibration.clone();
    altered.previous[0] ^= 1 << 20;
    case.call("corrupt-data", case.ticket(), &case.req, &altered, "deny");
    let req = proposal(&case.definition, &altered, "approved");
    let ticket = Ticket::bind(&case.definition, &case.owner, case.policy.clone(), &req);
    case.call("divergent-predecessor", ticket, &req, &altered, "deny");
}

#[test]
fn a_new_commit_invalidates_the_same_frontier_ticket() {
    let mut case = Case::prepare(2, MODES[3]);
    let old = case.ticket();
    assert!(old.is_ok());
    let enc = EventEncoder(Cell::new(0));
    commit(
        &mut case.owner,
        &case.definition,
        &CellRoleEncoderV1(&enc),
        &mut RecordedModel::default(),
        request("advanced", 41, 4),
    );
    assert_eq!(
        checked(case.owner.snapshot(&case.req.scope)).source_frontier,
        case.req.source_frontier
    );
    case.call("advanced-owner", old, &case.req, &case.calibration, "deny");
}

#[test]
fn post_dispatch_cost_and_input_guards_do_not_publish() {
    let mut case = Case::prepare(2, MODES[2]);
    case.call(
        "invalid-parent",
        case.ticket(),
        &case.req,
        &case.calibration,
        "bad_parent",
    );
    case.req.budget.maximum_working_bytes = BANK_BYTES as u64;
    case.call(
        "over-budget",
        case.ticket(),
        &case.req,
        &case.calibration,
        "cost",
    );
    let mut unchanged = case.calibration.clone();
    unchanged.target = unchanged.before;
    case.req = proposal(&case.definition, &unchanged, "unchanged");
    case.call(
        "unchanged",
        case.ticket(),
        &case.req,
        &unchanged,
        "no_update",
    );
}
