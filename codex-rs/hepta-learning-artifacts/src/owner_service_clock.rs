use super::LearningArtifactOwnerService;
use super::LearningArtifactOwnerServiceError;
use super::LearningArtifactPublishRequestV1;
use crate::ArtifactPublicationReceiptV1;
use crate::PftParameterShardPayloadV1;
use crate::VerifiedPftParameterShardsV1;
use crate::owner_host::PublicationPayloadV1;

/// Invocation-local nondecreasing samples from the already selected host clock.
/// This does not provision a clock or attest its trust. The request timestamp
/// remains the admission floor; durable identities never include new samples.
pub(super) struct PublicationClock<'a> {
    floor: u64,
    source: &'a mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
}

impl<'a> PublicationClock<'a> {
    pub(super) fn new(
        floor: u64,
        source: &'a mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
    ) -> Self {
        Self { floor, source }
    }

    pub(super) fn sample(&mut self) -> Result<u64, LearningArtifactOwnerServiceError> {
        let now = (self.source)()?;
        if now < self.floor {
            return Err(LearningArtifactOwnerServiceError::ClockRegression);
        }
        self.floor = now;
        Ok(now)
    }
}

impl LearningArtifactOwnerService {
    /// Publish while sampling the embedding host's existing fallible clock at
    /// durable phase boundaries. This does not provision or attest a clock.
    /// Exact terminal retries keep their historical receipt without sampling.
    pub fn publish_with_clock(
        &mut self,
        request: LearningArtifactPublishRequestV1,
        clock: &mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.publish_payload_with_clock(request, PublicationPayloadV1::Ordinary, clock)
    }

    /// Apply the same phase clock to the existing PFT mode and sidecar path.
    /// All descriptor, immutable contract and durable sidecar checks remain owned
    /// by the existing host; a clock sample is not a sidecar durability receipt.
    pub fn publish_pft_shards_with_clock<'a>(
        &mut self,
        request: LearningArtifactPublishRequestV1,
        verified: &'a VerifiedPftParameterShardsV1,
        payloads: &'a [PftParameterShardPayloadV1<'a>],
        clock: &mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.publish_payload_with_clock(
            request,
            PublicationPayloadV1::PftShards { verified, payloads },
            clock,
        )
    }

    pub(super) fn refresh_publication_time(
        &mut self,
        request: &mut LearningArtifactPublishRequestV1,
        clock: &mut PublicationClock<'_>,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        let now = clock.sample()?;
        self.last_now = now;
        request.now = now;
        Ok(())
    }
}
