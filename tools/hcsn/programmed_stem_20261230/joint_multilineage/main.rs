#![forbid(unsafe_code)]
mod drive;
mod kernel;
mod merge;
mod ownership;
mod rank;
use codex_hepta_types::{Digest32, Generation, StableId};
use drive::Page;
use kernel::*;
use ownership::Tree;
use serde_json::{Value, json};
pub const Q: i64 = 1 << 24;
pub const B: i64 = 4 * Q;
pub const H: i64 = 8 * Q;
pub type Input = [i64; 64];
pub fn id(a: &str) -> StableId {
    StableId::new(a.to_string()).unwrap()
}
pub fn tag(a: &str) -> Digest32 {
    hash(a.as_bytes())
}
pub fn hash(x: &[u8]) -> Digest32 {
    Digest32::of_bytes(x)
}
pub fn generation(n: u64) -> Generation {
    Generation::new(n).unwrap()
}

fn simulate(page: &Page, events: &[Input], answers: Option<&[Vec<(usize, i64)>]>) -> Value {
    let c = config(page, answers.is_some());
    let duration = page.duration;
    let n = events.len();
    let early = 8;
    let second = 32;
    let closing = n - 32;
    let mut native = None;
    let mut origin = None;
    let mut seed = None;
    let mut replicas: Vec<State> = vec![];
    let mut controls: [State4; 3] = Default::default();
    let mut active: Option<Tree> = None;
    let mut counts = [0usize; 4];
    let mut errors = [[0usize; 5]; 4];
    let mut correct = [0usize; 4];
    let mut traffic: [Traffic; 3] = std::array::from_fn(|_| Traffic::default());
    let mut previous = None;
    let mut replays = 0;
    let mut diagnostics = Value::Null;
    let mut alternate = 0;
    let mut dispersed = 0;
    for (t, x) in events.iter().enumerate() {
        if t == early {
            let cp = native.as_ref().unwrap();
            let halves = snapshots(cp, 2);
            assert_eq!(halves, snapshots(cp, 4));
            controls = std::array::from_fn(|_| halves.clone());
            active = Some(Tree::own(halves, 2));
            origin = Some(cp.clone());
        }
        if t == second {
            let cp = native.as_ref().unwrap();
            let parent = replay_prior(
                &c,
                origin.as_ref().unwrap(),
                &events[early..second],
                duration,
            );
            assert_eq!(cp, &parent);
            let old = active.take().unwrap();
            assert_eq!(old.count(), 2);
            let verify = old.subdivide().release();
            assert_eq!(verify, snapshots(cp, 2));
            assert_eq!(verify, snapshots(cp, 4));
            active = Some(Tree::own(verify, 4));
            seed = Some(cp.clone());
            replicas = vec![cp.clone(); 4];
            diagnostics = merge::forks(&c, cp, events, duration);
        }
        if t == closing {
            let cp = native.as_ref().unwrap();
            let birth = seed.as_ref().unwrap();
            let old = active.take().unwrap();
            assert_eq!(old.count(), 4);
            let merged = merge::fold(birth, cp, &old.release());
            assert_eq!(merged, snapshots(cp, 4));
            active = Some(Tree::own(merged, 1));
            let rebuilt = replay_prior(&c, birth, &events[second..closing], duration);
            assert_eq!(&rebuilt, cp);
            previous = Some(rebuilt);
        }
        let cp = tick(&c, native.as_ref(), x, t, duration);
        let gold = snapshots(&cp, 4);
        if let Some(refv) = answers {
            let v: Vec<_> = winners(&gold)
                .into_iter()
                .map(|(k, v)| {
                    assert_eq!(v % 65536, 0);
                    (k, v / 65536)
                })
                .collect();
            assert_eq!(v, refv[t]);
        }
        if t >= early {
            let prior = active.take().unwrap();
            let owners = prior.count();
            let stage = match owners {
                2 => 0,
                4 => 1,
                1 => 2,
                _ => unreachable!(),
            };
            let updated = advance(
                &c,
                &prior.release(),
                x,
                Scheme::Tree,
                &mut traffic[stage],
                owners,
            );
            for (k, mode) in [
                Scheme::Tree,
                Scheme::Quota,
                Scheme::NoRing,
                Scheme::LocalScale,
            ]
            .into_iter()
            .enumerate()
            {
                let view = if k == 0 {
                    &updated
                } else {
                    let index = k - 1;
                    controls[index] =
                        advance(&c, &controls[index], x, mode, &mut Traffic::default(), 4);
                    &controls[index]
                };
                let d = diff(view, &gold);
                counts[k] += usize::from(d != [0; 5]);
                for (p, q) in errors[k].iter_mut().zip(d) {
                    *p += q;
                }
                correct[k] += usize::from(winners(view) == winners(&gold));
            }
            let ids = winners(&gold);
            alternate += usize::from(
                ids.iter().filter(|(idx, _)| *idx < 16).count() >= 4
                    || ids.iter().filter(|(idx, _)| *idx >= 16).count() >= 4,
            );
            dispersed += usize::from((0..4).all(|g| ids.iter().any(|(i, _)| *i / 8 == g)));
            assert_eq!(updated, gold);
            active = Some(Tree::own(updated, owners));
        }
        if (second..closing).contains(&t) {
            for (i, copy) in replicas.iter_mut().enumerate() {
                *copy = tick(&c, Some(copy), x, t, duration);
                assert_eq!(copy.digest(), cp.digest());
                assert_eq!(snapshots(copy, 4)[i], gold[i]);
                replays += 1;
            }
        }
        if let Some(v) = previous.as_mut() {
            *v = tick(&c, Some(v), x, t, duration);
            assert_eq!(*v, cp);
        }
        native = Some(cp);
    }
    assert_eq!(
        traffic.iter().map(|p| p.full_steps).sum::<usize>(),
        n - early
    );
    let cost = traffic.map(|p| {
        json!({"steps":p.full_steps,"tree_bits":p.core_bits,"ring_bits":p.ring_bits,
    "winners":p.routed,"renormalized":p.scaled})
    });
    json!({"events":n,"lineage":[0,early,second,closing,n],
 "compared_steps":n-early,"compared_coordinates":192*(n-early),
 "all_state_errors":counts,"differences":errors,"readout_equal":correct,
 "four_active_leaves":dispersed,"one_half_gets_four":alternate,
 "full_copy_native_ticks":replays,
 "merger":{"raw_state_bytes":1536,"packed_bytes":656,"checked_suffix_steps":32,"prefix_replay":closing-second},
 "traffic":cost,
 "fork":diagnostics,"end":native.unwrap().digest().to_string()})
}
fn replay_prior(c: &Cfg, origin: &State, x: &[Input], duration: u64) -> State {
    merge::replay(c, origin, x, duration)
}
fn main() {
    let page = Page::read();
    let board = page.tasks();
    let raw = simulate(&page, &page.sweep, None);
    let task = simulate(&page, &board.rows, Some(&board.answers));
    println!(
        "{}",
        json!({"fields":page.spans,"direct":board.diagnostics,"bit_stream":raw,"board":task,
   "arms":["hierarchy","fixed_2111","no_ring","no_global_l1"],"rank":rank::validate(),"disjoint":merge::independent_edits(&config(&page,true),page.duration)})
    );
}
