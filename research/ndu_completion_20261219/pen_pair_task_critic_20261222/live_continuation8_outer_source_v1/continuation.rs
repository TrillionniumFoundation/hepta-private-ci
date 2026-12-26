//! Fixed live PEN continuation qualification. No restore, labels, critic or new model operators.
//! Teacher words are comparison data only; all eight action routes are fixed before execution.
use super::{FixedPenV1, state_words};
use codex_hepta_neuron::{
    HcsnPenPointModeV1 as PointMode, HcsnPenPointStageV1 as PointStage,
    HcsnPenPointViewV1, HcsnPenPointWorkV1,
    HcsnPenPortfolioActionV1 as Action, HcsnPenPortfolioModeV1 as Mode,
    HcsnPenPortfolioStartFailureV1, HcsnPenPortfolioV1, HcsnPenPortfolioViewV1,
};
use serde_json::Value;

pub const ROUTES: [[u8; 4]; 4] = [[0,0,0,0],[0,0,1,1],[1,1,0,0],[1,1,1,1]];
pub const ROUTE_NAMES: [&str; 4] = ["LL","LR","RL","RR"];
const BEGIN: [u64; 15] = [0,1,0,0,0,0,0,0,0,0,0,0,0,0,0];
const POINT: [u64; 15] = [2,0,24,48,48,24,24,24,24,0,0,24,24,1,96];
const EMIT: [u64; 15] = [0,0,0,0,0,0,0,0,0,480,24,0,0,0,0];
pub const ALL_EIGHT_UPPER: [u64; 15] =
    [192,16,2304,4608,4608,2304,2304,2304,2304,7680,384,2304,2304,96,9216];

