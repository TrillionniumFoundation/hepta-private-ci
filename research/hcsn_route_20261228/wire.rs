// Standalone checked consumer of the 186-word SharedFeatureBatchV1 payload.
// Call only after the owner has validated generation, identity, cell membership and digests.
// rustc --edition=2021 --test wire.rs -o wire_test
#![forbid(unsafe_code)]

const Q: i64 = 1 << 24;
const RANGES: [(usize, usize); 4] = [(0,154),(154,166),(166,178),(178,182)];

#[derive(Clone,Copy,Debug,Eq,PartialEq)]
pub enum Cell { Intent, MotionOne, MotionTwo, Memory }

#[derive(Clone,Copy,Debug,Eq,PartialEq)]
pub enum ResultView<'a> {
    Withheld,
    Ranked { one_based:usize, first_q29:i64, second_q29:i64 },
    LevelsQ24(&'a [i64]),
}

pub fn consume(words: &[i64], cell: Cell) -> Result<ResultView<'_>, &'static str> {
    if words.len() != 186 || !words.iter().all(|v| (-8*Q..=8*Q).contains(v)) {
        return Err("extent or Q24 range")
    }
    if !words[182..].iter().all(|v| *v == 0 || *v == Q) {
        return Err("role flags")
    }
    if !words[1..178].iter().step_by(2).all(|v| (0..32).contains(v)) {
        return Err("Q29 low bits")
    }
    for (role,(a,b)) in RANGES.iter().copied().enumerate() {
        if words[182+role] == 0 && words[a..b].iter().any(|v| *v != 0) {
            return Err("inactive role contains data")
        }
    }
    let levels = [-6*Q,-3*Q,0,Q/2,Q,3*Q/2,2*Q];
    if !words[178..182].iter().all(|v| levels.contains(v)) {
        return Err("memory level")
    }
    let role = cell as usize;
    if words[182+role] == 0 {
        return Ok(ResultView::Withheld)
    }
    let (a,b) = RANGES[role];
    let data = &words[a..b];
    if cell == Cell::Memory {
        return Ok(ResultView::LevelsQ24(data))
    }
    let (mut best, mut second, mut one) = (i64::MIN,i64::MIN,0);
    for (position,pair) in data.chunks_exact(2).enumerate() {
        let value = pair[0]*32+pair[1];
        if value > best {
            second = best;
            best = value;
            one = position + 1;
        } else if value > second {
            second = value;
        }
    }
    if (best-second)*10000 <= 1_i64<<29 || (role==0 && best*10000 <= 1_i64<<29) {
        return Err("active role does not pass confidence guard")
    }
    Ok(ResultView::Ranked { one_based:one, first_q29:best, second_q29:second })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn native_frame_replays() {
        for (k,cell) in [Cell::Intent,Cell::MotionOne,Cell::MotionTwo].into_iter().enumerate() {
            let view = consume(&EXAMPLE,cell).unwrap();
            assert!(matches!(view,ResultView::Ranked {one_based,..} if one_based==EXPECTED[k]));
        }
        let sample = EXAMPLE;
        let ResultView::LevelsQ24(v) = consume(&sample,Cell::Memory).unwrap() else { panic!() };
        assert_eq!(v,&[0,0,0,Q]);
        assert!(std::ptr::eq(v.as_ptr(),sample[178..].as_ptr()));
    }

    #[test]
    fn every_subset() {
        for enabled in 0..16 {
            let mut v = EXAMPLE;
            for (j,(a,b)) in RANGES.iter().copied().enumerate() {
                if enabled & (1<<j) == 0 {
                    v[a..b].fill(0);
                    v[182+j] = 0;
                }
            }
            for (i,cell) in [Cell::Intent,Cell::MotionOne,Cell::MotionTwo,Cell::Memory].into_iter().enumerate() {
                assert_eq!(consume(&v,cell).unwrap()==ResultView::Withheld,enabled & (1<<i)==0);
            }
        }
    }

    #[test]
    fn rejects_corruption() {
        for (i,bad) in [(1,32),(13,-1),(178,1),(182,2),(183,0),(0,i64::MIN)] {
            let mut v = EXAMPLE;
            v[i] = bad;
            assert!(consume(&v,Cell::Intent).is_err());
        }
        assert!(consume(&EXAMPLE[..185],Cell::Intent).is_err());
        let mut v = EXAMPLE;
        v[0..154].fill(0);
        assert!(consume(&v,Cell::Intent).is_err());
    }

    #[test]
    fn negative_floor_and_low_bits() {
        let mut v = [0_i64;186];
        v[183] = Q;
        v[154..166].iter_mut().step_by(2).for_each(|w| *w = -4000);
        v[154] = -1;
        v[155] = 31;
        assert!(matches!(consume(&v,Cell::MotionOne),
                         Ok(ResultView::Ranked {one_based:1,first_q29:-1,..})));
    }
const EXAMPLE: [i64;186] = [-382808, 10, -382808, 10, -902363, 16, -902363, 16, -640671, 27, -1304642, 22, -1862494, 23, -1035036, 24, -640671, 27, 0, 0, -1304642, 22, 0, 0, -640671, 27, -1720693, 17, -511346, 1, -2005729, 2, -1304642, 22, -1304642, 22, -1304642, 22, -1304642, 22, -770955, 0, -1304642, 22, -640671, 27, -382808, 10, 0, 0, -1304642, 22, -1304642, 22, -902363, 16, 0, 0, 0, 0, -1304642, 22, -382808, 10, -511346, 1, 0, 0, -1304642, 22, -127333, 17, -1304642, 22, -640671, 27, -511346, 1, -1304642, 22, -770955, 0, -1580425, 8, -640671, 27, -1304642, 22, -640671, 27, -902363, 16, -1304642, 22, -1304642, 22, -770955, 0, -640671, 27, -640671, 27, -1304642, 22, -770955, 0, 0, 0, -640671, 27, -1304642, 22, -640671, 27, -1304642, 22, -1304642, 22, -1035036, 24, 4779998, 11, -1304642, 22, 0, 0, -1035036, 24, -1304642, 22, -640671, 27, -1035036, 24, -1304642, 22, -1304642, 22, -1304642, 22, -511346, 1, 6907343, 2, -1304642, 22, -254869, 23, -382808, 10, -902363, 16, -1035036, 24, 7906497, 21, 4911124, 19, 5363941, 22, -3487356, 15, -1763872, 2, -5305819, 11, 4088596, 19, 5672130, 3, 612895, 19, -3177960, 21, -480657, 9, -5928936, 27, 0, 0, 0, 16777216, 16777216, 16777216, 16777216, 16777216];
const EXPECTED: [usize;3] = [72, 1, 2];
}
