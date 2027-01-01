//! Read-only lowering of the existing exact homogeneous circuit IR.
//! Preserve node/term order. Non-dyadic coefficients refuse; finite supplied
//! coefficient words contribute their entire exact discrepancy to rho.
use crate::Error;
use crate::Result;
use crate::Work;
use crate::circuit::Encoded;
use crate::circuit::MAX_NODES;
use crate::circuit::MAX_TERMS;
use crate::circuit::Node;
use crate::circuit::Program;
use crate::circuit::Term;
use crate::dyadic::Dyadic;
use crate::machine::Format;
use crate::machine::Word;
use hepta_homogeneous_belief_circuit_public as original;

#[derive(Clone, Debug, Default)]
pub struct Prefix {
    pub nodes_attempted: usize,
    pub coefficients_admitted: Vec<(usize, usize, u64, Dyadic)>,
    pub nodes: Vec<Node>,
    pub complete: bool,
}
#[derive(Clone, Debug)]
pub struct Lowered {
    pub program: Program,
    pub root_q: [Option<usize>; 6],
    pub root_value: usize,
}
pub fn lower(
    source: &original::Program,
    words: &[Vec<Word>],
    format: Format,
    work: &mut Work,
    prefix: &mut Prefix,
) -> Result<Lowered> {
    if prefix.nodes_attempted != 0
        || !prefix.nodes.is_empty()
        || !prefix.coefficients_admitted.is_empty()
        || prefix.complete
    {
        return Err(Error::Invalid("fresh lowering prefix required"));
    }
    if !source.started
        || !source.complete
        || source.nodes.is_empty()
        || source.nodes.len() > MAX_NODES
        || words.len() != source.nodes.len()
    {
        return Err(Error::Invalid(
            "complete exact source and encoding shape required",
        ));
    }
    let root = source
        .root
        .as_ref()
        .ok_or(Error::Invalid("original root required"))?;
    if root.value >= source.nodes.len() || root.q.iter().flatten().any(|x| *x >= source.nodes.len())
    {
        return Err(Error::Invalid("original root node"));
    }
    for (i, (node, encodings)) in source.nodes.iter().zip(words).enumerate() {
        prefix.nodes_attempted += 1;
        work.charge("lowering_node_attempt", 1)?;
        let lowered = match node {
            original::Node::Input(j) => {
                if *j > 2 || !encodings.is_empty() {
                    return Err(Error::Invalid("original input or encodings"));
                }
                Node::Input(*j)
            }
            original::Node::Relu(j) => {
                if *j >= i || !encodings.is_empty() {
                    return Err(Error::Invalid("original relu or encodings"));
                }
                Node::Relu(*j)
            }
            original::Node::Linear(terms) => {
                if terms.len() > MAX_TERMS || encodings.len() != terms.len() {
                    return Err(Error::Invalid("original linear encoding shape"));
                }
                let mut out = Vec::with_capacity(terms.len());
                for (j, ((prior, rat), word)) in terms.iter().zip(encodings).enumerate() {
                    if *prior >= i || word.format() != format {
                        return Err(Error::Invalid("original term or encoding format"));
                    }
                    let ideal = Dyadic::from_ratio_i128(rat.numerator(), rat.denominator())?;
                    let rho = word.exact()?.sub(&ideal, work)?.abs();
                    prefix.coefficients_admitted.push((i, j, word.bits(), rho));
                    out.push(Term {
                        node: *prior,
                        coefficient: Encoded { ideal, word: *word },
                    });
                }
                Node::Linear(out)
            }
        };
        prefix.nodes.push(lowered);
    }
    work.charge("lowering_final_admission", 1)?;
    let result = Lowered {
        program: Program {
            format,
            nodes: prefix.nodes.clone(),
        },
        root_q: root.q,
        root_value: root.value,
    };
    prefix.complete = true;
    Ok(result)
}
