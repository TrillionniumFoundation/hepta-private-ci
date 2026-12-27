use std::collections::HashSet;

use super::CheapSkillSelection;
use super::CheapSkillSelector;
use super::SkillSelectionDocument;

const MAX_QUERY_BYTES: usize = 4 * 1024;
const MAX_QUERY_TERMS: usize = 64;
const MAX_QUERY_GRAMS: usize = 512;
const MAX_DOCUMENT_BYTES: usize = 4 * 1024;
const MAX_DOCUMENT_TERMS: usize = 256;
const MAX_DOCUMENT_GRAMS: usize = 512;
const MAX_CANDIDATES: usize = 1_000;
const MAX_RESULTS: usize = 50;
const MIN_GRAM_CHARS: usize = 2;
const MAX_GRAM_CHARS: usize = 5;
const FIELD_WEIGHTS: [u8; 3] = [8, 4, 1];

const STOP_WORDS: &[&str] = &[
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "for", "from", "how", "i", "in", "is",
    "it", "me", "my", "of", "on", "or", "please", "that", "the", "this", "to", "use", "we", "what",
    "when", "where", "which", "with", "you", "your",
];

#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct CharacterNgramSkillSelector;

impl CheapSkillSelector for CharacterNgramSkillSelector {
    fn method(&self) -> &'static str {
        "character_ngram_v1"
    }

    fn select(
        &self,
        query: &str,
        documents: &[SkillSelectionDocument<'_>],
        limit: usize,
    ) -> CheapSkillSelection {
        let (query, query_bytes_truncated) = bounded(query, MAX_QUERY_BYTES);
        let (query_terms, query_terms_truncated) = query_terms(query);
        let (query_grams, query_grams_truncated) = grams(&query_terms, MAX_QUERY_GRAMS);
        let query_truncated =
            query_bytes_truncated || query_terms_truncated || query_grams_truncated;
        let candidate_set_truncated = documents.len() > MAX_CANDIDATES;
        if query_grams.is_empty() || limit == 0 {
            return CheapSkillSelection {
                query_term_count: query_terms.len(),
                query_truncated,
                candidate_set_truncated,
                ..Default::default()
            };
        }

        // Only query grams contribute to the score. Keep their original order,
        // including when summing floating-point terms to break near ties.
        let mut frequencies = vec![0usize; query_grams.len()];
        let prepared = documents
            .iter()
            .take(MAX_CANDIDATES)
            .map(|document| {
                let weights = field_weights(document, &query_grams);
                for (frequency, &weight) in frequencies.iter_mut().zip(&weights) {
                    *frequency += usize::from(weight != 0);
                }
                (document, weights)
            })
            .collect::<Vec<_>>();
        let count = prepared.len() as f64;
        let idf = frequencies
            .iter()
            .map(|&n| {
                let frequency = n as f64;
                (1.0 + (count - frequency + 0.5) / (frequency + 0.5)).ln()
            })
            .collect::<Vec<_>>();
        let minimum_matches = query_grams.len().min(3);
        let mut scored = prepared
            .iter()
            .filter_map(|(document, weights)| {
                let mut score = 0.0;
                let mut matched = 0;
                for (&weight, &factor) in weights.iter().zip(&idf) {
                    if weight != 0 {
                        score += factor * f64::from(weight);
                        matched += 1;
                    }
                }
                (matched >= minimum_matches).then_some((score, document.id, document.name))
            })
            .collect::<Vec<_>>();
        scored.sort_by(|left, right| {
            right
                .0
                .total_cmp(&left.0)
                .then_with(|| left.2.cmp(right.2))
                .then_with(|| left.1.cmp(&right.1))
        });

        CheapSkillSelection {
            candidate_ids: scored
                .into_iter()
                .take(limit.min(MAX_RESULTS))
                .map(|(_, id, _)| id)
                .collect(),
            query_term_count: query_terms.len(),
            query_truncated,
            candidate_set_truncated,
        }
    }
}

