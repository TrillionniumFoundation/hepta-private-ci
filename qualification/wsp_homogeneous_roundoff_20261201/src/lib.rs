//! DRAFT: public pointwise floating-word certificates, no model/provider authority.
use std::collections::BTreeMap;

pub mod circuit;
pub mod dag;
pub mod dyadic;
pub mod lowering;
pub mod machine;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Error {
    Invalid(&'static str),
    Capacity,
    Budget,
    NonFinite,
    Environment,
    RoundingPremise,
}
pub type Result<T> = std::result::Result<T, Error>;

#[derive(Clone, Debug)]
pub struct Work {
    pub limit: u64,
    pub attempted_units: u64,
    pub counts: BTreeMap<&'static str, u64>,
}
impl Work {
    pub fn new(limit: u64) -> Self {
        Self {
            limit,
            attempted_units: 0,
            counts: BTreeMap::new(),
        }
    }
    pub fn charge(&mut self, name: &'static str, units: u64) -> Result<()> {
        self.attempted_units = self
            .attempted_units
            .checked_add(units)
            .ok_or(Error::Capacity)?;
        let count = self.counts.entry(name).or_default();
        *count = count.checked_add(units).ok_or(Error::Capacity)?;
        if self.attempted_units > self.limit {
            return Err(Error::Budget);
        }
        Ok(())
    }
}

#[cfg(test)]
mod controls;
