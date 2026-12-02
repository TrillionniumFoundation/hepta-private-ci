//! New joint schema [unhit0, hit0, hit1]; not the existing Hepta 85/H49 schema.
use crate::checked_ratio::require;
use crate::checked_ratio::sum;
use crate::checked_ratio::Check;
use crate::checked_ratio::R;
pub type Joint = [R; 3];
pub type Matrix = [[R; 3]; 3];
pub fn lift(q: [[R; 2]; 2]) -> Check<Matrix> {
    for i in 0..2 {
        require(sum(&q[i])? == R::ZERO, "physical generator row sum")?;
        for j in 0..2 {
            if i != j {
                require(
                    q[i][j].nonnegative(),
                    "negative off-diagonal generator rate",
                )?;
            }
        }
    }
    Ok([
        [q[0][0], R::ZERO, q[0][1]],
        [R::ZERO, q[0][0], q[0][1]],
        [R::ZERO, q[1][0], q[1][1]],
    ])
}
pub fn initial(physical: usize) -> Check<Joint> {
    match physical {
        0 => Ok([R::ONE, R::ZERO, R::ZERO]),
        1 => Ok([R::ZERO, R::ZERO, R::ONE]),
        _ => Err("physical state outside fixed fixture".to_owned()),
    }
}
pub fn fixed_transition(u: R) -> Check<Matrix> {
    // Only Q=[[-1,1],[1,-1]] and exp(-s)=u=1/2 are admitted.
    require(u == R::new(1, 2)?, "only the frozen log(2) interval")?;
    let two = R::new(2, 1)?;
    let u2 = u.mul(u)?;
    let p00 = R::ONE.add(u2)?.div(two)?;
    let p01 = R::ONE.sub(u2)?.div(two)?;
    let j = [
        [u, p00.sub(u)?, p01],
        [R::ZERO, p00, p01],
        [R::ZERO, p01, p00],
    ];
    validate_matrix(&j)?;
    Ok(j)
}
pub fn validate_joint(p: &Joint) -> Check<()> {
    require(p.iter().all(|x| x.nonnegative()), "negative event mass")?;
    require(sum(p)? == R::ONE, "event mass must sum to one")
}
pub fn validate_matrix(p: &Matrix) -> Check<()> {
    for row in p {
        validate_joint(row)?;
    }
    Ok(())
}
pub fn predict(p: Joint, transition: &Matrix) -> Check<Joint> {
    validate_joint(&p)?;
    validate_matrix(transition)?;
    let mut out = [R::ZERO; 3];
    for i in 0..3 {
        for j in 0..3 {
            out[j] = out[j].add(p[i].mul(transition[i][j])?)?;
        }
    }
    validate_joint(&out)?;
    Ok(out)
}
pub fn observe(p: Joint, physical: usize) -> Check<(Joint, R)> {
    validate_joint(&p)?;
    require(physical <= 1, "observation outside physical states")?;
    let mut weighted = p;
    for i in 0..3 {
        let state = if i == 2 { 1 } else { 0 };
        if state != physical {
            weighted[i] = R::ZERO;
        }
    }
    let evidence = sum(&weighted)?;
    require(evidence.positive(), "zero observation evidence")?;
    for x in &mut weighted {
        *x = x.div(evidence)?;
    }
    validate_joint(&weighted)?;
    Ok((weighted, evidence))
}
pub fn event(p: &Joint) -> Check<R> {
    validate_joint(p)?;
    p[1].add(p[2])
}
pub fn marginal(p: &Joint) -> Check<[R; 2]> {
    validate_joint(p)?;
    Ok([p[0].add(p[1])?, p[2]])
}
pub fn physical_reset_to_zero(p: Joint) -> Check<Joint> {
    validate_joint(&p)?;
    let out = [p[0], p[1].add(p[2])?, R::ZERO];
    validate_joint(&out)?;
    require(event(&out)? == event(&p)?, "physical reset cleared event")?;
    Ok(out)
}
pub fn sensor_repair(p: Joint, broken: &mut bool) -> Check<Joint> {
    // A separately defined instantaneous sensor-only operation for this fixture.
    // It is not an invocation of the original Hepta REPAIR action.
    validate_joint(&p)?;
    *broken = false;
    Ok(p)
}
