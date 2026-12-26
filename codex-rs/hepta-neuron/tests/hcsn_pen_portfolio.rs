use std::error::Error;
use codex_hepta_neuron::{
    HcsnPenPhaseErrorV1, HcsnPenPhaseV1, HcsnPenPointErrorV1, HcsnPenPointModeV1,
    HcsnPenPointWorkV1, HcsnPenPortfolioActionV1 as A, HcsnPenPortfolioDpV1 as Dp,
    HcsnPenPortfolioErrorV1 as E, HcsnPenPortfolioModeV1 as Mode,
    HcsnPenPortfolioTableV1 as Table, HcsnPenPortfolioV1 as Portfolio,
};
use codex_hepta_types::Digest32;

const MODEL: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1.bin");
const ROWS: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1-rows.bin");
const MP: &str = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74";
const RP: &str = "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10";

fn profile(case: u8) -> Table {
    assert!((1..=3).contains(&case));
    Table {
        max_points: 1, total_points: if case == 1 { 2 } else { 1 },
        refine_discount_shift: if case == 3 { 1 } else { 0 },
        refine_fee_units: if case == 1 { 1 } else { 0 },
        emit_fee_units: if case == 1 { 1 } else if case == 2 { 0 } else { 64 },
        terminal_units: std::array::from_fn(|i| std::array::from_fn(|j| {
            let a = if i > 0 { 1_i64 } else { 0 }; let b = if j > 0 { 1_i64 } else { 0 };
            match case { 1 => 64 * (4 + a + b - 4 * a * b),
                2 => 64 * (4 + a + 2 * b), _ => if a + b > 0 { 512 } else { 0 } }
        })),
    }
}
fn code(a: A) -> u8 { match a { A::Refine(i) => i, A::Emit(i) => 2 + i } }

/// Independent complete action-word enumeration. No memoized Bellman values.
fn orders(p: &Table, k: [u8; 2], mask: u8, prefix: &mut Vec<A>,
          out: &mut Vec<([u8; 2], Vec<A>)>, visits: &mut usize) {
    *visits += 1; assert!(*visits <= 4096); assert!(prefix.len() <= 4);
    if mask == 3 { out.push((k, prefix.clone())); assert!(out.len() <= 14); return; }
    for c in 0..4 {
        let i = c % 2; if mask & (1 << i) != 0 { continue; }
        let mut next = k; let next_mask;
        let action;
        if c >= 2 { next_mask = mask | (1 << i); action = A::Emit(i as u8); }
        else {
            if k[i] == p.max_points || k[0] + k[1] == p.total_points { continue; }
            next[i] += 1; next_mask = mask; action = A::Refine(i as u8);
        }
        prefix.push(action); orders(p, next, next_mask, prefix, out, visits); prefix.pop();
    }
}
fn evaluate(p: &Table, terminal: [u8; 2], actions: &[A]) -> i128 {
    let factor = 1_i128 << p.total_points;
    let mut y = i128::from(p.terminal_units[usize::from(terminal[0])][usize::from(terminal[1])]) * factor;
    for &action in actions.iter().rev() {
        match action {
            A::Refine(_) => {
                if p.refine_discount_shift == 1 { assert_eq!(y % 2, 0); y /= 2; }
                y -= i128::from(p.refine_fee_units) * factor;
            }
            A::Emit(_) => y -= i128::from(p.emit_fee_units) * factor,
        }
    }
    y
}

