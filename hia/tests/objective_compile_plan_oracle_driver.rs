use std::collections::BTreeSet;
use std::io::Read;
use std::io::Write;

// Raw-ABI reference projection: only fields read by the frozen plan statements.
// The actual owner tests separately include the full frozen compiler against
// the complete production types and compare whole compile/replay results.
#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct StableId(String);

impl StableId {
    fn new(value: &str) -> Result<Self, ()> {
        if value.is_empty()
            || value.len() > 128
            || !value.bytes().all(|byte| {
                byte.is_ascii_alphanumeric() || matches!(byte, b'.' | b'_' | b'-' | b':')
            })
        {
            return Err(());
        }
        Ok(Self(value.to_owned()))
    }
}

#[derive(Clone)]
struct Constraint {
    id: StableId,
    class: u8,
    axis: StableId,
}
#[derive(Clone)]
struct SuccessPredicate {
    id: StableId,
    axis: StableId,
}
#[derive(Clone)]
struct ActionClass {
    id: StableId,
    confirmation: ConfirmationPolicy,
}
#[derive(Clone)]
struct SoftPreference {
    dimension: StableId,
}
#[derive(Clone)]
struct ObjectiveSourceEnvelope {
    constraints: Vec<Constraint>,
    success_predicates: Vec<SuccessPredicate>,
    allowed_actions: Vec<ActionClass>,
    forbidden_actions: Vec<StableId>,
    soft_preferences: Vec<SoftPreference>,
}
#[derive(Clone)]
enum ConfirmationPolicy {
    NotRequired,
}
enum CompileDisposition {
    Compiled,
    ExplicitAbstain,
}
#[derive(Debug)]
enum ObjectiveError {
    Arithmetic,
    InvalidBound {
        kind: &'static str,
        maximum: usize,
        actual: usize,
    },
}
const MAX_ACTIONS: usize = 128;

// ORIGINAL_ORDERING_HELPERS
// ORIGINAL_COUNT_HELPER
// ORIGINAL_ABSTAIN_HELPER

fn original(
    mut source: ObjectiveSourceEnvelope,
) -> Result<
    (
        ObjectiveSourceEnvelope,
        Vec<StableId>,
        Vec<ActionClass>,
        CompileDisposition,
    ),
    ObjectiveError,
> {
    // ORIGINAL_CANONICAL_SORT
    // ORIGINAL_ACTION_OVERLAPS
    let overlapping_ids = overlaps.collect();
    let canonical_allowed = source.allowed_actions.clone();
    // ORIGINAL_LEGAL_ACTIONS
    source.allowed_actions = canonical_allowed;
    Ok((source, overlapping_ids, legal_actions, disposition))
}

fn word(input: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(input[at..at + 8].try_into().unwrap())
}

fn id(input: &[u8], at: usize) -> StableId {
    let length = usize::try_from(word(input, at)).unwrap();
    StableId::new(std::str::from_utf8(&input[at + 8..at + 8 + length]).unwrap()).unwrap()
}

fn parse(input: &[u8]) -> ObjectiveSourceEnvelope {
    let n: [usize; 5] =
        std::array::from_fn(|index| usize::try_from(word(input, (index + 1) * 8)).unwrap());
    let mut at = 64;
    let constraints = (0..n[0])
        .map(|_| {
            let value = Constraint {
                class: u8::try_from(word(input, at)).unwrap(),
                id: id(input, at + 8),
                axis: id(input, at + 144),
            };
            at += 280;
            value
        })
        .collect();
    let success_predicates = (0..n[1])
        .map(|_| {
            let value = SuccessPredicate {
                id: id(input, at),
                axis: id(input, at + 136),
            };
            at += 272;
            value
        })
        .collect();
    let mut ids = |count| {
        (0..count)
            .map(|_| {
                let value = id(input, at);
                at += 136;
                value
            })
            .collect::<Vec<_>>()
    };
    let allowed_actions = ids(n[2])
        .into_iter()
        .map(|id| ActionClass {
            id,
            confirmation: ConfirmationPolicy::NotRequired,
        })
        .collect();
    let forbidden_actions = ids(n[3]);
    let soft_preferences = ids(n[4])
        .into_iter()
        .map(|dimension| SoftPreference { dimension })
        .collect();
    assert_eq!(id(input, at), StableId::new("abstain").unwrap());
    assert_eq!(at + 136, input.len());
    ObjectiveSourceEnvelope {
        constraints,
        success_predicates,
        allowed_actions,
        forbidden_actions,
        soft_preferences,
    }
}

