"""Build a complete declared exposure index only from pinned saved sample bytes."""
import hashlib
import struct
from pathlib import Path
from exact_cost import need
from exposure_sources import SOURCES, DOMAINS, ROWS, DIGEST_FIELDS, IO_CAPS
from known_usps_test import old_usps_rows


def unpack_row(payload, index, width, work):
    values = struct.unpack_from("<"+str(width)+"f", payload, index*width*4)
    work["F32_scalar_values_read"] += width
    need(all(0 <= v <= 1 for v in values), "bounded_old_sample_values")
    return values


def build_index(locations, reads, checkpoint, work):
    need(type(work) is dict and not work and callable(checkpoint), "fresh_index_work")
    work.update(complete=False, first_error=None, active_input=None, input_pins={},
        selected_NPY={}, rows_by_domain=dict.fromkeys(DOMAINS, 0),
        F32_scalar_values_read=0, sample_rows_recorded=0, f64_bytes_hashed=0,
        f64_row_digest_calls=0, raw_row_digest_calls=0, raw_rational_bytes_hashed=0,
        USPS_decompressed_bytes=0, USPS_fraction_pixels=0, USPS_f64_targets=0,
        source_before_complete=False, source_after_complete=False,
        model_calls=0, new_noise_draws=0, new_AD_calls=0, real_holdout_qualified=False)
    raw, arrays, records = {}, {}, []
    sets = {name: set() for name in DIGEST_FIELDS}
    domain_ids = {name: set() for name in DOMAINS}
    historical_train = {}
    try:
        need(type(locations) is dict and set(locations) == set(SOURCES)
             and all(type(v) is str and Path(v).is_absolute() for v in locations.values())
             and len(set(locations.values())) == len(SOURCES)
             and reads.caps == IO_CAPS and not any(reads.actual.values()),
             "all_nine_exact_source_locations_and_fresh_data_book")
        for name, spec in SOURCES.items():
            work["active_input"] = name
            pin = {k: spec[k] for k in ("bytes", "sha256")}
            raw[name], observed = reads.read(locations[name], pin, 2 << 20)
            work["input_pins"][name] = dict(path=locations[name], **observed)
            if spec["layouts"] is not None:
                layouts = {k: (v[0], tuple(v[1])) for k, v in spec["layouts"].items()}
                arrays[name], work["selected_NPY"][name] = reads.selected(
                    raw[name], set(layouts), layouts, checkpoint)
        work["source_before_complete"] = True

        def emit(domain, source, row, identifier, target, public, raw_hash=None):
            checkpoint()
            need(domain in DOMAINS and type(identifier) is int
                 and identifier not in domain_ids[domain]
                 and len(target) == 512 and len(public) == 1024, "whole_sample_row")
            th, xh = hashlib.sha256(target).hexdigest(), hashlib.sha256(public).hexdigest()
            work["f64_bytes_hashed"] += len(target)+len(public)
            work["f64_row_digest_calls"] += 2
            sets[DIGEST_FIELDS[1]].add(th)
            sets[DIGEST_FIELDS[2]].add(xh)
            if raw_hash is not None:
                need(type(raw_hash) is str and len(raw_hash) == 64, "old_raw_pixel_digest")
                sets[DIGEST_FIELDS[0]].add(raw_hash)
            record = dict(domain=domain, source=source, source_row=row, identifier=identifier,
                raw_usps16_rational_sha256=raw_hash, target_f64le_sha256=th,
                public_f64le_sha256=xh)
            records.append(record)
            domain_ids[domain].add(identifier)
            work["sample_rows_recorded"] += 1
            work["rows_by_domain"][domain] += 1
            return th, xh

        def saved_rows(domain, xname, yname, count, id_start=None, save_train=False):
            xdata, ydata = arrays[xname], arrays[yname]
            need(xdata["id.npy"] == ydata["id.npy"], "same_saved_target_public_row_order")
            for i in range(count):
                checkpoint()
                identifier = struct.unpack_from("<q", xdata["id.npy"], 8*i)[0]
                label = struct.unpack_from("<q", ydata["label.npy"], 8*i)[0]
                need(0 <= label < 10 and (id_start is None or identifier == id_start+i),
                     "saved_label_and_fixed_external_id")
                public = unpack_row(xdata["x.npy"], i, 128, work)
                target = unpack_row(ydata["target.npy"], i, 64, work)
                need(all(v in (0.0, 1.0) for v in public[64:])
                     and all(public[j] == 0.0 for j in range(64) if public[64+j] == 0.0),
                     "saved_corruption_mask_no_resampling")
                hashes = emit(domain, xname+"+"+yname, i, identifier,
                    struct.pack("<64d", *target), struct.pack("<128d", *public))
                if save_train:
                    historical_train[identifier] = hashes
                if domain == DOMAINS[3]:
                    need(identifier in historical_train, "retained_ids_in_original_train_split")
                    work["current_saved_payload_differences"] += int(
                        hashes != historical_train[identifier])

        saved_rows(DOMAINS[0], "digits_train", "digits_train", 1078, save_train=True)
        saved_rows(DOMAINS[0], "digits_val_x", "digits_val_y", 359)
        saved_rows(DOMAINS[0], "digits_test_x", "digits_test_y", 360)
        need(domain_ids[DOMAINS[0]] == set(range(1797)), "complete_original_digits_ids")
        saved_rows(DOMAINS[1], "external_x", "external_y", 3823, id_start=1000000)
        for row, identifier, target, public, raw_hash in old_usps_rows(
                raw["usps_test_raw"], work, checkpoint):
            emit(DOMAINS[2], "usps_test_raw", row, identifier, target, public, raw_hash)
        work["current_saved_payload_differences"] = 0
        saved_rows(DOMAINS[3], "current_training", "current_training", 512)
        need(tuple(work["rows_by_domain"][n] for n in DOMAINS) == ROWS
             and work["sample_rows_recorded"] == 8139
             and work["F32_scalar_values_read"] == 1177344
             and work["f64_row_digest_calls"] == 16278
             and work["f64_bytes_hashed"] == 12501504
             and work["raw_row_digest_calls"] == 2007
             and work["USPS_fraction_pixels"] == 513792
             and work["USPS_f64_targets"] == 128448,
             "all_declared_rows_and_exact_conversion_counts")
        for name, spec in SOURCES.items():
            work["active_input"] = name
            reread, _ = reads.read(locations[name],
                {k: spec[k] for k in ("bytes", "sha256")}, 2 << 20)
            need(reread == raw[name], "original_saved_inputs_unchanged")
        reads.require_closed()
        work["source_after_complete"] = True
        work["complete"] = True
        work["active_input"] = None
        index = dict(schema="ndu.known-exposure-payload-index.v1", domains=list(DOMAINS),
            all_declared_sources_complete=True, rows_by_domain=dict(work["rows_by_domain"]),
            input_pins=dict(work["input_pins"]), source_before_and_after_equal=True,
            canonical_samples="exact saved F32 upcast to little-endian F64; original deterministic USPS test transform",
            labels_excluded_from_duplicate_key=True, private_history_complete=False,
            writer_disjointness_certified=False, semantic_independence_certified=False,
            real_holdout_qualified=False, model_calls=0, new_noise_draws=0)
        index.update({name: sorted(values) for name, values in sets.items()})
        checkpoint()
        return index, records
    except BaseException as error:
        work["complete"] = False
        work["first_error"] = dict(type=type(error).__name__, message=str(error),
                                  active_input=work["active_input"])
        raise
    finally:
        work["IO"] = reads.report()
