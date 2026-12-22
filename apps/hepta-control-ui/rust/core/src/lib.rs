#![forbid(unsafe_code)]
//! Authority-free state and presentation decisions shared by UI host adapters.
//! No filesystem, transport, credential, durable execution or grant owner lives here.

pub mod canonical;
pub mod chat;
// Preserve the existing renderer API as the same module and type identities.
pub use chat as robrix_chat;
pub mod chat_owner;
pub mod chat_timeline;
#[path = "../../../../hepta-ui-shared/chat_transport.rs"]
pub mod chat_transport;
pub mod confirmation;
pub mod controller;
pub mod error;
pub mod ledger;
pub mod objective_ui;
pub mod owner_view;
pub mod projection;
pub mod recovery;
pub mod runtime_view;
pub mod scheduler;
#[path = "../../../../hepta-ui-shared/chat.rs"]
mod shared_chat;
pub mod theme;