fn keys(source: &ObjectiveSourceEnvelope) -> [Vec<&StableId>; 5] {
    [
        source.constraints.iter().map(|value| &value.id).collect(),
        source
            .success_predicates
            .iter()
            .map(|value| &value.id)
            .collect(),
        source
            .allowed_actions
            .iter()
            .map(|value| &value.id)
            .collect(),
        source.forbidden_actions.iter().collect(),
        source
            .soft_preferences
            .iter()
            .map(|value| &value.dimension)
            .collect(),
    ]
}

fn answer(input: &[u8]) -> Vec<u8> {
    let source = parse(input);
    let (canonical, overlaps, legal_actions, disposition) = original(source.clone()).unwrap();
    let originals = keys(&source);
    let canonical_keys = keys(&canonical);
    let counts = originals.each_ref().map(Vec::len);
    let permutations: [Vec<usize>; 5] = std::array::from_fn(|group| {
        canonical_keys[group]
            .iter()
            .flat_map(|id| {
                // Expand the original deduplicated IDs into their unchanged,
                // original-order occurrences for the ABI's permutation witness.
                originals[group]
                    .iter()
                    .enumerate()
                    .filter_map(move |(index, candidate)| (candidate == id).then_some(index))
            })
            .collect()
    });
    assert_eq!(permutations.each_ref().map(Vec::len), counts);
    let mut words = vec![1];
    words.extend(counts.map(|count| u64::try_from(count).unwrap()));
    words.extend([
        u64::try_from(canonical.forbidden_actions.len()).unwrap(),
        u64::try_from(overlaps.len()).unwrap(),
        u64::try_from(legal_actions.len()).unwrap(),
        u64::try_from(legal_actions.len() - source.allowed_actions.len()).unwrap(),
        u64::try_from(
            legal_actions
                .iter()
                .position(|a| a.id.0 == "abstain")
                .unwrap(),
        )
        .unwrap(),
        match disposition {
            CompileDisposition::Compiled => 0,
            CompileDisposition::ExplicitAbstain => 1,
        },
        0,
        0,
        0,
        0,
    ]);
    for permutation in &permutations {
        words.extend(
            permutation
                .iter()
                .map(|&index| u64::try_from(index).unwrap()),
        );
    }
    let sorted_forbidden: Vec<_> = permutations[3]
        .iter()
        .map(|&index| &source.forbidden_actions[index])
        .collect();
    for (index, value) in sorted_forbidden.iter().enumerate() {
        words.push(u64::from(
            index == 0 || sorted_forbidden[index - 1] != *value,
        ));
    }
    // These positions only encode the new ABI's independently checked witness;
    // semantic ordering, overlap IDs and legal actions came from frozen Rust.
    for action in &canonical.allowed_actions {
        let lower = sorted_forbidden
            .iter()
            .position(|id| **id >= action.id)
            .unwrap_or(sorted_forbidden.len());
        words.push(u64::try_from(lower).unwrap());
    }
    for action in &canonical.allowed_actions {
        words.push(u64::from(overlaps.contains(&action.id)));
    }
    words.into_iter().flat_map(u64::to_le_bytes).collect()
}

fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let mut at = 0;
    let mut output = std::io::stdout().lock();
    while at < input.len() {
        let length = usize::try_from(word(&input, at)).unwrap();
        at += 8;
        let result = answer(&input[at..at + length]);
        at += length;
        output
            .write_all(&u64::try_from(result.len()).unwrap().to_le_bytes())
            .unwrap();
        output.write_all(&result).unwrap();
    }
    assert_eq!(at, input.len());
}
