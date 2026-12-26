//! Original owned values and mechanical effects for HIA output-text decisions.

use crate::TruncationPolicy;
use crate::hia_native_text_wire::Action;
use crate::hia_native_text_wire::Operation;
use crate::hia_native_text_wire::Reply;
use crate::hia_native_text_wire::Request;
use crate::hia_native_text_wire::{self as wire};
use codex_protocol::models::FunctionCallOutputContentItem;
use codex_utils_string::truncate_middle_chars;
use codex_utils_string::truncate_middle_with_token_budget;

fn invoke(request: Request) -> Reply {
    match wire::call(request) {
        Ok(reply) => reply,
        Err(error) => panic!("HIA output-text command failed: {error}"),
    }
}

fn policy_words(policy: TruncationPolicy) -> (u64, u64) {
    match policy {
        TruncationPolicy::Bytes(value) => (0, value as u64),
        TruncationPolicy::Tokens(value) => (1, value as u64),
    }
}

fn item_kind(item: &FunctionCallOutputContentItem) -> u64 {
    match item {
        FunctionCallOutputContentItem::InputText { .. } => 0,
        FunctionCallOutputContentItem::InputImage { .. } => 1,
        FunctionCallOutputContentItem::InputAudio { .. } => 2,
        FunctionCallOutputContentItem::EncryptedContent { .. } => 3,
    }
}

pub(super) fn formatted_truncate_text(content: &str, policy: TruncationPolicy) -> String {
    let (selector, budget) = policy_words(policy);
    let reply = invoke(Request {
        selector,
        first: content.len() as u64,
        second: budget,
        ..Request::new(Operation::FormatText)
    });
    match reply.action {
        Action::KeepText => content.to_string(),
        Action::FormatText { original_tokens } => {
            let total_lines = codex_utils_string::count_lines(content);
            let result = crate::truncate_text(content, policy);
            format!(
                "Warning: truncated output (original token count: {original_tokens})\nTotal output lines: {total_lines}\n\n{result}"
            )
        }
        _ => panic!("HIA output-text format returned the wrong command"),
    }
}

pub(super) fn truncate_text(content: &str, policy: TruncationPolicy) -> String {
    let (selector, budget) = policy_words(policy);
    let reply = invoke(Request {
        selector,
        first: budget,
        ..Request::new(Operation::TruncateText)
    });
    let budget = match usize::try_from(budget) {
        Ok(value) => value,
        Err(_) => panic!("original usize budget must fit usize"),
    };
    match reply.action {
        Action::TruncateBytes => truncate_middle_chars(content, budget),
        Action::TruncateTokens => truncate_middle_with_token_budget(content, budget).0,
        _ => panic!("HIA output-text truncation returned the wrong command"),
    }
}

pub(super) fn formatted_items(
    items: &[FunctionCallOutputContentItem],
    policy: TruncationPolicy,
) -> (Vec<FunctionCallOutputContentItem>, Option<usize>) {
    let text_segments = items
        .iter()
        .filter_map(|item| {
            let reply = invoke(Request {
                selector: item_kind(item),
                ..Request::new(Operation::CollectKind)
            });
            match (reply.action, item) {
                (Action::CollectText, FunctionCallOutputContentItem::InputText { text }) => {
                    Some(text.as_str())
                }
                (Action::IgnoreInput, _) => None,
                _ => panic!("HIA output-text collector returned the wrong command"),
            }
        })
        .collect::<Vec<_>>();

    let total = text_segments.len() as u64;
    let reply = invoke(Request {
        first: total,
        ..Request::new(Operation::CollectionStart)
    });
    match reply.action {
        Action::CloneItems => return (items.to_vec(), None),
        Action::BeginCombined => {}
        _ => panic!("HIA output-text collection start returned the wrong command"),
    }

    let mut combined = String::new();
    let mut state = 0;
    for text in &text_segments {
        let reply = invoke(Request {
            state,
            first: total,
            second: combined.len() as u64,
            ..Request::new(Operation::Append)
        });
        match reply.action {
            Action::Append => {}
            Action::NewlineAppend => combined.push('\n'),
            _ => panic!("HIA output-text append returned the wrong command"),
        }
        combined.push_str(text);
        state = reply.next_state;
    }

    let (selector, budget) = policy_words(policy);
    let reply = invoke(Request {
        selector,
        state,
        first: total,
        second: combined.len() as u64,
        third: budget,
        ..Request::new(Operation::CollectionFinish)
    });
    let original_tokens = match reply.action {
        Action::CloneItems => return (items.to_vec(), None),
        Action::BuildFormatted { original_tokens } => original_tokens,
        _ => panic!("HIA output-text collection finish returned the wrong command"),
    };
    let mut out = vec![FunctionCallOutputContentItem::InputText {
        text: crate::formatted_truncate_text(&combined, policy),
    }];
    out.extend(items.iter().filter_map(|item| {
        let reply = invoke(Request {
            selector: item_kind(item),
            ..Request::new(Operation::OutputKind)
        });
        match (reply.action, item) {
            (Action::IgnoreText, FunctionCallOutputContentItem::InputText { .. }) => None,
            (
                Action::CloneOpaque,
                FunctionCallOutputContentItem::InputImage { image_url, detail },
            ) => Some(FunctionCallOutputContentItem::InputImage {
                image_url: image_url.clone(),
                detail: *detail,
            }),
            (Action::CloneOpaque, FunctionCallOutputContentItem::InputAudio { audio_url }) => {
                Some(FunctionCallOutputContentItem::InputAudio {
                    audio_url: audio_url.clone(),
                })
            }
            (
                Action::CloneOpaque,
                FunctionCallOutputContentItem::EncryptedContent { encrypted_content },
            ) => Some(FunctionCallOutputContentItem::EncryptedContent {
                encrypted_content: encrypted_content.clone(),
            }),
            _ => panic!("HIA output-text media mapping returned the wrong command"),
        }
    }));
    let original_tokens = match usize::try_from(original_tokens) {
        Ok(value) => value,
        Err(_) => panic!("HIA output-text count must fit usize"),
    };
    (out, Some(original_tokens))
}

pub(super) fn approx_tokens_from_byte_count_i64(bytes: i64) -> i64 {
    let reply = invoke(Request {
        first: u64::from_le_bytes(bytes.to_le_bytes()),
        ..Request::new(Operation::SignedTokenCount)
    });
    match reply.action {
        Action::ReturnCount(value) => match i64::try_from(value) {
            Ok(value) => value,
            Err(_) => panic!("HIA signed output-text count must fit i64"),
        },
        _ => panic!("HIA signed output-text count returned the wrong command"),
    }
}
