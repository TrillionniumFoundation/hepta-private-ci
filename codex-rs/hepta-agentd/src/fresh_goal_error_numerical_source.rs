//! A final source-time callback scoped to the actual locked learning writer.
//! Only the closed owner-backed live source implementations can construct it.
use super::*;

pub(crate) struct ReadoutNumericalSourceEntryV1<'a> {
    current:&'a dyn Fn()->Result<u64>,
}
impl<'a> ReadoutNumericalSourceEntryV1<'a> {
    #[cfg(not(test))]
    pub(super) fn new(current:&'a dyn Fn()->Result<u64>) -> Self {Self {current}}
    // Mechanism tests compose this exact ordering with real Registry clocks;
    // a normal build exposes no constructor outside the closed source module.
    #[cfg(test)]
    pub(crate) fn new(current:&'a dyn Fn()->Result<u64>) -> Self {Self {current}}
    /// Invoke inside ModelUse's bounded consumer callback, after its Registry
    /// waits. The original live entry refreshes Memory authority and Replay;
    /// the same borrowed writer cut refreshes roles and session times.
    pub(crate) fn with_current<T>(&self,consume:impl FnOnce(u64)->T) -> Result<T> {
        Ok(consume((self.current)()?))
    }
}
