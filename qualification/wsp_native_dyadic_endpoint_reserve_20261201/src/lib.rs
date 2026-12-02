// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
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
//! Exact arithmetic primitive for a saved fixed-Q147 endpoint.
//!
//! This standalone research crate does not authenticate a model, row audit,
//! numerical runtime or target policy. Its successful arithmetic result remains
//! conditional evidence and never replaces an original policy-cell acceptance.
mod reserve;
pub mod wide_dyadic;
pub use reserve::derive_endpoint_bounds;
pub use reserve::inspect_saved_scalars;
pub use reserve::ArithmeticCertificate;
pub use reserve::BoundStatus;
pub use reserve::EndpointBounds;
pub use reserve::InputRefusal;
pub use reserve::InputScope;
pub use reserve::PROFILE;
pub use reserve::Q_WORDS;
#[cfg(test)]
#[path = "lib_tests.rs"]
mod lib_tests;
