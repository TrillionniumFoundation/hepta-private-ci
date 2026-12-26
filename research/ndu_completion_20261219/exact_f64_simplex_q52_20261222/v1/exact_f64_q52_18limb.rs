//! Source-only exact binary64 -> simplex -> Hamilton Q52.
//! No floating arithmetic, allocation, GCD, or multi-limb division.
//! This file has not been compiled or run by the author.
use core::cmp::Ordering;

const Q: u64 = 1u64 << 52;
const MAX_LIMB_VISITS: u32 = 8192;
type R<T> = Result<T, Reject>;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Reject { BudgetProfile, WorkBudget, NonFinite, ScoreBound, Overflow, Invariant }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Phase { Admission, Decode, Sort, Active, Numerators, Quantize, Hamilton, Verify, Complete }
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Work {
    pub limb_visits: u32,
    pub limb_limit: u32,
    pub additions: u32,
    pub negations: u32,
    pub comparisons: u32,
    pub shifts: u32,
    pub small_divisions: u32,
    pub hamilton_increments: u32,
    pub decode_returns: u32,
}
impl Work {
