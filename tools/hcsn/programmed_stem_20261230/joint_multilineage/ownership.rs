//! Host-side ownership of independent allocations. All changes happen in this process.
use crate::kernel::{Leaf, State4};
pub enum Tree {
    Pair([Box<[Leaf; 2]>; 2]),
    Quad([Box<Leaf>; 4]),
    Joined(Box<State4>),
}

impl Tree {
    pub fn own(v: State4, n: usize) -> Self {
        match n {
            2 => {
                let [a, b, c, d] = v;
                Self::Pair([Box::new([a, b]), Box::new([c, d])])
            }
            4 => Self::Quad(v.map(Box::new)),
            1 => Self::Joined(Box::new(v)),
            _ => unreachable!(),
        }
    }
    pub fn release(self) -> State4 {
        match self {
            Self::Pair([x, y]) => {
                let [a, b] = *x;
                let [c, d] = *y;
                [a, b, c, d]
            }
            Self::Quad(x) => x.map(|b| *b),
            Self::Joined(x) => *x,
        }
    }
    pub fn count(&self) -> usize {
        match self {
            Self::Pair(_) => 2,
            Self::Quad(_) => 4,
            Self::Joined(_) => 1,
        }
    }
    pub fn subdivide(self) -> Self {
        assert_eq!(self.count(), 2);
        Self::own(self.release(), 4)
    }
}
