/// Mathematical reference for the new five-action P class.
/// This file has not been compiled or executed in this preparation.
/// It uses u64 arithmetic and all ordered pairs, independently of HIA top-two SSA.
pub fn count_guard_reference(a: u32, b: u32, c: u32, d: u32, e: u32) -> u32 {
    let counts = [a, b, c, d, e];
    for &count in &counts {
        if count < 1 || count > 10 {
            return 0;
        }
    }
    let mut total = 0_u64;
    for &count in &counts {
        total += u64::from(count);
    }
    if total != 16 {
        return 0;
    }
    for i in 0..5 {
        for j in 0..5 {
            if i != j {
                let left = u64::from(counts[i]);
                let right = u64::from(counts[j]);
                if left + left + right > 22 {
                    return 0;
                }
            }
        }
    }
    1
}