#[derive(Clone, Debug)]
pub struct TeacherEndV1 {
    pub stop: u8,
    pub common_four: [u32; 96],
    pub logits: [u32; 10],
    pub point: HcsnPenPointViewV1,
}
#[derive(Clone, Debug)]
pub struct TeacherDigitV1 {
    pub input: [u8; 16],
    pub ends: [TeacherEndV1; 3],
}
#[derive(Clone, Debug)]
pub struct SnapshotV1 {
    pub action: Option<Action>,
    pub view: HcsnPenPortfolioViewV1,
}
#[derive(Clone, Debug)]
pub struct RouteReceiptV1 {
    pub pair: u8,
    pub route: u8,
    pub start_attempted: bool,
    pub start_failure: Option<HcsnPenPortfolioStartFailureV1>,
    pub snapshots: Vec<SnapshotV1>,
    pub first_error: Option<String>,
    pub done: bool,
}
#[derive(Default, Debug, Eq, PartialEq)]
pub struct ObservationWorkV1 {
    pub word_pairs: u64,
    pub integer_pairs: u64,
    pub boolean_gates: u64,
    pub snapshot_attempts: u64,
    pub snapshot_returns: u64,
    pub teacher_points: u64,
    pub live_teacher_points: u64,
    pub commutation_points: u64,
}
#[derive(Default, Debug)]
pub struct BatchReceiptV1 {
    pub preflight_complete: bool,
    pub routes: Vec<RouteReceiptV1>,
    pub commutation_pairs: Vec<u8>,
    pub work: ObservationWorkV1,
    pub first_error: Option<String>,
    pub observation_error: Option<String>,
    pub done: bool,
}
fn bump(v: &mut u64, cap: u64) -> Result<(), String> {
    if *v == cap { return Err("continuation_observation_cap".into()); }
    *v += 1; Ok(())
}
fn need(w: &mut ObservationWorkV1, yes: bool, code: &str) -> Result<(), String> {
    bump(&mut w.boolean_gates, 10000)?;
    if yes { Ok(()) } else { Err(code.into()) }
}
fn word(w: &mut ObservationWorkV1, a: u32, b: u32, code: &str) -> Result<(), String> {
    bump(&mut w.word_pairs, 50000)?;
    if a == b { Ok(()) } else { Err(code.into()) }
}
fn integer(w: &mut ObservationWorkV1, a: u64, b: u64, code: &str) -> Result<(), String> {
    bump(&mut w.integer_pairs, 50000)?;
    if a == b { Ok(()) } else { Err(code.into()) }
}
fn words<const N: usize>(w: &mut ObservationWorkV1, a: &[u32; N], b: &[u32; N],
                        code: &str) -> Result<(), String> {
    for i in 0..N { word(w,a[i],b[i],code)?; } Ok(())
}
fn units(w: &mut ObservationWorkV1, a: &[u64; 15], b: &[u64; 15], code: &str)
    -> Result<(), String> {
    for i in 0..15 { integer(w,a[i],b[i],code)?; } Ok(())
}
fn child_account(v: &HcsnPenPointViewV1, paid: bool, w: &mut ObservationWorkV1)
    -> Result<(), String> {
    need(w,v.completed_points<=8 && u64::from(v.spike_count)<=24*u64::from(v.completed_points),
         "child_point_hit_domain")?;
    need(w,v.mode==(if paid { PointMode::Emitted } else { PointMode::Ready })
        &&v.stage==(if paid { PointStage::Emitted } else { PointStage::Ready })
        &&v.active_cell.is_none()&&v.last_error.is_none(),"child_success_mode")?;
    let cap=HcsnPenPointWorkV1::full_pass_limit();
    for i in 0..15 {
        let expected=if (6..=8).contains(&i) { u64::from(v.spike_count) }
            else { BEGIN[i]+u64::from(v.completed_points)*POINT[i]+u64::from(paid)*EMIT[i] };
        integer(w,v.used.units[i],expected,"child_exact_paid_operations")?;
        integer(w,v.used.units[i].checked_add(v.remaining.units[i]).ok_or("child_balance_overflow")?,
                cap.units[i],"child_balance_conservation")?;
    }
    need(w,v.attempted_logits.is_some()==paid,"no_unpaid_logits")
}
fn account(v: &HcsnPenPortfolioViewV1, points: [u8; 2], paid: u8, step: usize,
           inputs: &[[u8; 16]; 2], schedule: &[Action;14], w: &mut ObservationWorkV1) -> Result<(), String> {
    let limit=HcsnPenPortfolioV1::limit_for_points(12).ok_or("fixed_limit")?;
    units(w,&v.limit.units,&limit.units,"shared_fixed_limit")?;
    integer(w,u64::from(v.paid_mask),u64::from(paid),"paid_mask")?;
    need(w,v.mode==(if paid==3 { Mode::Complete } else { Mode::Ready })
        &&v.last_error.is_none(),"portfolio_success_mode")?;
    for child in 0..2 {
        integer(w,u64::from(v.children[child].completed_points),u64::from(points[child]),"live_position")?;
        for j in 0..16 { integer(w,u64::from(v.children[child].raw_points[j]),
            u64::from(inputs[child][j]),"live_input_binding")?; }
        child_account(&v.children[child],paid&(1<<child)!=0,w)?;
        need(w,v.output_words[child].is_some()==(paid&(1<<child)!=0)
            &&v.output_spikes[child].is_some()==(paid&(1<<child)!=0),"paid_output_presence")?;
    }
    for i in 0..15 {
        let sum=v.children[0].used.units[i].checked_add(v.children[1].used.units[i])
            .ok_or("joint_child_sum")?;
        integer(w,v.used.units[i],sum,"joint_used_equals_children")?;
        integer(w,v.held.units[i],0,"no_unsettled_success_work")?;
        integer(w,v.used.units[i].checked_add(v.remaining.units[i])
            .and_then(|n|n.checked_add(v.held.units[i])).ok_or("joint_balance_overflow")?,
            v.limit.units[i],"joint_balance_conservation")?;
    }
    for k in 0..18 {
        let expected=if k<step {Some(schedule[k])} else {None};
        need(w,v.admitted_actions[k]==expected,"fixed_action_prefix")?;
    }
    let c=&v.control;
    let got=[u64::from(c.attempts),u64::from(c.admitted),u64::from(c.settled),
        u64::from(c.child_begins),u64::from(c.child_refines),u64::from(c.child_emits),
        u64::from(c.child_views),u64::from(c.position_reads)];
    let expected=[step as u64,step as u64,step as u64,2,
        step.min(12) as u64,step.saturating_sub(12) as u64,2+2*step as u64,0];
    for i in 0..got.len() { integer(w,got[i],expected[i],"original_control_counters")?; }
    Ok(())
}
fn preflight(inputs: &[[[u8; 16]; 2]; 2], refs: &[TeacherDigitV1; 4],
             w: &mut ObservationWorkV1) -> Result<(), String> {
    for digit in 0..4 {
        let input=&inputs[digit/2][digit%2]; let source=&refs[digit];
        for j in 0..16 {
            need(w,input[j]<=100,"fixed_raw_coordinate_domain")?;
            integer(w,u64::from(source.input[j]),u64::from(input[j]),"teacher_input_binding")?;
        }
        for (k,end) in source.ends.iter().enumerate() {
            bump(&mut w.teacher_points,12)?;
            let expected_stop=4+2*k as u8;
            integer(w,u64::from(end.stop),u64::from(expected_stop),"teacher_stop_order")?;
            integer(w,u64::from(end.point.completed_points),u64::from(end.stop),"teacher_completed_stop")?;
            child_account(&end.point,true,w)?;
            for j in 0..16 { integer(w,u64::from(end.point.raw_points[j]),
                u64::from(input[j]),"teacher_final_input")?; }
            words(w,&end.common_four,&state_words(&source.ends[0].point),"teacher_common_four")?;
            words(w,&end.logits,end.point.attempted_logits.as_ref().ok_or("teacher_paid_logits")?,
                "teacher_logits_self_binding")?;
            for value in state_words(&end.point).into_iter().chain(end.logits)
                .chain([end.point.decay_word,end.point.model_delta_word]) {
                need(w,f32::from_bits(value).is_finite(),"finite_saved_teacher_words")?;
            }
        }
    }
    Ok(())
}
fn compare_teacher(v: &HcsnPenPointViewV1, reference: &TeacherDigitV1, paid: bool,
                   w: &mut ObservationWorkV1) -> Result<(), String> {
    bump(&mut w.live_teacher_points,64)?;
    let k=match v.completed_points { 4=>0,6=>1,8=>2,_=>return Err("reference_stop_domain".into()) };
    let t=&reference.ends[k];
    words(w,&state_words(v),&state_words(&t.point),"live_teacher_neural_words")?;
    word(w,v.decay_word,t.point.decay_word,"live_teacher_decay")?;
    word(w,v.model_delta_word,t.point.model_delta_word,"live_teacher_model_delta")?;
    integer(w,u64::from(v.spike_count),u64::from(t.point.spike_count),"live_teacher_spikes")?;
    for i in 0..15 {
        let unpaid=if paid { 0 } else { EMIT[i] };
        integer(w,v.used.units[i].checked_add(unpaid).ok_or("expected_head_add_overflow")?,
            t.point.used.units[i],"pre_emit_plus_one_paid_head")?;
        integer(w,t.point.remaining.units[i].checked_add(unpaid).ok_or("expected_head_remaining_overflow")?,
            v.remaining.units[i],"pre_emit_preserves_head_reserve")?;
    }
    if paid { words(w,v.attempted_logits.as_ref().ok_or("live_paid_logits")?,&t.logits,
        "live_teacher_paid_logit_words")?; }
    else { need(w,v.attempted_logits.is_none(),"comparison_does_not_execute_a_head")?; }
    Ok(())
}