#[test]
fn joint_integer_dp_matches_all_action_orders() -> Result<(), Box<dyn Error>> {
    let mut total_orders = 0; let mut total_states = 0; let mut exported = Vec::new();
    for case in 1..=3 {
        let p = profile(case); let dp = Dp::solve(p.clone())?;
        let mut count = 0; let mut visits = 0;
        for row in dp.rows() {
            let mut paths = Vec::new();
            orders(&p, row.points, row.paid_mask, &mut Vec::new(), &mut paths, &mut visits);
            let best = paths.iter().enumerate().max_by(|(ia, a), (ib, b)|
                evaluate(&p, a.0, &a.1).cmp(&evaluate(&p, b.0, &b.1)).then_with(|| ib.cmp(ia)))
                .expect("finite nonempty words").1;
            assert_eq!(row.numerator, evaluate(&p, best.0, &best.1));
            assert_eq!(row.denominator, 64_i128 << p.total_points);
            assert_eq!(row.action, best.1.first().copied());
            count += paths.len(); total_states += 1;
            exported.push(serde_json::json!({"case":case,"points":row.points,"paid":row.paid_mask,
                "numerator":row.numerator.to_string(),"denominator":row.denominator.to_string(),
                "action":row.action.map(code),"complete_action_words":paths.len()}));
        }
        let root = dp.row([0, 0], 0)?;
        let expected = [(317_i128,64_i128),(6,1),(3,1)][usize::from(case - 1)];
        assert_eq!(root.numerator * expected.1, expected.0 * root.denominator);
        assert_eq!(count, if case == 1 { 42 } else { 23 });
        assert_eq!(dp.work.states, if case == 1 { 16 } else { 12 });
        assert_eq!(dp.work.backups, if case == 1 { 24 } else { 16 });
        total_orders += count;
    }
    assert_eq!((total_states,total_orders),(40,88));
    // Interaction: two individually improving refinements are jointly worse.
    let p = profile(1);
    assert_eq!(evaluate(&p,[1,1],&[A::Refine(0),A::Refine(1),A::Emit(0),A::Emit(1)]),496);
    assert_eq!(evaluate(&p,[0,0],&[A::Emit(0),A::Emit(1)]),1016);
    // Global discount: moving a paid Emit before Refine changes NDU.
    let p = profile(3);
    assert_eq!(evaluate(&p,[1,0],&[A::Refine(0),A::Emit(0),A::Emit(1)]),384);
    assert_eq!(evaluate(&p,[1,0],&[A::Emit(1),A::Refine(0),A::Emit(0)]),320);
    println!("{}",serde_json::json!({"schema":"hepta.pen-portfolio.dp-rows.v1","rows":exported,
        "states":total_states,"complete_action_words":total_orders,"real_task_utility":null}));
    Ok(())
}
fn inputs() -> Result<[[u8;16];2], Box<dyn Error>> {
    assert_eq!(Digest32::of_bytes(MODEL),MP.parse::<Digest32>()?);
    assert_eq!(Digest32::of_bytes(ROWS),RP.parse::<Digest32>()?);
    assert_eq!((MODEL.len(),ROWS.len()),(10664,500));
    assert_eq!(&ROWS[..8],b"HCPRAW01");
    assert_eq!(u32::from_le_bytes(ROWS[8..12].try_into()?),8);
    let mut out = [[0;16];2];
    for i in 0..2 {
        let p = 12 + 61*i; assert_eq!(u16::from_le_bytes([ROWS[p],ROWS[p+1]]),i as u16);
        out[i].copy_from_slice(&ROWS[p+2..p+18]); // No label/reference logits are read.
    }
    Ok(out)
}
fn invariant(v: &codex_hepta_neuron::HcsnPenPortfolioViewV1) {
    for i in 0..15 {
        assert_eq!(v.limit.units[i],v.used.units[i]+v.remaining.units[i]+v.held.units[i]);
        assert_eq!(v.used.units[i],v.children[0].used.units[i]+v.children[1].used.units[i]);
    }
}

#[test]
fn joint_policy_runs_real_points_and_pays_both_heads() -> Result<(), Box<dyn Error>> {
    let raw = inputs()?; let model = HcsnPenPhaseV1::load(MODEL,MP.parse::<Digest32>()?)?;
    let dp = Dp::solve(profile(1))?;
    let mut p = Portfolio::start([&model,&model],raw,Portfolio::limit_for_points(2).unwrap())?;
    assert_eq!(p.view().output_words,[None,None]);
    dp.advance(&mut p)?; let first = p.view(); invariant(&first);
    assert_eq!(first.children.map(|x|x.completed_points),[1,0]);
    assert_eq!(first.used.units[9],0); assert_eq!(first.output_words,[None,None]);
    dp.advance(&mut p)?; let paid_one = p.view(); invariant(&paid_one);
    assert_eq!(paid_one.paid_mask,1); assert_eq!(paid_one.used.units[9],480);
    assert!(paid_one.output_words[0].is_some() && paid_one.output_words[1].is_none());
    dp.advance(&mut p)?; let done = p.view(); invariant(&done);
    assert_eq!((done.mode,done.paid_mask),(Mode::Complete,3));
    assert_eq!((done.used.units[13],done.used.units[9],done.used.units[10]),(1,960,48));
    assert_eq!((done.control.admitted,done.control.settled,done.control.position_reads),(3,3,3));
    assert_eq!(&done.admitted_actions[..3],&[Some(A::Refine(0)),Some(A::Emit(0)),Some(A::Emit(1))]);
    assert!(done.admitted_actions[3..].iter().all(Option::is_none));
    // Four separately paid child endpoints cover k=0/1 for both fixed inputs.
    // They are qualification work, not an online future-head lookup.
    let mut reference_words = [[[0_u32;10];2];2];
    let mut reference_spikes = [[0_u16;2];2];
    for i in 0..2 {
        for stop in 0..2 {
            let mut reference = model.start_point_session_v1(&raw[i],HcsnPenPointWorkV1::full_pass_limit())?;
            if stop == 1 { reference.refine()?; }
            let output = reference.emit()?;
            reference_words[i][stop] = output.logits.map(f32::to_bits);
            reference_spikes[i][stop] = output.spike_count;
            if stop == (if i == 0 { 1 } else { 0 }) {
                assert_eq!(done.output_words[i],Some(reference_words[i][stop]));
                assert_eq!(done.output_spikes[i],Some(output.spike_count));
                assert_eq!(done.children[i],reference.view());
            }
        }
    }
    let before = p.view().used;
    assert_eq!(dp.advance(&mut p),Err(E::Closed));
    assert_eq!(p.view().used,before);
    println!("{}",serde_json::json!({"schema":"hepta.pen-portfolio.real-prefix.v1",
        "ids":[0,1],"stops":[1,0],"logit_words":done.output_words,"spikes":done.output_spikes,
        "used":done.used.units,"remaining":done.remaining.units,"reference_words":reference_words,
        "reference_spikes":reference_spikes,"reference_begins":4,"reference_points":2,"reference_heads":4,
        "portfolio_admitted":done.control.admitted,"portfolio_settled":done.control.settled,
        "physical_price":null,"task_utility":null}));
    Ok(())
}

