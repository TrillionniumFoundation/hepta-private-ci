use super::*;
use pretty_assertions::assert_eq;

#[test]
fn ngrams_match_related_word_forms() {
    let documents = [
        document(/*id*/ 1, "presentations", "Create visual decks."),
        document(/*id*/ 2, "spreadsheets", "Analyze tabular data."),
    ];

    let selection =
        CharacterNgramSkillSelector.select("create a presentation", &documents, /*limit*/ 20);

    assert_eq!(vec![1], selection.candidate_ids);
}

#[test]
fn ngrams_tolerate_a_typo() {
    let documents = [
        document(/*id*/ 1, "postgresql", "Manage a relational database."),
        document(/*id*/ 2, "postscript", "Render printable documents."),
    ];

    let selection = CharacterNgramSkillSelector.select(
        "repair my postgrez database",
        &documents,
        /*limit*/ 20,
    );

    assert_eq!(vec![1, 2], selection.candidate_ids);
}

#[test]
fn ngrams_match_cjk_without_word_boundaries() {
    let documents = [
        document(/*id*/ 1, "演示文稿", "创建幻灯片。"),
        document(/*id*/ 2, "电子表格", "分析表格数据。"),
    ];

    let selection =
        CharacterNgramSkillSelector.select("帮我制作演示文稿", &documents, /*limit*/ 20);

    assert_eq!(vec![1], selection.candidate_ids);
}

#[test]
fn ngrams_report_bounded_inputs() {
    let long_query = "match ".repeat(MAX_QUERY_BYTES);
    let names = (0..=MAX_CANDIDATES)
        .map(|index| format!("candidate-{index}"))
        .collect::<Vec<_>>();
    let documents = names
        .iter()
        .enumerate()
        .map(|(id, name)| SkillSelectionDocument {
            id,
            name,
            short_description: None,
            description: "match",
            dependencies: None,
        })
        .collect::<Vec<_>>();

    let selection = CharacterNgramSkillSelector.select(&long_query, &documents, /*limit*/ 20);

    assert!(selection.query_truncated);
    assert!(selection.candidate_set_truncated);
    assert_eq!(20, selection.candidate_ids.len());
}

fn document<'a>(id: usize, name: &'a str, description: &'a str) -> SkillSelectionDocument<'a> {
    SkillSelectionDocument {
        id,
        name,
        short_description: None,
        description,
        dependencies: None,
    }
}

#[test]
fn borrowed_fields_follow_the_ordered_gram_limit() {
    let long = (0..300)
        .map(|i| format!("item{i:03}"))
        .collect::<Vec<_>>()
        .join(" ");
    for value in [
        "Écriture 演示 e\u{301} АБВ Δδ İß １２".to_string(),
        "abc bd a abc ABC abc! é ".repeat(100),
        format!("{}終わり", "a".repeat(MAX_DOCUMENT_BYTES - 1)),
        format!("{} zzz", "aa ".repeat(MAX_DOCUMENT_TERMS)),
        long,
    ] {
        let (text, _) = bounded(&value, MAX_DOCUMENT_BYTES);
        let terms = normalized_terms(text)
            .into_iter()
            .take(MAX_DOCUMENT_TERMS)
            .collect::<Vec<_>>();
        let expected = grams(&terms, MAX_DOCUMENT_GRAMS)
            .0
            .into_iter()
            .map(String::into_bytes)
            .collect::<HashSet<_>>();
        let normalized = normalized_text(text);
        let actual = document_grams(&normalized)
            .into_iter()
            .map(<[u8]>::to_vec)
            .collect::<HashSet<_>>();
        assert_eq!(expected, actual);
    }
}

#[test]
fn each_gram_contributes_at_most_once_per_field() {
    let doc = SkillSelectionDocument {
        short_description: Some("温度 reading reading"),
        ..document(/*id*/ 9, "reading", "温度 reading")
    };
    let query = ["rea", "温度", "di", "absent"].map(str::to_string);
    assert_eq!(
        vec![13, 5, 0, 0],
        field_weights(&doc, &QueryIndex::new(&query))
    );
}

#[test]
fn non_matching_grams_still_take_space() {
    let prefix = (0..200)
        .map(|i| format!("item{i:03}"))
        .collect::<Vec<_>>()
        .join(" ");
    let text = format!("{prefix} terminal");
    let docs = [
        document(/*id*/ 3, "first", &text),
        document(/*id*/ 4, "other", "terminal"),
    ];
    assert_eq!(
        CharacterNgramSkillSelector.select("terminal", &docs[1..], /*limit*/ 2),
        CharacterNgramSkillSelector.select("terminal", &docs, /*limit*/ 2),
    );
}

#[test]
fn repeated_ascii_grams_before_fallback_are_not_counted_twice() {
    let text = format!("{}東京", "xy ".repeat(256));
    let query = ["xy", "abc", "東京", "aaa", "zz"].map(str::to_string);
    let index = QueryIndex::new(&query);
    let repeated = format!("{} zz", "aaaaa abc ".repeat(100));
    let doc = SkillSelectionDocument {
        short_description: Some(&repeated),
        ..document(/*id*/ 7, "abc abc", &text)
    };
    assert_eq!(vec![1, 12, 0, 4, 4], field_weights(&doc, &index));
}

#[test]
fn ascii_prefix_presence_does_not_imply_membership() {
    let query = ["hello", "cd", "33", "ab1"].map(str::to_string);
    let index = QueryIndex::new(&query);
    let doc = document(/*id*/ 8, "hellos", "abcde 333 abc123");
    assert_eq!(vec![8, 0, 0, 0], field_weights(&doc, &index));
}

#[test]
fn occurrence_budget_is_inclusive_and_preserves_the_term_limit() {
    let query = ["aaa", "aa", "zz"].map(str::to_string);
    let index = QueryIndex::new(&query);
    for n in 82..=88 {
        // Each aaaaa contributes six occurrences but only three distinct grams.
        let text = format!("{}aa zz", "aaaaa ".repeat(n));
        let mut weights = vec![0; query.len()];
        assert_eq!(
            6 * n + 2 <= MAX_DOCUMENT_GRAMS,
            index.scan_ascii(&text, 4, &mut weights)
        );
        let doc = document(/*id*/ 2, "", &text);
        assert_eq!(vec![1, 1, 1], field_weights(&doc, &index));
    }
    let text = format!("{}zz", "aa ".repeat(MAX_DOCUMENT_TERMS));
    assert_eq!(
        vec![0, 1, 0],
        field_weights(&document(/*id*/ 1, "", &text), &index)
    );
}
