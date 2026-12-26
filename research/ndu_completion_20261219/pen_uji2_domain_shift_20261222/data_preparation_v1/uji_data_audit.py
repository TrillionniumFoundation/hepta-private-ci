"""Fixed UJI/PEN data admission and collision audit; no model or policy execution."""
import hashlib
import io
import stat
import struct
import zipfile
import uji_pen_domain as uji
import pen_pair_data as pen

UJI_ZIP = dict(bytes=2304811, sha256="0881b522911b99d9922820289441b50fd3d307f71cd7f9cc70e86872424a5f90")
UJI_MEMBERS = {
    "uji2.names": dict(bytes=11793, sha256="8db9c52ba48511134a6ca18c18e656e359af2d6b25a74505f46aa69901d75729"),
    "ujipenchars2.txt": dict(bytes=7125974, sha256="cc56f72f8477e763dd06a44746ba05a679e9232468aac93b3a7aad46a0300d61")}
PEN_ZIP = dict(bytes=1668118, sha256=pen.ARCHIVE_SHA256)
PEN_MEMBERS = {
    "pendigits.tra": dict(bytes=502098, sha256="e2b9eb9f0d0467e2b64a4816a3420edf2b8043447576f4b84337aba44a9f97d3"),
    "pendigits.tes": dict(bytes=234366, sha256="8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015")}
PEN_ALL_NAMES = {"pendigits-orig.names", "pendigits-orig.tes.Z", "pendigits-orig.tra.Z",
                 "pendigits.names", "pendigits.tes", "pendigits.tra"}
MEMBER_READ_CAP = 8
MEMBER_BYTE_CAP = 7874239
DEGENERATE = {"positive_bbox_extent", "positive_drawn_arc"}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def expand(raw, which, checkpoint, work):
    """Only two fixed ZIPs; open only their four declared ordinary members."""
    need(which in ("uji", "pen"), "only_two_archive_profiles")
    expected, members, names = ((UJI_ZIP, UJI_MEMBERS, set(UJI_MEMBERS)) if which == "uji"
                                else (PEN_ZIP, PEN_MEMBERS, PEN_ALL_NAMES))
    need(pin(raw) == expected and which not in work["archives"], "one_complete_pinned_archive")
    checkpoint()
    pos = raw.rfind(b"PK\x05\x06", max(0, len(raw) - 65557))
    need(pos >= 0 and pos + 22 <= len(raw), "bounded_zip_EOCD")
    _, disk, cd_disk, on_disk, total, cd_bytes, cd_start, comment = struct.unpack_from("<4s4H2LH", raw, pos)
    need(disk == cd_disk == 0 and on_disk == total == len(names) and comment <= 1024
         and pos + 22 + comment == len(raw) and 0 < cd_bytes <= 8192
         and 0 < cd_start and cd_start + cd_bytes == pos, "fixed_non_ZIP64_directory")
    observation = dict(pin=expected, members=[], opened={})
    work["archives"][which] = observation
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        listed = archive.infolist()
        need(len(listed) == len(names) and {m.filename for m in listed} == names,
             "whole_exact_member_names")
        spans = []
        for m in listed:
            checkpoint()
            mode = m.external_attr >> 16
            need(not m.is_dir() and not m.flag_bits & ((1 << 0) | (1 << 6) | (1 << 13))
                 and stat.S_IFMT(mode) in (0, stat.S_IFREG)
                 and m.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and 0 < m.file_size <= 16*1024**2 and 0 <= m.compress_size <= len(raw)
                 and 0 <= m.header_offset < cd_start, "ordinary_fixed_member")
            off = m.header_offset
            need(off + 30 <= cd_start and raw[off:off+4] == b"PK\x03\x04", "local_header")
            fields = struct.unpack_from("<4s5H3L2H", raw, off)
            nl, el = fields[-2:]
            end = off + 30 + nl + el + m.compress_size
            need(0 < nl <= 128 and el <= 2048 and end <= cd_start, "local_payload_bounds")
            spans.append((off, end))
            observation["members"].append(dict(name=m.filename, bytes=m.file_size,
                compressed_bytes=m.compress_size, crc32=m.CRC, flags=m.flag_bits,
                method=m.compress_type, local_header_offset=off))
        spans.sort()
        need(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "disjoint_member_payloads")
        for name in sorted(members):
            checkpoint()
            spec = members[name]
            m = archive.getinfo(name)
            need(m.file_size == spec["bytes"] and
                 work["read_reservations"] + 2 <= MEMBER_READ_CAP and
                 work["requested_bytes"] + m.file_size + 2 <= MEMBER_BYTE_CAP,
                 "whole_member_reservation_before_open")
            work["read_reservations"] += 2
            with archive.open(m, "r") as stream:
                work["read_calls"] += 1
                work["requested_bytes"] += m.file_size + 1
                payload = stream.read(m.file_size + 1)
                work["returned_bytes"] += len(payload)
                need(len(payload) == m.file_size, "member_whole_CRC_length")
                work["read_calls"] += 1
                work["requested_bytes"] += 1
                need(stream.read(1) == b"", "member_EOF")
            need(pin(payload) == spec, "member_full_pin")
            observation["opened"][name] = spec
            result[name] = payload
    return result


