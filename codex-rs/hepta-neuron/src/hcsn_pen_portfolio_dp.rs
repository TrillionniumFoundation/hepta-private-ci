//! Exact finite DP for a DECLARED count-table affine profile, not fitted task quality.
//! Terminal table entries and fees have denominator 64. Refine discount is 1 or 1/2;
//! Emit has discount 1 and a declared fee. These are utility units, not physical prices.
use super::{HcsnPenPortfolioActionV1 as Action, HcsnPenPortfolioErrorV1,
    HcsnPenPortfolioV1};

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnPenPortfolioTableV1 {
    pub max_points: u8,
    pub total_points: u8,
    pub refine_discount_shift: u8,
    pub refine_fee_units: i64,
    pub emit_fee_units: i64,
    pub terminal_units: [[i64; 9]; 9],
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPenPortfolioDpErrorV1 { Profile, Arithmetic, State, Binding, Closed }
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct HcsnPenPortfolioDpWorkV1 {
    pub input_words: u16, pub slots: u16, pub states: u16, pub terminals: u16,
    pub backups: u16, pub products: u16, pub subtractions: u16,
    pub halvings: u16, pub comparisons: u16,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnPenPortfolioDpRowV1 {
    pub points: [u8; 2], pub paid_mask: u8, pub numerator: i128,
    pub denominator: i128, pub action: Option<Action>,
}
#[derive(Clone, Copy)]
struct Node { value: i128, action: Option<Action> }
pub struct HcsnPenPortfolioDpV1 {
    profile: HcsnPenPortfolioTableV1,
    denominator: i128,
    nodes: [Option<Node>; 324],
    pub work: HcsnPenPortfolioDpWorkV1,
}

impl HcsnPenPortfolioDpV1 {
    fn index(k: [u8; 2], paid: u8) -> usize {
        (usize::from(k[0]) * 9 + usize::from(k[1])) * 4 + usize::from(paid)
    }
    pub fn solve(profile: HcsnPenPortfolioTableV1) -> Result<Self, HcsnPenPortfolioDpErrorV1> {
        let bound = 1_u64 << 30;
        if profile.max_points > 8 || profile.total_points > 2 * profile.max_points ||
            profile.refine_discount_shift > 1 ||
            profile.refine_fee_units < 0 || profile.emit_fee_units < 0 ||
            profile.refine_fee_units.unsigned_abs() > bound ||
            profile.emit_fee_units.unsigned_abs() > bound ||
            profile.terminal_units.iter().flatten().any(|x| x.unsigned_abs() > bound) {
            return Err(HcsnPenPortfolioDpErrorV1::Profile);
        }
        let factor = 1_i128 << profile.total_points;
        let refine_fee = i128::from(profile.refine_fee_units).checked_mul(factor)
            .ok_or(HcsnPenPortfolioDpErrorV1::Arithmetic)?;
        let emit_fee = i128::from(profile.emit_fee_units).checked_mul(factor)
            .ok_or(HcsnPenPortfolioDpErrorV1::Arithmetic)?;
        let mut out = Self { denominator: 64 * factor, profile, nodes: [None; 324],
            work: HcsnPenPortfolioDpWorkV1 { input_words: 86, products: 2,
                ..HcsnPenPortfolioDpWorkV1::default() } };
        for k0 in (0..=out.profile.max_points).rev() {
            for k1 in (0..=out.profile.max_points).rev() {
                for paid in (0_u8..4).rev() {
                    out.work.slots += 1;
                    if k0 + k1 > out.profile.total_points { continue; }
                    let k = [k0, k1]; let ix = Self::index(k, paid);
                    out.work.states += 1;
                    if paid == 3 {
                        let value = i128::from(out.profile.terminal_units[usize::from(k0)][usize::from(k1)])
                            .checked_mul(factor).ok_or(HcsnPenPortfolioDpErrorV1::Arithmetic)?;
                        out.work.products += 1; out.work.terminals += 1;
                        out.nodes[ix] = Some(Node { value, action: None }); continue;
                    }
                    let mut best: Option<Node> = None;
                    // The first maximizing action wins: R0, R1, E0, E1.
                    for code in 0..4 {
                        let i = code % 2; let emit = code >= 2;
                        if paid & (1 << i) != 0 { continue; }
                        let mut next = k; let next_paid;
                        if emit { next_paid = paid | (1 << i); }
                        else {
                            if k[i] == out.profile.max_points || k0 + k1 == out.profile.total_points {
                                continue;
                            }
                            next[i] += 1; next_paid = paid;
                        }
                        let mut value = out.nodes[Self::index(next, next_paid)]
                            .ok_or(HcsnPenPortfolioDpErrorV1::State)?.value;
                        if !emit && out.profile.refine_discount_shift == 1 {
                            if value % 2 != 0 { return Err(HcsnPenPortfolioDpErrorV1::Arithmetic); }
                            value /= 2; out.work.halvings += 1;
                        }
                        value = value.checked_sub(if emit { emit_fee } else { refine_fee })
                            .ok_or(HcsnPenPortfolioDpErrorV1::Arithmetic)?;
                        out.work.subtractions += 1; out.work.backups += 1;
                        let action = if emit { Action::Emit(i as u8) } else { Action::Refine(i as u8) };
                        let improve = match best {
                            None => true,
                            Some(node) => { out.work.comparisons += 1; value > node.value },
                        };
                        if improve { best = Some(Node { value, action: Some(action) }); }
                    }
                    out.nodes[ix] = Some(best.ok_or(HcsnPenPortfolioDpErrorV1::State)?);
                }
            }
        }
        Ok(out)
    }

    pub fn row(&self, points: [u8; 2], paid_mask: u8)
        -> Result<HcsnPenPortfolioDpRowV1, HcsnPenPortfolioDpErrorV1>
    {
        if points.iter().any(|&v| v > self.profile.max_points) || paid_mask > 3 ||
            points[0] + points[1] > self.profile.total_points {
            return Err(HcsnPenPortfolioDpErrorV1::State);
        }
        let node = self.nodes[Self::index(points, paid_mask)].ok_or(HcsnPenPortfolioDpErrorV1::State)?;
        Ok(HcsnPenPortfolioDpRowV1 { points, paid_mask, numerator: node.value,
            denominator: self.denominator, action: node.action })
    }

    pub fn rows(&self) -> Vec<HcsnPenPortfolioDpRowV1> {
        let mut rows = Vec::with_capacity(324);
        for a in 0..=self.profile.max_points {
            for b in 0..=self.profile.max_points {
                for paid in 0..4 {
                    if a + b <= self.profile.total_points {
                        // All these nodes were created by solve's finite traversal.
                        if let Ok(row) = self.row([a, b], paid) { rows.push(row); }
                    }
                }
            }
        }
        rows
    }

    /// One table lookup, then one real selected operation. No model lookahead.
    /// Intended for the declared table's exact count profile only. A task utility
    /// must separately bind this table to its model/input/output/filtered law.
    pub fn advance(&self, portfolio: &mut HcsnPenPortfolioV1<'_>)
        -> Result<(), HcsnPenPortfolioErrorV1>
    {
        if Some(portfolio.limit()) != HcsnPenPortfolioV1::limit_for_points(self.profile.total_points) {
            return Err(HcsnPenPortfolioErrorV1::Contract);
        }
        let (points, paid) = portfolio.position()?;
        let row = self.row(points, paid).map_err(|_| HcsnPenPortfolioErrorV1::Contract)?;
        portfolio.step(row.action.ok_or(HcsnPenPortfolioErrorV1::Closed)?)
    }
}

impl std::fmt::Display for HcsnPenPortfolioDpErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { write!(f, "{self:?}") }
}
impl std::error::Error for HcsnPenPortfolioDpErrorV1 {}
