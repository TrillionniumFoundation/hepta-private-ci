use super::agreement;
use super::project;
use super::ScoreError;
use super::Scores;
use super::MARGIN;

fn top(p: usize) -> Scores {
    let mut t = [0.0; 10];
    t[p] = 1.0;
    t
}

#[test]
fn keep_all_agreeing_scores() -> Result<(), ScoreError> {
    for p in 0..10 {
        let parent = top(p);
        let mut child = parent;
        child[p] = 1.75;
        assert_eq!(agreement(parent, child)?.scores, child);
        assert_eq!(project(parent, child)?.scores, child);
    }
    Ok(())
}

#[test]
fn two_way_change_has_analytic_midpoint() -> Result<(), ScoreError> {
    for p in 0..10 {
        for j in 0..10 {
            if j == p {
                continue;
            }
            let parent = top(p);
            let child = top(j);
            assert_eq!(agreement(parent, child)?.scores, parent);
            let x = project(parent, child)?;
            assert_eq!(x.winner, p);
            assert_eq!(x.scores[p], (1.0 + MARGIN) / 2.0);
            assert_eq!(x.scores[j], (1.0 - MARGIN) / 2.0);
            assert_eq!(x.scores.iter().sum::<f64>(), 1.0);
        }
    }
    Ok(())
}

#[test]
fn identical_parent_logits_take_first_index() -> Result<(), ScoreError> {
    let parent = [-1.0; 10];
    for p in 0..10 {
        assert_eq!(agreement(parent, top(p))?.winner, 0);
        assert_eq!(project(parent, top(p))?.winner, 0);
    }
    Ok(())
}

#[test]
fn pooling_all_classes() -> Result<(), ScoreError> {
    for p in 0..10 {
        let x = project(top(p), [0.0; 10])?;
        assert_eq!(x.winner, p);
        for (j, &v) in x.scores.iter().enumerate() {
            if j != p {
                assert_eq!(v, -MARGIN / 10.0);
                assert_eq!(x.scores[p] - v, MARGIN);
            }
        }
    }
    Ok(())
}

#[test]
fn all_winning_indices_and_subsets() -> Result<(), ScoreError> {
    for p in 0..10 {
        for mask in 0..1024 {
            let child = std::array::from_fn(|i| if mask & (1 << i) == 0 { -0.5 } else { 0.5 });
            let a = agreement(top(p), child)?;
            let x = project(top(p), child)?;
            assert_eq!((a.winner, x.winner), (p, p));
            for j in 0..10 {
                if j != p {
                    assert!(x.scores[j] < x.scores[p]);
                    assert!(a.scores[j] <= a.scores[p]);
                }
            }
            assert!((x.scores.iter().sum::<f64>() - child.iter().sum::<f64>()).abs() < 1e-12);
        }
    }
    Ok(())
}