fn same_child(a: &HcsnPenPointViewV1, b: &HcsnPenPointViewV1, w: &mut ObservationWorkV1)
    -> Result<(), String> {
    bump(&mut w.commutation_points,8)?;
    for j in 0..16 { integer(w,u64::from(a.raw_points[j]),u64::from(b.raw_points[j]),"66_input")?; }
    integer(w,u64::from(a.completed_points),u64::from(b.completed_points),"66_position")?;
    integer(w,u64::from(a.spike_count),u64::from(b.spike_count),"66_spikes")?;
    need(w,a.mode==b.mode&&a.stage==b.stage&&a.active_cell==b.active_cell
        &&a.last_error==b.last_error,"66_child_modes")?;
    words(w,&state_words(a),&state_words(b),"66_neural_words")?;
    word(w,a.decay_word,b.decay_word,"66_decay")?;
    word(w,a.model_delta_word,b.model_delta_word,"66_delta")?;
    units(w,&a.used.units,&b.used.units,"66_child_used")?;
    units(w,&a.remaining.units,&b.remaining.units,"66_child_remaining")?;
    match (a.attempted_logits,b.attempted_logits) {
        (Some(x),Some(y))=>words(w,&x,&y,"66_paid_logits"),
        (None,None)=>Ok(()),
        _=>Err("66_paid_logits_presence".into()),
    }
}
fn compare_66(a: &RouteReceiptV1, b: &RouteReceiptV1, w: &mut ObservationWorkV1)
    -> Result<(), String> {
    need(w,a.done&&b.done&&a.route==1&&b.route==2&&a.pair==b.pair
        &&a.snapshots.len()==15&&b.snapshots.len()==15,"66_complete_fixed_routes")?;
    for at in [12,14] {
        let (x,y)=(&a.snapshots[at].view,&b.snapshots[at].view);
        for child in 0..2 { same_child(&x.children[child],&y.children[child],w)?; }
        units(w,&x.limit.units,&y.limit.units,"66_shared_limit")?;
        units(w,&x.used.units,&y.used.units,"66_shared_used")?;
        units(w,&x.remaining.units,&y.remaining.units,"66_shared_remaining")?;
        units(w,&x.held.units,&y.held.units,"66_shared_held")?;
        need(w,x.mode==y.mode&&x.paid_mask==y.paid_mask&&x.output_spikes==y.output_spikes
            &&x.control==y.control&&x.last_error==y.last_error,"66_global_projection")?;
        for child in 0..2 { match (x.output_words[child],y.output_words[child]) {
            (Some(p),Some(q))=>words(w,&p,&q,"66_output_words")?,
            (None,None)=>(),
            _=>return Err("66_output_presence".into()),
        }}
        // Histories are deliberately not erased or asserted equal.
        need(w,x.admitted_actions!=y.admitted_actions,"66_distinct_order_preserved")?;
    }
    Ok(())
}
fn run_one(model: &FixedPenV1, inputs: [[u8;16];2], refs: &[TeacherDigitV1],
           r: &mut RouteReceiptV1, w: &mut ObservationWorkV1) -> Result<(), String> {
    let answer: Result<(),String> = (|| {
        need(w,r.pair<2&&r.route<4&&!r.start_attempted&&r.start_failure.is_none()
            &&r.snapshots.is_empty()&&r.first_error.is_none()&&!r.done&&refs.len()==2,
            "fresh_fixed_route")?;
        let mut schedule=[Action::Emit(0);14];
        for (i,a) in schedule[..8].iter_mut().enumerate() { *a=Action::Refine((i%2) as u8); }
        for i in 0..4 { schedule[8+i]=Action::Refine(ROUTES[usize::from(r.route)][i]); }
        schedule[12]=Action::Emit(0);schedule[13]=Action::Emit(1);
        let limit=HcsnPenPortfolioV1::limit_for_points(12).ok_or("fixed_twelve_limit")?;
        // Reserve a place for the observation BEFORE starting or advancing any child.
        bump(&mut w.snapshot_attempts,120)?;
        r.start_attempted=true;
        let mut s=match HcsnPenPortfolioV1::start([&model.model,&model.model],inputs,limit) {
            Ok(s)=>s,Err(e)=>{r.start_failure=Some(e);return Err(format!("{e}"));}
        };
        let v=s.view();bump(&mut w.snapshot_returns,120)?;
        r.snapshots.push(SnapshotV1 {action:None,view:v});
        let mut points=[0_u8;2];let mut paid=0_u8;
        account(&r.snapshots[0].view,points,paid,0,&inputs,&schedule,w)?;
        for (i,action) in schedule.iter().copied().enumerate() {
            bump(&mut w.snapshot_attempts,120)?;
            let attempt=s.step(action);
            let v=s.view();bump(&mut w.snapshot_returns,120)?;
            r.snapshots.push(SnapshotV1 {action:Some(action),view:v});
            // A failed step's actual partial view, spent/held work and error already exist above.
            attempt.map_err(|e|format!("{e}"))?;
            match action { Action::Refine(k)=>points[usize::from(k)]+=1,
                Action::Emit(k)=>paid|=1<<k };
            let v=&r.snapshots[i+1].view;
            account(v,points,paid,i+1,&inputs,&schedule,w)?;
            if [8,10,12,14].contains(&(i+1)) {
                for child in 0..2 { compare_teacher(&v.children[child],&refs[child],
                    paid&(1<<child)!=0,w)?; }
            }
            for child in 0..2 {
                if let Some(logits)=v.output_words[child] {
                    words(w,&logits,v.children[child].attempted_logits.as_ref()
                        .ok_or("portfolio_paid_child_output")?,"portfolio_paid_output_binding")?;
                    integer(w,u64::from(v.output_spikes[child].ok_or("portfolio_paid_spikes")?),
                        u64::from(v.children[child].spike_count),"portfolio_spike_binding")?;
                }
            }
        }
        need(w,points==super::MENU[[0_usize,1,1,2][usize::from(r.route)]]&&paid==3,
            "fixed_route_terminal_menu")?;
        r.done=true;Ok(())
    })();
    if let Err(ref e)=answer { if r.first_error.is_none(){r.first_error=Some(e.clone());} }
    answer
}