fn field_weights(document: &SkillSelectionDocument<'_>, query: &[String]) -> Vec<u8> {
    let fields = [
        document.name,
        document.short_description.unwrap_or_default(),
        document.description,
    ];
    let mut weights = vec![0u8; query.len()];
    for (text, weight) in fields.into_iter().zip(FIELD_WEIGHTS) {
        if text.is_empty() {
            continue;
        }
        let (text, _) = bounded(text, MAX_DOCUMENT_BYTES);
        let normalized = normalized_text(text);
        let seen = document_grams(&normalized);
        for (gram, value) in query.iter().zip(&mut weights) {
            if seen.contains(gram.as_bytes()) {
                *value += weight;
            }
        }
    }
    weights
}

// Count distinct grams in the same order as the query path. Grams outside
// the query still consume the field limit. Slices borrow the normalized text
// only while filling the current document's row.
fn document_grams(normalized: &str) -> HashSet<&[u8]> {
    let mut seen = HashSet::with_capacity(normalized.len().min(MAX_DOCUMENT_GRAMS));
    let mut offsets = Vec::new();
    for term in normalized.split_whitespace().take(MAX_DOCUMENT_TERMS) {
        if term.is_ascii() {
            let first = if term.len() > MIN_GRAM_CHARS {
                MIN_GRAM_CHARS + 1
            } else {
                MIN_GRAM_CHARS
            };
            for size in first..=MAX_GRAM_CHARS.min(term.len()) {
                for gram in term.as_bytes().windows(size) {
                    seen.insert(gram);
                    if seen.len() == MAX_DOCUMENT_GRAMS {
                        return seen;
                    }
                }
            }
        } else {
            offsets.clear();
            offsets.extend(term.char_indices().map(|(i, _)| i));
            offsets.push(term.len());
            for size in MIN_GRAM_CHARS..=MAX_GRAM_CHARS.min(offsets.len() - 1) {
                for range in offsets.windows(size + 1) {
                    seen.insert(&term.as_bytes()[range[0]..range[size]]);
                    if seen.len() == MAX_DOCUMENT_GRAMS {
                        return seen;
                    }
                }
            }
        }
    }
    seen
}

fn query_terms(query: &str) -> (Vec<String>, bool) {
    let mut seen = HashSet::new();
    let mut terms = Vec::new();
    for term in normalized_terms(query)
        .into_iter()
        .filter(|term| term.chars().count() >= 2 && !STOP_WORDS.contains(&term.as_str()))
    {
        if !seen.insert(term.clone()) {
            continue;
        }
        if terms.len() == MAX_QUERY_TERMS {
            return (terms, true);
        }
        terms.push(term);
    }
    (terms, false)
}

fn grams(terms: &[String], limit: usize) -> (Vec<String>, bool) {
    let mut seen = HashSet::new();
    let mut grams = Vec::new();
    for term in terms {
        let characters = term.chars().collect::<Vec<_>>();
        let minimum_gram_chars = if term.is_ascii() && characters.len() > MIN_GRAM_CHARS {
            MIN_GRAM_CHARS + 1
        } else {
            MIN_GRAM_CHARS
        };
        for gram_size in minimum_gram_chars..=MAX_GRAM_CHARS.min(characters.len()) {
            for start in 0..=characters.len() - gram_size {
                let gram = characters[start..start + gram_size]
                    .iter()
                    .collect::<String>();
                if !seen.insert(gram.clone()) {
                    continue;
                }
                if grams.len() == limit {
                    return (grams, true);
                }
                grams.push(gram);
            }
        }
    }
    (grams, false)
}

fn normalized_text(value: &str) -> String {
    let mut normalized = String::with_capacity(value.len());
    for character in value.chars() {
        if character.is_alphanumeric() {
            normalized.extend(character.to_lowercase());
        } else {
            normalized.push(' ');
        }
    }
    normalized
}

fn normalized_terms(value: &str) -> Vec<String> {
    normalized_text(value)
        .split_whitespace()
        .map(str::to_string)
        .collect()
}

fn bounded(value: &str, max_bytes: usize) -> (&str, bool) {
    if value.len() <= max_bytes {
        return (value, false);
    }
    let mut end = max_bytes;
    while !value.is_char_boundary(end) {
        end = end.saturating_sub(1);
    }
    (&value[..end], true)
}

#[cfg(test)]
#[path = "character_ngram_tests.rs"]
mod tests;