#[test]
fn joint_global_budget_closed_output_and_partial_failure() -> Result<(), Box<dyn Error>> {
    let raw = inputs()?; let model = HcsnPenPhaseV1::load(MODEL,MP.parse::<Digest32>()?)?;
    let mut bad_raw = raw; bad_raw[1][0] = 101;
    let error = Portfolio::start([&model,&model],bad_raw,Portfolio::limit_for_points(1).unwrap()).err().unwrap();
    assert_eq!(error.error,E::Input); assert_eq!(error.used.units,[0;15]);
    let mut low = Portfolio::limit_for_points(1).unwrap(); low.units[9] = 959;
    assert_eq!(Portfolio::start([&model,&model],raw,low).err().unwrap().error,E::OperationBudget);
    let mut p = Portfolio::start([&model,&model],raw,Portfolio::limit_for_points(1).unwrap())?;
    assert_eq!(Dp::solve(profile(1))?.advance(&mut p),Err(E::Contract));
    assert_eq!(p.view().control.position_reads,0);
    assert_eq!(p.step(A::Refine(2)),Err(E::Input));
    p.step(A::Refine(0))?; let before = p.view(); invariant(&before);
    assert_eq!(p.step(A::Refine(1)),Err(E::OperationBudget));
    assert_eq!(p.view().children,before.children); assert_eq!(p.view().used,before.used);
    p.step(A::Emit(0))?;
    let before = p.view().used;
    assert_eq!(p.step(A::Refine(0)),Err(E::OutputClosed)); assert_eq!(p.view().used,before);
    p.step(A::Emit(1))?;
    assert_eq!(p.step(A::Emit(1)),Err(E::Closed));
    let before = p.view().used;
    for _ in 0..33 { assert_eq!(p.step(A::Emit(1)),Err(E::Closed)); }
    assert_eq!(p.view().control.attempts,40);
    assert_eq!(p.step(A::Emit(1)),Err(E::CallCap)); assert_eq!(p.view().used,before);
    invariant(&p.view());

    let mut bytes = MODEL.to_vec();
    bytes[8..12].copy_from_slice(&0.0_f32.to_le_bytes());
    bytes[16..20].copy_from_slice(&f32::MIN_POSITIVE.to_le_bytes());
    let bad_pin = Digest32::of_bytes(&bytes);
    assert_eq!(bad_pin,"e986f7a304a38b757172042d6a727d13170f107df199e388c32a1ef33d230c8b".parse::<Digest32>()?);
    let bad = HcsnPenPhaseV1::load(&bytes,bad_pin)?;
    let mut failed = Portfolio::start([&bad,&model],[[100;16],raw[1]],Portfolio::limit_for_points(1).unwrap())?;
    assert_eq!(failed.step(A::Refine(0)),Err(E::Child(HcsnPenPointErrorV1::Native(HcsnPenPhaseErrorV1::Arithmetic))));
    let v = failed.view(); invariant(&v);
    assert_eq!(v.mode,Mode::Failed); assert_eq!(v.children[0].mode,HcsnPenPointModeV1::Failed);
    assert_eq!(v.used.units,[2,2,1,0,0,0,0,0,0,0,0,1,0,0,0]);
    assert_eq!(v.held.units,[0;15]); assert_eq!(v.output_words,[None,None]);
    assert_eq!(failed.step(A::Emit(1)),Err(E::Closed)); assert_eq!(failed.view().used,v.used);
    assert_eq!(failed.view().last_error,v.last_error);
    println!("{}",serde_json::json!({"schema":"hepta.pen-portfolio.failure-prefix.v1",
        "budget_used":p.view().used.units,"budget_output_spikes":p.view().output_spikes,
        "budget_attempts_recorded":p.view().control.attempts,"budget_step_invocations":41,
        "partial_used":v.used.units,"partial_held":v.held.units,
        "partial_error":format!("{:?}",v.last_error),"physical_price":null,"task_utility":null}));
    Ok(())
}