def admit_previous(acquisition, old_result, old_receipt, old_manifest, archive_path):
    need(acquisition["schema"] == "hepta.pen.uji2.fixed-acquisition.v1"
         and acquisition["passed"] is True and acquisition["first_error"] is None
         and acquisition["cleanup_errors"] == []
         and acquisition["archive_and_two_members_complete"] is True
         and acquisition["observed_archive_pin"] == UJI_ZIP
         and acquisition["opened_members"] == UJI_MEMBERS
         and acquisition["source_before"] == acquisition["source_after"]
         and acquisition["outputs"]["uji2.zip"]["pin"] == UJI_ZIP
         and acquisition["outputs"]["uji2.zip"]["path"] == archive_path
         and acquisition["outputs"]["uji2.zip"]["full_readback"] is True
         and acquisition["resolved_archive_url"] ==
             "https://archive.ics.uci.edu/static/public/177/uji+pen+characters+version+2.zip"
         and acquisition["work_before_RESULT"]["network_attempts"] == 2
         and acquisition["converter_called"] is False and acquisition["model_calls"] == 0
         and acquisition["fits"] == 0 and acquisition["evaluation_authorized"] is False,
         "accepted_identity_only_acquisition")
    need(old_result["schema"] == "hepta.pen-pair.data-only-result.v1"
         and old_result["passed"] is True and old_result["first_error"] is None
         and old_result["work"]["complete"] is True
         and old_result["work"]["parsed_rows"] == 10992
         and old_result["work"]["within_split_duplicate_rows"] == 0
         and old_result["work"]["test_train_duplicates"] == 0
         and old_result["archive_before"] == old_result["archive_after"]
         and old_result["archive_before"]["pin"] == PEN_ZIP,
         "accepted_complete_original_PEN_data")
    need(old_receipt["schema"] == "hepta.pen-pair.fixed-data.v1"
         and old_receipt["archive_sha256"] == PEN_ZIP["sha256"]
         and old_receipt["member_pins"] == PEN_MEMBERS
         and old_receipt["replacement_rows"] == 0
         and old_receipt["selection_uses_labels"] is False
         and old_receipt["fixture_prediction_bytes_are_not_labels"] is True
         and old_manifest["files"]["DATA_RECEIPT.json"] == pin(pen.canonical_bytes(old_receipt))
         and old_result["outputs"]["DATA_RECEIPT.json"] == pin(pen.canonical_bytes(old_receipt)),
         "original_PEN_receipt_binding")