/// One bounded attempt. The observer only receives a receipt and cannot mutate a session.
/// Every route is fresh; no teacher state is supplied to Portfolio::start or ::step.
pub fn run_eight<F>(model: &FixedPenV1, inputs: [[[u8;16];2];2], refs: &[TeacherDigitV1;4],
                    r: &mut BatchReceiptV1, mut observe: F) -> Result<(),String>
where F: FnMut(&RouteReceiptV1)->Result<(),String> {
    if r.preflight_complete||!r.routes.is_empty()||!r.commutation_pairs.is_empty()
        ||r.work!=ObservationWorkV1::default()||r.first_error.is_some()
        ||r.observation_error.is_some()||r.done {return Err("fresh_continuation_batch".into());}
    let answer: Result<(),String> = (|| {
        preflight(&inputs,refs,&mut r.work)?;
        r.preflight_complete=true;
        for pair in 0..2 {
            for route in 0..4 {
                r.routes.push(RouteReceiptV1 {pair:pair as u8,route:route as u8,
                    start_attempted:false,start_failure:None,snapshots:Vec::with_capacity(15),
                    first_error:None,done:false});
                let index=r.routes.len()-1;
                let ran=run_one(model,inputs[pair],&refs[2*pair..2*pair+2],
                    &mut r.routes[index],&mut r.work);
                let written=observe(&r.routes[index]);
                if let Err(ref e)=written {r.observation_error=Some(e.clone());}
                ran?;written?;
                if route==2 {
                    compare_66(&r.routes[index-1],&r.routes[index],&mut r.work)?;
                    r.commutation_pairs.push(pair as u8);
                }
            }
        }
        let mut total=[0_u64;15];
        let mut begins=0_u64;let mut points=0_u64;let mut heads=0_u64;
        for route in &r.routes {
            let v=&route.snapshots.last().ok_or("completed_route_snapshot")?.view;
            for i in 0..15 {total[i]=total[i].checked_add(v.used.units[i]).ok_or("batch_operation_sum")?;}
            begins+=u64::from(v.control.child_begins);
            points+=u64::from(v.control.child_refines);heads+=u64::from(v.control.child_emits);
        }
        need(&mut r.work,begins==16&&points==96&&heads==16
            &&r.routes.len()==8&&r.commutation_pairs==[0,1],"eight_actual_route_counts")?;
        for i in 0..15 {
            if (6..=8).contains(&i) {need(&mut r.work,total[i]<=ALL_EIGHT_UPPER[i],"bounded_actual_hits")?;}
            else {integer(&mut r.work,total[i],ALL_EIGHT_UPPER[i],"fixed_nonhit_work_total")?;}
        }
        r.done=true;Ok(())
    })();
    if let Err(ref e)=answer {if r.first_error.is_none(){r.first_error=Some(e.clone());}}
    answer
}

