"""Finite synthetic qualification; no real MNIST files or model calls."""
import gzip
import hashlib
import os
import struct
from fractions import Fraction

COUNT, ID_BASE = 10000, 2000000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def array_id(value):
    return dict(shape=list(value.shape), dtype=value.dtype.str,
                c_contiguous=bool(value.flags.c_contiguous),
                payload_sha256=digest(value.tobytes(order="C")))


def layout(value, shape, dtype):
    return (value.shape == shape and value.dtype.str == dtype
            and bool(value.flags.c_contiguous))


def save_arrays(ctx, name, **arrays):
    path = ctx.output / name
    with path.open("xb") as stream:
        ctx.np.savez_compressed(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(file=ctx.identity(path),
                arrays={key: array_id(value) for key, value in arrays.items()})


def refuse(ctx, group, name, function, args, message, detail=None):
    ctx.active = name
    caught = None
    try:
        ctx.call(function, *args)
    except Exception as error:
        caught = dict(type=type(error).__name__, message=str(error))
    ctx.record(group, name, {"expected_rejection":
               caught == dict(type="ValueError", message=message)},
               dict(exception=caught, fixture=detail))


def synthetic(np):
    images = np.zeros((COUNT, 28, 28), dtype=np.uint8)
    images[1] = 255
    positions = ((0, 0), (0, 27), (27, 0), (27, 27),
                 (3, 3), (7, 7), (14, 13), (20, 21))
    for row, (i, j) in enumerate(positions, 2):
        images[row, i, j] = 255
    for i in range(28):
        for j in range(28):
            images[10, i, j] = 255 * ((i + j) % 2)
            images[11, i, j] = (28 * i + j) % 256
    labels = np.array([i % 10 for i in range(COUNT)], dtype=np.uint8)
    return images, labels


def format_cases(ctx, images, labels):
    np, adapter = ctx.np, ctx.adapter
    image_data, label_data = images.tobytes(), labels.tobytes()
    ih, lh = struct.pack(">4I", 2051, COUNT, 28, 28), struct.pack(">2I", 2049, COUNT)
    bad_label = labels.copy()
    bad_label[-1] = 10
    fixtures = (
        ("image_ok", "images", ih + image_data, None, None),
        ("label_ok", "labels", lh + label_data, None, None),
        ("image_magic", "images", struct.pack(">4I", 0, COUNT, 28, 28) + image_data,
         "idx_magic_dimensions_images", None),
        ("image_equal_area_wrong_shape", "images",
         struct.pack(">4I", 2051, COUNT, 14, 56) + image_data,
         "idx_magic_dimensions_images", None),
        ("image_extra", "images", ih + image_data + b"\0",
         "idx_exact_decompressed_length_images", None),
        ("image_short", "images", ih + image_data[:-1],
         "idx_exact_decompressed_length_images", None),
        ("label_magic", "labels", struct.pack(">2I", 0, COUNT) + label_data,
         "idx_magic_dimensions_labels", None),
        ("label_count", "labels", struct.pack(">2I", 2049, COUNT - 1) + label_data,
         "idx_magic_dimensions_labels", None),
        ("label_extra", "labels", lh + label_data + b"\0",
         "idx_exact_decompressed_length_labels", None),
        ("label_short", "labels", lh + label_data[:-1],
         "idx_exact_decompressed_length_labels", None),
        ("label_value_ten", "labels", lh + bad_label.tobytes(), "label_range", None),
        ("compressed_sha", "images", ih + image_data, "compressed_sha256_images", "sha"),
        ("compressed_length", "images", ih + image_data,
         "compressed_file_kind_or_length_images", "length"),
    )
    fixture_dir = ctx.output / "synthetic_idx"
    fixture_dir.mkdir()
    for name, kind, raw, reason, damage in fixtures:
        ctx.tick()
        ctx.active = name
        compressed = gzip.compress(raw, mtime=0)
        path = fixture_dir / (name + ".gz")
        with path.open("xb") as stream:
            stream.write(compressed)
            stream.flush()
            os.fsync(stream.fileno())
        old = adapter.PINS[kind]
        expected_sha = digest(compressed)
        if damage == "sha":
            expected_sha = ("0" if expected_sha[0] != "0" else "1") + expected_sha[1:]
        # Only the compressed size/hash change; official name and header remain fixed.
        adapter.PINS[kind] = (old[0], len(compressed) + int(damage == "length"),
                              expected_sha, old[3])
        detail = dict(file=ctx.identity(path), kind=kind,
                      raw_bytes=len(raw), raw_sha256=digest(raw),
                      expected_header=list(old[3]), pin_size=adapter.PINS[kind][1],
                      pin_sha256=expected_sha)
        try:
            if reason is not None:
                refuse(ctx, "format", name, "read_pinned", (path, kind), reason, detail)
            else:
                value, receipt = ctx.call("read_pinned", path, kind)
                expected = images if kind == "images" else labels
                ctx.record("format", name, {
                    "all_values": bool(np.array_equal(value, expected)),
                    "layout": layout(value, expected.shape, "|u1"),
                }, dict(fixture=detail, returned_receipt=receipt, array=array_id(value)))
        finally:
            adapter.PINS[kind] = old


def geometry_cases(ctx, images):
    np = ctx.np
    ctx.active = "fraction_area_all_rows"
    overlap = [[max(Fraction(0), min(Fraction(i + 1), Fraction(7 * (a + 1), 2))
                    - max(Fraction(i), Fraction(7 * a, 2))) for i in range(28)]
               for a in range(8)]
    expected64 = np.zeros((COUNT, 64), dtype=np.float64)
    exact_rows = []
    for row in range(12):
        ctx.tick()
        exact_row = []
        for a in range(8):
            for b in range(8):
                mass = sum((overlap[a][i] * overlap[b][j] * int(images[row, i, j])
                            for i in range(28) if overlap[a][i]
                            for j in range(28) if overlap[b][j]), Fraction(0))
                exact = mass / (Fraction(49, 4) * 255)
                expected64[row, 8 * a + b] = float(exact)
                exact_row.append([exact.numerator, exact.denominator])
        exact_rows.append(exact_row)
    expected = expected64.astype("<f4")
    expected_weights = [[int(2 * q) for q in row] for row in overlap]
    target, weights = ctx.call("area_targets", images)
    checks = {
        "all_640000_binary32_values": bool(np.array_equal(target.view("<u4"), expected.view("<u4"))),
        "target_layout": layout(target, (COUNT, 64), "<f4"),
        "weights_twice_fraction_overlap": weights == expected_weights,
    }
    saved = save_arrays(ctx, "geometry_first.npz", images=images, target=target,
                        reference_target=expected, weights=np.asarray(weights, dtype="<i8"),
                        reference_weights=np.asarray(expected_weights, dtype="<i8"))
    ctx.record("geometry", "fraction_area_all_rows", checks,
               dict(saved=saved, exact_first_twelve_rows=exact_rows,
                    remaining_reference_rows_zero=[12, COUNT - 1],
                    reference_conversion="exact Fraction -> binary64 -> binary32"))
    refuse(ctx, "geometry", "area_bad_shape", "area_targets",
           (images.reshape(COUNT, 784),), "area_input_layout")
    refuse(ctx, "geometry", "area_bad_dtype", "area_targets",
           (images.astype(np.uint16),), "area_input_layout")
    return target


def corruption_cases(ctx, target):
    np = ctx.np
    ctx.active = "corruption_two_complete_calls"
    copy = target.copy()
    before = [array_id(target), array_id(copy)]
    first = ctx.call("fixed_corruptions", target)
    saved = save_arrays(ctx, "corruption_first.npz",
                        x=first[0], id=first[1], sigma=first[2])
    second = ctx.call("fixed_corruptions", copy)
    first_ids = [array_id(x) for x in first]
    second_ids = [array_id(x) for x in second]
    ctx.write("CORRUPTION_SECOND_IDENTITIES.json", dict(
        schema="hepta.mnist-adapter.second-corruption-identities.v1",
        arrays=dict(zip(("x", "id", "sigma"), second_ids)),
        target_before=before[1], target_after=array_id(copy)))
    expected_ids = np.arange(ID_BASE, ID_BASE + COUNT, dtype="<i8")
    allowed_sigma = np.array([0.05, 0.2, 0.4], dtype="<f4")
    checks = {
        "complete_x_identity": first_ids[0] == second_ids[0]
            and all(layout(v[0], (COUNT, 128), "<f4") for v in (first, second)),
        "complete_id_identity": first_ids[1] == second_ids[1]
            and all(layout(v[1], (COUNT,), "<i8") for v in (first, second)),
        "complete_sigma_identity": first_ids[2] == second_ids[2]
            and all(layout(v[2], (COUNT,), "<f4") for v in (first, second)),
        "fixed_ids": all(bool(np.array_equal(v[1], expected_ids)) for v in (first, second)),
        "binary_masks": all(bool(np.isin(v[0][:, 64:], [0, 1]).all()) for v in (first, second)),
        "hidden_pixels_zero": all(bool((v[0][:, :64][v[0][:, 64:] == 0] == 0).all())
                                  for v in (first, second)),
        "finite_unit_range": all(bool(np.isfinite(v[0]).all()
                                    and ((v[0] >= 0) & (v[0] <= 1)).all()) for v in (first, second)),
        "sigma_binary32_set": all(bool(np.isin(v[2], allowed_sigma).all()) for v in (first, second)),
        "targets_unchanged": before == [array_id(target), array_id(copy)],
    }
    ctx.record("corruption", "corruption_two_complete_calls", checks,
               dict(first=saved, second_full_array_identities=second_ids,
                    rows_per_call=COUNT, sigma_array_saved_only_in_qualification=True))
    refuse(ctx, "corruption", "corruption_bad_shape", "fixed_corruptions",
           (target[:, :63],), "corruption_target_layout")
    refuse(ctx, "corruption", "corruption_bad_dtype", "fixed_corruptions",
           (target.astype(np.float64),), "corruption_target_layout")
