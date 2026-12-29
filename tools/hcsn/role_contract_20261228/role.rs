use codex_hepta_types::*;
use std::collections::BTreeSet;
use std::error::Error;
use std::fs;

const Q: i64 = 1 << 24;
const EPS: i64 = 1679;
const ROLES: [CellRoleV1; 11] = {
    use CellRoleV1::*;
    [Representation, MemoryRead, Predictor, Value, Decision, Evaluator,
     Planner, Router, ActionProposal, Plasticity, Communication]
};

fn digest(data: &str) -> Digest32 { Digest32::of_bytes(data.as_bytes()) }

fn definition(role: CellRoleV1, weights: Digest32, lineage: Digest32, scope: Digest32,
              source: Digest32) -> Result<CellDefinitionV2, Box<dyn Error>> {
    let name = role.as_str();
    let schema = digest("read-only event window v1");
    let objective = digest(&format!("evaluate offline {name} output at the current event"));
    let owner = StableId::new("module:hcsn.offline".to_string())?;
    let capability = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: digest("sealed shared seven heads, four Q24 lanes each, fees and permits"),
        output_schema_digest: digest(&format!("role result v1/{name}")),
        state_schema_digest: schema,
        input_port_digest: digest("receive the current event once"),
        output_port_digest: digest(&format!("output/{name}")),
        termination_port_digest: digest("stop at event 16, reject incomplete input"),
        owner_module: owner.clone(),
        persistence_class: CellPersistenceClassV1::Ephemeral,
        update_mode: CellUpdateModeV1::InferenceOnly,
        fallback_role: None,
        objective_digest: objective,
        resource_budget_digest: digest("16 events, 11 roles, 4 lanes"),
        evaluation_profile_digest: source,
        authority: AuthorityPosture::DENY_ALL,
    };
    Ok(CellDefinitionV2 {
        cell_id: StableId::new(format!("cell:{name}"))?,
        generation: Generation::new(1)?,
        scope_digest: scope,
        lineage_digest: lineage,
        role, capability_profile: capability,
        parameter_bundle_digest: weights,
        state_schema_digest: schema,
        port_abi_digest: digest("four lanes little endian i64 or 32-byte link, offline v1"),
        owner_module: owner,
        objective_digest: objective,
        fallback_role: None,
        evidence_owner: StableId::new("module:offline.replay".to_string())?,
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn accept(d: &CellDefinitionV2, frozen: Digest32) -> bool {
    d.objective_digest == d.capability_profile.objective_digest
        && d.content_digest().ok() == Some(frozen)
}

fn lane(v: &[i64]) -> [i64;4] { v.try_into().expect("four lanes") }

fn policy(a: [i64;4], v: [i64;4], m: [i64;4]) -> (i64,[i64;4]) {
    let possible = std::array::from_fn(|i| i64::from(m[i] == 1 && v[i]+EPS > 0));
    let mut decision = 0;
    for i in 0..4 {
        if possible[i] == 0 || a[i]+EPS <= 0 { continue; }
        decision = -1;
        if v[i] <= EPS || a[i] <= EPS { continue; }
        if (0..4).all(|j| i == j || possible[j] == 0 || a[i]-EPS > a[j]+EPS) {
            decision = (i+1) as i64;
            break;
        }
    }
    (decision,possible)
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().collect();
    let bytes = fs::read(&args[1])?;
    assert_eq!(format!("{}", Digest32::of_bytes(&bytes)), args[2]);
    assert_eq!(bytes.len(), 4*32+16*37*8);
    let word = |i:usize| Digest32::from_array(bytes[i*32..(i+1)*32].try_into().expect("digest"));
    let mut profiles = BTreeSet::new();
    let mut ids = Vec::new();
    let mut rejected = 0;
    for role in ROLES {
        let def = definition(role,word(0),word(1),word(2),word(3))?;
        let frozen = def.content_digest()?;
        assert!(accept(&def,frozen));
        assert!(profiles.insert(format!("{}",def.capability_digest()?)));
        ids.push(frozen);
        for j in 0..7 {
            let mut altered = def.clone();
            match j {
                0 => altered.role = ROLES[(usize::from(role.tag())+1)%11],
                1 => altered.objective_digest = digest("unbound objective"),
                2 => altered.state_schema_digest = digest("other state"),
                3 => altered.generation = Generation::new(2)?,
                4 => altered.parameter_bundle_digest = digest("other trunk"),
                5 => altered.lineage_digest = digest("other stream"),
                _ => altered.capability_profile.fallback_role = Some(role),
            }
            assert!(!accept(&altered,frozen));
            rejected += 1;
        }
    }
    assert!(AuthorityPosture::try_from_wire_bytes(&[1]).is_err());
    let mut prior = Digest32::of_bytes(&bytes[..128]);
    let mut decisions = Vec::new();
    let mut products = 0;
    for (t,raw) in bytes[128..].chunks_exact(37*8).enumerate() {
        let x: Vec<i64> = raw.chunks_exact(8)
            .map(|a| i64::from_le_bytes(a.try_into().expect("i64"))).collect();
        assert!(x[..28].iter().all(|v| (-8*Q..=8*Q).contains(v)));
        let cost = lane(&x[28..32]);
        let permit = lane(&x[32..36]);
        assert!(cost.iter().all(|v| (0..=Q).contains(v)));
        assert!(permit.iter().all(|v| *v==0 || *v==1));
        let act = lane(&x[20..24]);
        let verify = lane(&x[16..20]);
        let (choice,route) = policy(act,verify,permit);
        assert_eq!(choice,x[36]);
        decisions.push(choice);
        let value = lane(&x[12..16]);
        let budget = std::array::from_fn(|i| value[i]-cost[i].min(Q-cost[i]));
        let mut chain = Digest32::of_parts(&[prior.as_array(),&(t as u64).to_le_bytes(),raw]);
        for (j,vals) in [lane(&x[0..4]),lane(&x[4..8]),lane(&x[8..12]),value,
                         [choice,0,0,0],verify,budget,route,act,lane(&x[24..28])]
                         .into_iter().enumerate() {
            let msg: Vec<_> = vals.iter().flat_map(|s| s.to_le_bytes()).collect();
            chain=Digest32::of_parts(&[chain.as_array(),ids[j].as_array(),&msg]);
            products+=1;
        }
        prior=Digest32::of_parts(&[ids[10].as_array(),chain.as_array()]);
        products+=1;
    }
    for id in ids { println!("definition {id}"); }
    println!("events 16 outputs {products} rejected {rejected} wire 1 link {prior} choices {decisions:?}");
    Ok(())
}
