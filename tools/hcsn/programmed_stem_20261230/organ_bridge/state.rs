// The experimental store has two disjoint maps and a common monotone insertion ID.
// Only a checked transition may replace this state. Nothing persists after exit.
use std::collections::BTreeMap;
use crate::{Digest32 as D, ResultV, hash, require};

#[derive(Clone, Eq, PartialEq)]
struct Record { start: i32, end: i32, title: Vec<u8> }

#[derive(Clone, Default, Eq, PartialEq)]
pub struct State { serial: u8, lanes: [BTreeMap<u8, Record>; 2] }

pub struct Proposal {
    pub state: State, pub outcome: &'static str, pub visible: String,
}

#[derive(Clone)]
pub struct Checkpoint {
    pub row: Vec<u8>, pub before: State, pub after: D, pub witness: D,
}

impl State {
    fn records(&self) -> impl Iterator<Item=(u8, usize, &Record)> {
        (1..=self.serial).filter_map(move |id| {
            self.lanes.iter().enumerate()
                .find_map(|(lane,m)| m.get(&id).map(|r| (id,lane,r)))
        })
    }
    pub fn digest(&self) -> D {
        let mut bytes = b"HCS1".to_vec();
        bytes.extend([self.serial, self.records().count() as u8]);
        for (id,lane,r) in self.records() {
            bytes.extend([id,(lane+1) as u8]);
            bytes.extend(r.start.to_be_bytes());
            bytes.extend(r.end.to_be_bytes());
            bytes.push(r.title.len() as u8);
            bytes.extend(&r.title);
        }
        hash(&bytes)
    }
    fn visible(&self, filter: Option<&Vec<u8>>) -> String {
        let mut ids = Vec::new();
        for (id,lane,_) in self.records() {
            if filter.is_some_and(|items| !items.contains(&id)) { continue; }
            ids.push(format!("{}{id}", if lane == 0 {'A'} else {'C'}));
        }
        if ids.is_empty() { "-".to_owned() } else { ids.join(",") }
    }
    // Both ActionProposal cells see the same immutable feature slice.
    // The unselected one abstains before consulting any map.
    pub fn propose(&self, lane: usize, route: usize, row: &[u8],
                   reverse: Option<&Checkpoint>) -> ResultV<Option<Proposal>> {
        if route/3 != lane { return Ok(None); }
        let action = route%3;
        require(row.len() >= 20 && row.len() == 20 + row[19] as usize && row[19] <= 96, "shape")?;
        let day = i32::from_be_bytes(row[3..7].try_into().unwrap());
        let clock = i16::from_be_bytes(row[7..9].try_into().unwrap()) as i32;
        let start = i32::from_be_bytes(row[9..13].try_into().unwrap());
        let end = i32::from_be_bytes(row[13..17].try_into().unwrap());
        let duration = i16::from_be_bytes(row[17..19].try_into().unwrap()) as i32;
        let title = &row[20..];
        require(std::str::from_utf8(title).is_ok(), "title")?;
        if start >= 0 {
            require((15_778_080..68_374_080).contains(&start) &&
                (start+480)/1440 == day && (start+480)%1440 == clock, "time")?;
        } else { require(start == -1 && clock == -1, "missing")?; }
        if let Some(checkpoint) = reverse {
            require(checkpoint.row == row && checkpoint.after == self.digest(), "undo target")?;
            let check = checkpoint.before.propose(lane,route,row,None)?.ok_or("undo branch")?;
            require(check.state == *self && matches!(check.outcome, "added" | "removed"), "undo replay")?;
            let state = checkpoint.before.clone();
            let visible = state.visible(None);
            return Ok(Some(Proposal { state, outcome:"restored", visible }));
        }
        let map = &self.lanes[lane];
        let mut next = self.clone();
        let (outcome, visible);
        if action == 0 {
            require(start >= 0 && if lane == 0 {
                end == -1 && duration == 0 && title.is_empty()
            } else { (1..=1440).contains(&duration) && start + duration == end && !title.is_empty() },
            "event")?;
            if map.values().any(|r| if lane == 0 { r.start == start }
                    else { r.start < end && start < r.end }) {
                outcome = "conflict";
            } else {
                require(self.serial < 11, "capacity")?;
                next.serial += 1;
                next.lanes[lane].insert(next.serial, Record{start,end,title:title.to_vec()});
                outcome = "added";
            }
            visible = next.visible(None);
        } else {
            require(end == -1 && duration == 0, "criteria")?;
            let hits: Vec<u8> = map.iter().filter_map(|(&id,r)| {
                ((day == -1 || (r.start+480)/1440 == day) &&
                 (start == -1 || r.start == start) &&
                 (title.is_empty() || title == r.title.as_slice())).then_some(id)
            }).collect();
            if action == 1 {
                outcome = "listed";
                visible = self.visible(Some(&hits));
            } else {
                require((start >= 0 || !title.is_empty()) && hits.len() == 1, "ambiguous")?;
                next.lanes[lane].remove(&hits[0]);
                outcome = "removed";
                visible = next.visible(None);
            }
        }
        Ok(Some(Proposal { state:next, outcome, visible }))
    }

    // An evaluator observes only the chosen transition. Roles alone cannot write the host.
    pub fn audit(&self, route: usize, action: &Proposal, reverse: bool) -> ResultV<()> {
        let other = 1 - route/3;
        require(self.lanes[other] == action.state.lanes[other], "cross-lane")?;
        let n = self.records().count();
        let m = action.state.records().count();
        require(match (reverse, route%3, action.outcome) {
            (false, 0, "added") | (true, 2, "restored") => m == n+1,
            (false, 2, "removed") | (true, 0, "restored") => n == m+1,
            (false, 0, "conflict") | (false, 1, "listed") => *self == action.state,
            _ => false,
        }, "transition")
    }
}
