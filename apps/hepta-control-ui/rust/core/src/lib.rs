#![forbid(unsafe_code)]
//! Authority-free state and presentation decisions shared by UI host adapters.
//! No filesystem, transport, credential, durable execution or grant owner lives here.

pub mod canonical;
#[path = "../../../../hepta-ui-shared/chat.rs"]
pub mod chat;
#[path = "../../../../hepta-ui-shared/chat_transport.rs"]
pub mod chat_transport;

// Robrix presentation stays distinct from the current AppServer chat contract.
pub mod chat_owner;
pub mod chat_timeline;
pub mod confirmation;
pub mod controller;
pub mod error;
pub mod ledger;
pub mod owner_view;
pub mod projection;
pub mod recovery;
#[path = "chat.rs"]
pub mod robrix_chat;
pub mod runtime_view;
pub mod scheduler;
pub mod theme;
