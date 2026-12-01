use super::*;
use pretty_assertions::assert_eq;
use std::io::Cursor;

fn shards() -> Vec<PftParameterShardV1> {
    (0..2)
        .map(|owner| PftParameterShardV1 {
            spec: PftParameterShardSpecV1 {
                owner,
                parameters: 20,
                encoding: PftParameterEncodingV1::Float64LittleEndian,
                layout_digest: digest(&format!("owner-{owner}-layout")),
            },
            bytes_digest: Digest32::of_bytes(&[owner as u8; 160]),
        })
        .collect()
}

#[test]
fn complete_shards_publish_through_the_same_fenced_owner() {
    for missing in 0..=4 {
        let shards = shards();
        let fixture = Fixture::with_payload(|binding| {
            let lineage = shards
                .iter()
                .flat_map(|shard| [shard.bytes_digest, shard.spec.layout_digest])
                .enumerate()
                .filter_map(|(index, value)| (index != missing).then_some(value))
                .collect();
            (
                encode_pft_parameter_shards_v1(binding, &shards).fixture("manifest"),
                lineage,
            )
        });
        let mut data = [Cursor::new(vec![0; 160]), Cursor::new(vec![1; 160])];
        let mut readers: Vec<_> = data
            .iter_mut()
            .enumerate()
            .map(|(owner, reader)| PftParameterShardReaderV1 {
                owner: owner as u32,
                reader,
            })
            .collect();
        let layouts: Vec<_> = shards.iter().map(|shard| shard.spec.clone()).collect();
        let proof = verify_pft_parameter_shards_v1(
            &fixture.binding,
            &layouts,
            &fixture.request.payload,
            &mut readers,
        )
        .fixture("all shard bytes");
        let prepared = prepare_pft_sharded_boundary_publication_v1(
            &proof,
            &handoff(&fixture.outcome),
            evidence(),
            fixture.request.clone(),
        );
        if missing != 4 {
            assert_eq!(
                prepared.err(),
                Some(PftParameterShardErrorV1::MissingShardLineage)
            );
            continue;
        }
        let prepared = prepared.fixture("prepare manifest candidate");
        for change in 0..2 {
            let mut foreign = fixture.outcome.clone();
            if change == 0 {
                foreign.binding.operation_id = id("another-job");
            } else {
                foreign.binding.request_digest = digest("another-request");
            }
            assert_eq!(
                prepare_pft_sharded_boundary_publication_v1(
                    &proof,
                    &handoff(&foreign),
                    evidence(),
                    fixture.request.clone()
                )
                .err(),
                Some(PftParameterShardErrorV1::Boundary(
                    PftBoundaryCandidateErrorV1::RequestMismatch
                ))
            );
        }
        let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
        let receipt = prepared.clone().publish(&mut owner).fixture("publish");
        assert_eq!(prepared.publish(&mut owner).fixture("retry"), receipt);
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(
            owner.registry().state(&id("pft-boundary-candidate")),
            Some(ArtifactState::Candidate)
        );
        let mut replaced = fixture.request.clone();
        replaced.payload.push(0);
        assert_eq!(
            prepare_pft_sharded_boundary_publication_v1(
                &proof,
                &handoff(&fixture.outcome),
                evidence(),
                replaced
            )
            .err(),
            Some(PftParameterShardErrorV1::PayloadMismatch)
        );
    }
}