// Exact original JSONL teacher rows, not a synthetic target or a restorable session.
fn keys(v: &Value, expected: &[&str]) -> Result<(), String> {
    let map=v.as_object().ok_or("teacher_object")?;
    if map.len()!=expected.len()||expected.iter().any(|k|!map.contains_key(*k)) {
        return Err("teacher_exact_fields".into());
    }
    Ok(())
}
fn number(v: &Value) -> Result<u64,String> {v.as_u64().ok_or_else(||"teacher_unsigned_integer".into())}
fn u32s<const N:usize>(v: &Value) -> Result<[u32;N],String> {
    let a=v.as_array().ok_or("teacher_array")?;
    if a.len()!=N {return Err("teacher_array_length".into());}
    let mut out=[0;N];
    for i in 0..N {out[i]=u32::try_from(number(&a[i])?).map_err(|_|"teacher_u32")?;}
    Ok(out)
}
fn u8s<const N:usize>(v: &Value) -> Result<[u8;N],String> {
    let a=v.as_array().ok_or("teacher_array")?;
    if a.len()!=N {return Err("teacher_array_length".into());}
    let mut out=[0;N];
    for i in 0..N {out[i]=u8::try_from(number(&a[i])?).map_err(|_|"teacher_u8")?;}
    Ok(out)
}
fn saved_units(v: &Value) -> Result<HcsnPenPointWorkV1,String> {
    let a=v.as_array().ok_or("teacher_units")?;
    if a.len()!=15 {return Err("teacher_units_length".into());}
    let mut units=[0;15];for i in 0..15 {units[i]=number(&a[i])?;}
    Ok(HcsnPenPointWorkV1 {units})
}
fn saved_point(v: &Value) -> Result<HcsnPenPointViewV1,String> {
    keys(v,&["state","decay_word","model_delta_word","spike_count","used","remaining",
        "attempted_logits","last_error"])?;
    let s=&v["state"];
    keys(s,&["raw_points","completed_points","mode","stage","active_cell",
        "voltage","filtered","sum","last"])?;
    if s["mode"].as_str()!=Some("Emitted")||s["stage"].as_str()!=Some("Emitted")
        ||!s["active_cell"].is_null()||!v["last_error"].is_null() {
        return Err("teacher_successful_paid_point".into());
    }
    Ok(HcsnPenPointViewV1 {
        raw_points:u8s(&s["raw_points"])?,
        completed_points:u8::try_from(number(&s["completed_points"])?).map_err(|_|"teacher_points")?,
        mode:PointMode::Emitted,stage:PointStage::Emitted,active_cell:None,
        voltage:u32s(&s["voltage"])?,filtered:u32s(&s["filtered"])?,
        sum:u32s(&s["sum"])?,last:u32s(&s["last"])?,
        decay_word:u32::try_from(number(&v["decay_word"])?).map_err(|_|"teacher_decay_word")?,
        model_delta_word:u32::try_from(number(&v["model_delta_word"])?).map_err(|_|"teacher_delta_word")?,
        spike_count:u16::try_from(number(&v["spike_count"])?).map_err(|_|"teacher_spikes")?,
        used:saved_units(&v["used"])?,remaining:saved_units(&v["remaining"])?,
        attempted_logits:Some(u32s(&v["attempted_logits"])?),last_error:None,
    })
}
fn saved_end(v: &Value) -> Result<TeacherEndV1,String> {
    keys(v,&["stop","common_four","logits","predicted_class","final_view"])?;
    if number(&v["predicted_class"])?>9 {return Err("teacher_predicted_class_domain".into());}
    Ok(TeacherEndV1 {
        stop:u8::try_from(number(&v["stop"])?).map_err(|_|"teacher_stop")?,
        common_four:u32s(&v["common_four"])?,logits:u32s(&v["logits"])?,
        point:saved_point(&v["final_view"])?,
    })
}
fn saved_digit(raw: &str, index: usize) -> Result<TeacherDigitV1,String> {
    if raw.is_empty()||raw.len()>16384||!raw.is_ascii()||!raw.ends_with('\n')
        ||raw[..raw.len()-1].contains('\n')||raw.contains('\r') {
        return Err("one_original_teacher_JSONL_line".into());
    }
    let v:Value=serde_json::from_str(raw).map_err(|e|format!("teacher_JSON:{e}"))?;
    keys(&v,&["schema","phase","index","input","receipt"])?;
    if v["schema"].as_str()!=Some("hepta.pen-pair.native-row.v1")
        ||v["phase"].as_str()!=Some("teacher")||number(&v["index"])?!=index as u64 {
        return Err("original_first_four_teacher_rows".into());
    }
    let r=&v["receipt"];
    keys(r,&["begin_attempts","class_comparisons","completed","current","first_error","done"])?;
    let a=r["completed"].as_array().ok_or("teacher_completed_array")?;
    if a.len()!=3||number(&r["begin_attempts"])?!=3||number(&r["class_comparisons"])?!=27
        ||r["done"].as_bool()!=Some(true)||!r["first_error"].is_null() {
        return Err("complete_original_teacher_receipt".into());
    }
    let ends=[saved_end(&a[0])?,saved_end(&a[1])?,saved_end(&a[2])?];
    if saved_point(&r["current"])?!=ends[2].point {
        return Err("teacher_current_matches_last_paid_point".into());
    }
    Ok(TeacherDigitV1 {input:u8s(&v["input"])?,ends})
}
pub fn decode_teacher_rows(rows: &[String;4]) -> Result<[TeacherDigitV1;4],String> {
    Ok([saved_digit(&rows[0],0)?,saved_digit(&rows[1],1)?,
        saved_digit(&rows[2],2)?,saved_digit(&rows[3],3)?])
}
