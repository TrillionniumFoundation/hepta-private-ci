"""Validate eight local ZIP records and bounded raw-deflate payloads; no JPEG decoder."""
import hashlib
import struct
import zlib
from b07_contract import LIMITS, check
from b07_io import regular_file_identity

LOCAL = struct.Struct("<IHHHHHIIIHH")

def extra_fields(raw):
    cursor, tags = 0, []
    while cursor < len(raw):
        check(cursor + 4 <= len(raw), "truncated local extra-field header")
        tag, amount = struct.unpack_from("<HH", raw, cursor)
        cursor += 4
        check(tag != 1 and tag not in tags, "ZIP64 or duplicate extra field")
        check(cursor + amount <= len(raw), "truncated local extra-field payload")
        tags.append(tag)
        cursor += amount
    check(cursor == len(raw), "exact bounded extra-field consumption")
    return tags

def extract_capture(store, group, http_row, all_members, live):
    check(http_row["passed"] is True and http_row["headers_verified"] is True,
          "verified HTTP Range required before ZIP parsing")
    check(http_row["capture_id"] == group["capture_id"], "same capture response")
    path = store.path(http_row["raw_file"])
    identity = regular_file_identity(path, LIMITS["response_body_and_header_bytes"])
    expected_identity = http_row["raw_identity"]
    check(identity == {"bytes": expected_identity["bytes"], "sha256": expected_identity["sha256"]}
          and identity["bytes"] == group["body_bytes"], "retained Range identity")
    # The whole range is below 3 MiB. This reads ZIP bytes, not decoded image pixels.
    raw = path.read_bytes()
    check(len(raw) == identity["bytes"] and hashlib.sha256(raw).hexdigest() == identity["sha256"],
          "Range bytes unchanged")
    cursor, capture_records = 0, []
    for item in group["members"]:
        frame = item["frame_index"]
        live.update(stage="zip_member", capture_id=group["capture_id"], frame_index=frame,
                    raw_range_sha256=identity["sha256"])
        check(cursor == item["local_header_offset"]-group["start"], "local entry boundary")
        check(cursor + LOCAL.size <= len(raw), "complete local header")
        (signature, needed, flags, method, stamp, date, crc, compressed, plain_size,
         name_size, extra_size) = LOCAL.unpack_from(raw, cursor)
        check(signature == 0x04034B50 and needed == 20, "deflate local header profile")
        check(flags == item["flags"] == 0 and method == item["method"] == 8,
              "no encryption/data descriptor/other compression")
        check(crc == item["crc32"] and compressed == item["compressed_bytes"]
              and plain_size == item["uncompressed_bytes"], "local versus central sizes/CRC")
        name = item["name"].encode("ascii")
        check(name_size == len(name) and extra_size == item["local_extra_bytes"] == 28,
              "exact filename and local extra lengths")
        header_end = cursor + LOCAL.size + name_size + extra_size
        payload_end = header_end + compressed
        check(payload_end <= len(raw) and payload_end-cursor == item["span_bytes"],
              "local entry fits its exact frozen span")
        check(raw[cursor+LOCAL.size:cursor+LOCAL.size+name_size] == name,
              "only the explicitly allowed eight JPEG filenames")
        extra = raw[cursor+LOCAL.size+name_size:header_end]
        tags = extra_fields(extra)
        compressed_payload = raw[header_end:payload_end]
        check(len(compressed_payload) <= LIMITS["compressed_member_bytes"], "compressed member cap")
        decoder = zlib.decompressobj(-15)
        jpeg = decoder.decompress(compressed_payload, plain_size + 1)
        check(len(jpeg) == plain_size and plain_size <= LIMITS["jpeg_file_bytes"],
              "exact bounded JPEG file byte length")
        check(decoder.eof and not decoder.unconsumed_tail and not decoder.unused_data,
              "one complete raw-deflate stream without trailing bytes")
        check(zlib.crc32(jpeg) & 0xFFFFFFFF == crc, "decompressed member CRC")
        relative = "%s/%s/%05d.jpg" % (item["role"], group["capture_id"], frame)
        written = store.write(relative, jpeg, LIMITS["jpeg_file_bytes"])
        check(written["complete_write"] is True and written["fsync_succeeded"] is True,
              "retained member durable write")
        row = dict(written, capture_id=group["capture_id"], frame_index=frame,
                   role=item["role"], archive_name=item["name"], crc32=crc,
                   compressed_bytes=compressed, compressed_sha256=hashlib.sha256(compressed_payload).hexdigest(),
                   range_sha256=identity["sha256"], range_offset=cursor,
                   local_header_bytes=LOCAL.size+name_size+extra_size, extra_field_tags=tags,
                   jpeg_pixel_decode_performed=False)
        all_members.append(row)
        capture_records.append(row)
        live["completed_members"] = len(all_members)
        cursor = payload_end
    check(cursor == len(raw) and len(capture_records) == 8, "exact eight entries and no extra bytes")
    return {"capture_id": group["capture_id"], "passed": True, "members": capture_records,
            "raw_range_identity": identity, "consumed_range_bytes": cursor,
            "directory_entries_in_range": 0, "unselected_ninth_header_read": False}
