// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! Typed native admission, edit, same-candidate verification and in-memory rollback.
//! This library does not register an MCP tool, publish an artifact, or activate a model.
pub mod admission;
pub mod exact;
pub mod forward;
pub mod full_network;
pub mod json;
pub mod request;
pub mod scalenet;
pub mod transaction;

/// Typed certificate profiles only; no model authentication or transaction authority.
pub use hepta_ndu_q32_certificate as ndu_q32;

pub const MAX_INPUT_BYTES: usize = 16 * 1024 * 1024;
pub const MAX_OUTPUT_BYTES: usize = 16 * 1024 * 1024;
