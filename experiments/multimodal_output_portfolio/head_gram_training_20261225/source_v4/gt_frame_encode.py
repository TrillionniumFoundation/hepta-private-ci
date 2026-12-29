"""Independent zlib/raw frame encoder; exact input is the legacy qp_store byte string."""
import io
import zlib
from gt_frame_format import (MAGIC,HEADER,RAW_RECORD_CAP,FRAME_COUNT_CAP,
                             metadata_bytes,digest,positive_limit)
from gt_frame_decode import read_frame


def encode_record(raw,metadata,ordinal,*,raw_cap=RAW_RECORD_CAP):
    positive_limit(raw_cap,RAW_RECORD_CAP)
    if type(raw) is not bytes or not 0<len(raw)<=raw_cap:
        raise ValueError("A complete bounded original byte record is required")
    if type(ordinal) is not int or not 0<=ordinal<FRAME_COUNT_CAP:
        raise ValueError("Global record sequence cap")
    meta=metadata_bytes(metadata)
    compressor=zlib.compressobj(level=1,wbits=15)
    compressed=compressor.compress(raw)+compressor.flush(zlib.Z_FINISH)
    codec=1 if len(compressed)<len(raw) else 0
    payload=compressed if codec else raw
    frame=HEADER.pack(MAGIC,codec,len(meta),ordinal,len(raw),len(payload),digest(raw),digest(meta))+meta+payload
    # Validate before durable write. This is a codec cost, not a QP call.
    recovered=read_frame(io.BytesIO(frame),raw_cap=raw_cap,physical_remaining=len(frame))
    if recovered is None or recovered["raw"]!=raw or recovered["metadata"]!=metadata:
        raise ValueError("Independent frame self-read differs from the complete original")
    return frame,{"codec":codec,"logical_bytes":len(raw),"payload_bytes":len(payload),
                  "physical_bytes":len(frame),"raw_sha256":digest(raw).hex()}