def pen_inventory(parts, receipt, checkpoint, work):
    """Keep every official PEN row, including the already exposed complements."""
    rows = []
    for name, count in (("pendigits.tra", 7494), ("pendigits.tes", 3498)):
        rows.extend(pen._rows(parts[name], count, name[-3:], work, checkpoint))
    need(len(rows) == work["parsed_rows"] == 10992, "all_original_PEN_inputs")
    by_source = {(r["split"], r["row"]): r for r in rows}
    by_payload = {}
    for r in rows:
        checkpoint()
        need(r["points"] not in by_payload, "historical_zero_coordinate_duplicates_still_exact")
        r["roles"] = []
        by_payload[r["points"]] = r
    sizes = {"critic_fit": 1024, "baseline_calibration": 256, "exposed_test": 512}
    seen = set()
    need(set(receipt["selections"]) == set(sizes), "three_original_selection_roles")
    for role, size in sizes.items():
        section = receipt["selections"][role]
        need(section["pair_count"] == size//2 and len(section["rows"]) == size, "complete_role_rows")
        for index, saved in enumerate(section["rows"]):
            checkpoint()
            need(len(saved["original_rows"]) == 1, "original_no_duplicate_sources")
            source = tuple(saved["original_rows"][0])
            need(source in by_source and source not in seen, "original_disjoint_role_identity")
            seen.add(source)
            row = by_source[source]
            need(hashlib.sha256(row["points"]).hexdigest() == saved["points_sha256"],
                 "old_role_actual_coordinate_bytes")
            row["roles"].append(role)
            if role == "critic_fit":
                row["roles"].append("readout_decoder_A" if index < 512 else "readout_critic_B")
            work["role_joins"] += 1
    inventory = [dict(split=r["split"], row=r["row"], payload_hex=r["points"].hex(),
                      label=r["label"], roles=r["roles"]) for r in rows]
    work["complete"] = True
    return by_payload, inventory


def raw_key(strokes):
    """Exact coordinates and stroke boundaries; character/writer/label are not equality keys."""
    chunks = [b"UJI2RAW1", bytes([len(strokes)])]
    for stroke in strokes:
        chunks.append(len(stroke).to_bytes(4, "little"))
        chunks.extend(struct.pack("<ii", x, y) for x, y in stroke)
    return b"".join(chunks)


def collision_audit(raw, prepared, pen_rows, checkpoint, state):
    need(not state, "fresh_collision_audit")
    work = dict(samples=0, points=0, edge_checks=0, zero_edges=0, sqrt_calls=0,
                arc_additions=0, sampled_positions=0, quantized_coordinates=0,
                selected_reused=0, other_transform_attempts=0, other_transform_returned=0,
                nonselected_degenerate=0, raw_key_bytes=0, last_completed_ordinal=None)
    state.update(schema="hepta.uji2.complete-collision-audit.v1", complete=False,
                 first_error=None, work=work, records=[], raw_duplicate_groups=[],
                 normalized_duplicate_groups=[], PEN_matches=[], summary=None,
                 replacement_rows=0, match_uses_labels=False, candidate_selection_changed=False)
    try:
        selected = {}
        for pair, ids, labels in zip(prepared["inference"],
                                    prepared["receipt"]["identities"], prepared["scoring"]):
            for values, ident, label in zip(pair, ids, labels):
                ordinal = ident["ordinal"]
                need(ordinal not in selected, "unique_selected_ordinal")
                selected[ordinal] = (bytes(values), ident, label)
        need(len(selected) == 400 and len(prepared["inference"]) == 200, "fixed_selected_payloads")
        raw_groups, normalized = {}, {}
        for row in uji.records(raw, checkpoint, work):
            checkpoint()
            ordinal = row["ordinal"]
            key = raw_key(row["strokes"])
            work["raw_key_bytes"] += len(key)
            need(work["raw_key_bytes"] <= 17*1024**2, "bounded_raw_equality_storage")
            raw_groups.setdefault(key, []).append(ordinal)
            chosen = ordinal in selected
            need(chosen == (row["partition"] == "tst" and row["character"] in "0123456789"),
                 "same_complete_selected_domain")
            payload = None
            if chosen:
                payload, ident, label = selected[ordinal]
                need(ident["session"] == row["session"] and ident["source_line"] == row["line"]
                     and label == int(row["character"])
                     and hashlib.sha256(payload).hexdigest() == ident["payload_sha256"],
                     "reuse_original_selected_transform_identity")
                work["selected_reused"] += 1
                status = "selected_original_transform_reused"
            else:
                work["other_transform_attempts"] += 1
                try:
                    payload, _ = uji.pen8(row["strokes"], checkpoint, work)
                    work["other_transform_returned"] += 1
                    status = "normalized"
                except ValueError as exc:
                    if str(exc) not in DEGENERATE:
                        raise
                    status = "not_convertible:" + str(exc)
                    work["nonselected_degenerate"] += 1
            if payload is not None:
                normalized.setdefault(payload, []).append(ordinal)
            state["records"].append(dict(ordinal=ordinal, source_line=row["line"],
                session=row["session"], character=row["character"], selected=chosen,
                raw_sha256=hashlib.sha256(key).hexdigest(), raw_bytes=len(key),
                normalization=status, payload_hex=None if payload is None else payload.hex()))
            work["last_completed_ordinal"] = ordinal
        need(work["samples"] == len(state["records"]) == 11640
             and work["selected_reused"] == 400 and work["other_transform_attempts"] == 11240
             and work["other_transform_returned"] + work["nonselected_degenerate"] == 11240,
             "complete_raw_and_normalized_domains")
        state["raw_duplicate_groups"] = sorted(
            [dict(representative=v[0], raw_sha256=hashlib.sha256(k).hexdigest(),
                  raw_bytes=len(k), ordinals=v) for k, v in raw_groups.items() if len(v) > 1],
            key=lambda g:g["representative"])
        state["normalized_duplicate_groups"] = [
            dict(payload_hex=k.hex(), ordinals=v) for k, v in sorted(normalized.items()) if len(v) > 1]
        for payload, ordinals in sorted(normalized.items()):
            checkpoint()
            if payload in pen_rows:
                r = pen_rows[payload]
                state["PEN_matches"].append(dict(payload_hex=payload.hex(), UJI_ordinals=ordinals,
                    selected_UJI_ordinals=[i for i in ordinals if i in selected],
                    PEN=dict(split=r["split"], row=r["row"], label=r["label"], roles=r["roles"])))
        state["summary"] = dict(raw_groups=len(raw_groups), raw_duplicate_groups=len(state["raw_duplicate_groups"]),
            normalized_rows=sum(map(len, normalized.values())), normalized_groups=len(normalized),
            normalized_duplicate_groups=len(state["normalized_duplicate_groups"]),
            nonconvertible_rows=work["nonselected_degenerate"],
            PEN_unique_payloads_compared=len(pen_rows), PEN_matching_payloads=len(state["PEN_matches"]),
            UJI_rows_matching_PEN=sum(len(r["UJI_ordinals"]) for r in state["PEN_matches"]),
            selected_rows_matching_PEN=sum(len(r["selected_UJI_ordinals"]) for r in state["PEN_matches"]),
            comparison="exact 16-byte equality; no label-dependent matching",
            full_original_PEN_model_exposure=True, new_model_calls=0, independent_generalization_passed=None)
        state["complete"] = True
    except BaseException as exc:
        state["first_error"] = dict(type=type(exc).__name__, message=str(exc)[:2000])
        raise
