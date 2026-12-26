//! Lossless cluster receipts; private seals are restored, never minted here.

use super::ClusterOpeEstimate;
use super::OpeEstimate;
use super::OpeInterval;
use crate::product_result_codec_io::Reader;
use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;
use crate::product_result_codec_io::Writer;

pub(crate) fn write_cluster_estimate(
    writer: &mut Writer,
    receipt: &ClusterOpeEstimate,
    limits: ResultCodecLimitsV1,
) -> Result<(), ResultCodecErrorV1> {
    if !writer.is_measuring() {
        receipt
            .validate_integrity()
            .map_err(|_| ResultCodecErrorV1::Integrity("cluster estimate"))?;
    }
    writer.usize(receipt.point.rows, limits.evaluation_rows)?;
    for value in [
        receipt.point.ips,
        receipt.point.snips,
        receipt.point.doubly_robust,
        receipt.point.effective_sample_size,
        receipt.point.maximum_observed_weight,
    ] {
        writer.fixed(value)?;
    }
    writer.digest(receipt.point.evidence_digest)?;
    writer.authority(receipt.point.authority)?;
    writer.usize(receipt.cluster_count, limits.evaluation_rows)?;
    writer.usize(receipt.largest_cluster_rows, limits.evaluation_rows)?;
    for interval in [
        receipt.ips,
        receipt.snips,
        receipt.doubly_robust,
        receipt.weight_mean,
    ] {
        writer.fixed(interval.lower)?;
        writer.fixed(interval.upper)?;
    }
    writer.digest(receipt.evidence_digest)?;
    writer.authority(receipt.authority)?;
    writer.digest(receipt.receipt_seal)
}

pub(crate) fn read_cluster_estimate(
    reader: &mut Reader<'_>,
    limits: ResultCodecLimitsV1,
) -> Result<ClusterOpeEstimate, ResultCodecErrorV1> {
    let point = OpeEstimate {
        rows: reader.usize(limits.evaluation_rows)?,
        ips: reader.fixed()?,
        snips: reader.fixed()?,
        doubly_robust: reader.fixed()?,
        effective_sample_size: reader.fixed()?,
        maximum_observed_weight: reader.fixed()?,
        evidence_digest: reader.digest()?,
        authority: reader.authority()?,
    };
    let receipt = ClusterOpeEstimate {
        point,
        cluster_count: reader.usize(limits.evaluation_rows)?,
        largest_cluster_rows: reader.usize(limits.evaluation_rows)?,
        ips: read_interval(reader)?,
        snips: read_interval(reader)?,
        doubly_robust: read_interval(reader)?,
        weight_mean: read_interval(reader)?,
        evidence_digest: reader.digest()?,
        authority: reader.authority()?,
        receipt_seal: reader.digest()?,
    };
    receipt
        .validate_integrity()
        .map_err(|_| ResultCodecErrorV1::Integrity("cluster estimate"))?;
    Ok(receipt)
}

fn read_interval(reader: &mut Reader<'_>) -> Result<OpeInterval, ResultCodecErrorV1> {
    Ok(OpeInterval {
        lower: reader.fixed()?,
        upper: reader.fixed()?,
    })
}
