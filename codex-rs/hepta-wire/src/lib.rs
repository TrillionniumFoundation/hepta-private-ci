//! Deterministic local wire envelopes for Hepta module ports.
//!
//! V1 remains an immutable payload-digest framing contract. V2 adds a
//! metadata-bound frame digest, explicit version/capability negotiation,
//! schema admission and bounded incremental decoding. None of these values
//! transport authority: consumers must validate an independently issued grant
//! at the effect boundary.
//!
//! Production callers should enter through [`HardenedWireSession`]. The lower
//! framing, compatibility and test primitives remain public for staged legacy
//! migration, protocol tooling and qualification, but they are not an alternate
//! production owner and do not by themselves establish canonical authenticated
//! application payloads.
//!
//! StreamingDecoder and read_frame keep the accepted legacy error and
//! Result contracts. New session owners use LosslessStreamingDecoder and
//! read_frame_bounded / read_frame_with_budget so completed prefixes,
//! terminal errors and consumed-byte/work budgets remain observable together.

#![forbid(unsafe_code)]

mod authentication;
mod bounded_read;
mod codec_binding;
mod directional_session;
mod envelope;
mod envelope_v2;
mod feed;
mod frame;
mod frame_header;
mod hardened_session;
mod managed_session;
mod managed_stream;
mod record_stream;
mod registry;
mod schema;
mod secure_session;
mod session;
mod stream;
mod version;

pub use bounded_read::ReadFrameBudget;
pub use bounded_read::ReadFrameBudgetExceeded;
pub use bounded_read::read_frame as read_frame_bounded;
pub use bounded_read::read_frame_with_budget;
pub use codec_binding::BoundPayloadCodec;
pub use codec_binding::BoundWireSessionError;
pub use codec_binding::CodecBindingError;
pub use codec_binding::PayloadCodecBinding;
pub use codec_binding::verify_codec_binding;
pub use directional_session::AuthenticatedWireSession;
pub use directional_session::SessionEndpoint;
pub use directional_session::SessionMacKey;
pub use envelope::MAX_WIRE_PAYLOAD_BYTES;
pub use envelope::WireEnvelope;
pub use envelope::WireError;
pub use envelope_v2::WIRE_V2_VERSION;
pub use envelope_v2::WireEnvelopeV2;
pub use envelope_v2::WireV2Error;
pub use feed::DecodeFeed;
pub use frame::DecodeFrameError;
pub use frame::DecodedEnvelope;
pub use frame::decode_frame;
pub use frame_header::FrameHeader;
pub use frame_header::FrameHeaderParseError;
pub use frame_header::FrameHeaderValidationError;
pub use frame_header::HeaderIdentityField;
pub use frame_header::MAX_WIRE_FRAME_BYTES;
pub use frame_header::MAX_WIRE_IDENTITY_BYTES;
pub use frame_header::ValidatedFrameHeader;
pub use frame_header::WIRE_HEADER_BYTES;
pub use frame_header::WIRE_MAGIC;
pub use hardened_session::HardenedWireSession;
pub use hardened_session::HardenedWireSessionError;
pub use managed_session::ManagedAuthenticatedWireSession;
pub use managed_session::ManagedSessionError;
pub use managed_session::SessionLifecycleState;
pub use record_stream::ManagedRecordStream;
pub use record_stream::RecordStreamBatch;
pub use record_stream::RecordStreamBudget;
pub use record_stream::RecordStreamError;
pub use record_stream::RecordStreamLimits;
pub use registry::CanonicalizationProfile;
pub use registry::FrozenAdmissionError;
pub use registry::FrozenSchemaRegistry;
pub use registry::FrozenSchemaRegistryBuilder;
pub use registry::GenerationPolicy;
pub use registry::MAX_FROZEN_SCHEMA_ENTRIES;
pub use registry::MAX_POLICY_SUBJECTS;
pub use registry::RegistryBuildError;
pub use registry::SchemaPolicy;
pub use schema::PayloadCodec;
pub use schema::SchemaAdmissionError;
pub use schema::SchemaCodecError;
pub use schema::SchemaDescriptor;
pub use schema::SchemaRegistry;
pub use schema::decode_typed;
pub use schema::encode_typed;
pub use secure_session::AuthenticatedSessionError;
pub use secure_session::MAX_AUTHENTICATED_RECORD_BYTES;
pub use secure_session::MAX_CHANNEL_BINDING_BYTES;
pub use secure_session::MIN_CHANNEL_BINDING_BYTES;
pub use secure_session::NegotiationTranscript;
pub use secure_session::SessionErrorContext;
pub use secure_session::WireSession;
pub use secure_session::WireSession as NegotiatedSession;
pub use secure_session::WireSessionError;
pub use session::NegotiatedDecodeBatch;
pub use session::NegotiatedDecodeError;
pub use session::NegotiatedStreamingDecoder;
pub use session::WireSessionDecodeBatch;
pub use session::WireSessionDecodeError;
pub use session::WireSessionDecoder;
// Frozen legacy parser and Result-based push remain compatibility entrypoints.
pub use stream::MAX_BUFFERED_WIRE_FRAMES;
pub use stream::ReadFrameError;
pub use stream::StreamDecodeError;
pub use stream::StreamingDecoder;
pub use stream::read_frame;
pub use managed_stream::MAX_WIRE_FRAMES_PER_FEED;
pub use managed_stream::BoundedReadFrameError;
pub use managed_stream::StreamDecodeBatch;
pub use managed_stream::LosslessStreamDecodeError;
pub use managed_stream::LosslessStreamingDecoder;
pub use version::MAX_NEGOTIATION_VERSIONS;
pub use version::NegotiatedWire;
pub use version::NegotiationError;
pub use version::NegotiationOffer;
pub use version::WireCapabilities;
pub use version::WireVersion;
pub use version::negotiate;
pub use version::negotiate_strict;

#[cfg(test)]
#[path = "property_tests.rs"]
mod property_tests;
