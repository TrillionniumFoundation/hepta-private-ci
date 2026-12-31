use crate::StreamTextChunk;
use crate::extract_proposed_plan_text;
use crate::strip_citations;
use crate::strip_proposed_plan_blocks;
use pretty_assertions::assert_eq;

#[test]
fn complete_plan_helpers_keep_the_last_block_including_an_empty_block() {
    let text = "before\n<proposed_plan>\nfirst\n</proposed_plan>\nbetween\n<proposed_plan>\n</proposed_plan>\nafter";
    assert_eq!(extract_proposed_plan_text(text), Some(String::new()));
    assert_eq!(strip_proposed_plan_blocks(text), "before\nbetween\nafter");
    assert_eq!(
        extract_proposed_plan_text("prefix\n<proposed_plan>\nlast"),
        Some("last".to_string())
    );
    assert_eq!(
        extract_proposed_plan_text("<proposed_plan> extra\nplain"),
        None
    );
}

#[test]
fn complete_citation_helper_preserves_empty_payloads_and_partial_delimiters() {
    assert_eq!(
        strip_citations("a<oai-mem-citation></oai-mem-citation>b<oai-mem-"),
        ("ab<oai-mem-".to_string(), vec![String::new()])
    );
    assert_eq!(
        strip_citations("😀\0<oai-mem-citation>λ\0"),
        ("😀\0".to_string(), vec!["λ\0".to_string()])
    );
}

#[test]
fn generic_empty_query_neither_inspects_nor_drops_extracted_values() {
    struct Payload(std::sync::Arc<std::sync::atomic::AtomicUsize>);
    impl Drop for Payload {
        fn drop(&mut self) {
            self.0
                .fetch_add(/*val*/ 1, std::sync::atomic::Ordering::SeqCst);
        }
    }
    let initial_drop_count = 0;
    let dropped = std::sync::Arc::new(std::sync::atomic::AtomicUsize::new(initial_drop_count));
    let value = StreamTextChunk {
        visible_text: String::new(),
        extracted: vec![Payload(dropped.clone())],
    };
    assert!(!value.is_empty());
    assert!(!value.is_empty());
    assert_eq!(dropped.load(std::sync::atomic::Ordering::SeqCst), 0);
    drop(value);
    assert_eq!(dropped.load(std::sync::atomic::Ordering::SeqCst), 1);
    assert!(StreamTextChunk::<Payload>::default().is_empty());
}

#[test]
fn complete_helpers_accept_text_above_one_mebibyte_in_both_selections() {
    let large = "😀".repeat(262_145);
    let input = format!("{large}<oai-mem-citation>x</oai-mem-citation>tail");
    assert_eq!(
        strip_citations(&input),
        (format!("{large}tail"), vec!["x".to_string()])
    );
    let input = format!("{large}\n<proposed_plan>\nlarge plan\n</proposed_plan>\ntail");
    assert_eq!(
        extract_proposed_plan_text(&input),
        Some("large plan\n".to_string())
    );
    assert_eq!(strip_proposed_plan_blocks(&input), format!("{large}\ntail"));
}
