// The build script prepends verbatim helpers from the pinned Rust subject.
fn word(b: &[u8], p: usize) -> u64 {
    u64::from_le_bytes(b[p..p + 8].try_into().unwrap())
}
fn put(b: &mut [u8], p: usize, x: u64) {
    b[p..p + 8].copy_from_slice(&x.to_le_bytes());
}
fn run(b: &mut [u8]) -> u64 {
    if b.len() < 64 || word(b, 0) != 1 || word(b, 40) != 0 {
        return 1;
    }
    let n = word(b, 8);
    let lr = word(b, 16);
    let cap = word(b, 24);
    let global = word(b, 32);
    if !(1..=256).contains(&n)
        || b.len() != 64 + 24 * n as usize
        || lr > Q as u64
        || !(1..=4 * Q as u64).contains(&cap)
        || !(1..=4 * Q as u64).contains(&global)
    {
        return 1;
    }
    for i in 0..n as usize {
        let e = word(b, 64 + 24 * i) as i64;
        let m = word(b, 72 + 24 * i) as i64;
        if !(-4 * Q..=4 * Q).contains(&e) || !(-Q..=Q).contains(&m) {
            return 1;
        }
    }
    let mut values = Vec::with_capacity(n as usize);
    let mut projections = 0_u64;
    for i in 0..n as usize {
        let e = word(b, 64 + 24 * i) as i64;
        let m = word(b, 72 + 24 * i) as i64;
        let raw = mul_q24(mul_q24(lr as i64, m).unwrap(), e).unwrap();
        let value = raw.clamp(-(cap as i64), cap as i64);
        projections += u64::from(raw != value);
        values.push(value);
    }
    let l1: i64 = values.iter().map(|x| x.abs()).sum();
    if l1 > global as i64 {
        for value in &mut values {
            *value = scale_toward_zero(*value, global as i64, l1).unwrap();
        }
        projections += 1;
    }
    for (i, value) in values.iter().enumerate() {
        put(b, 80 + 24 * i, *value as u64);
    }
    put(b, 48, projections);
    put(b, 56, l1 as u64);
    0
}

// Both implementations are called with the same two-pointer HIA slot ABI.
// Caller owns a valid exclusive byte buffer and separate result slots.
#[no_mangle]
pub unsafe extern "C" fn plasticity_step(args: *const u64, result: *mut u64) {
    let address = unsafe { *args } as *mut u8;
    let length = unsafe { *args.add(1) } as usize;
    let b = unsafe { std::slice::from_raw_parts_mut(address, length) };
    unsafe { *result = run(b) };
}
