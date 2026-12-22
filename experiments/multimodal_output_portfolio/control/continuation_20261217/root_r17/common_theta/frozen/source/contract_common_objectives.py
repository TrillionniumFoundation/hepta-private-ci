"""Three objective contractions against the one common 48-column basis.

This is a bounded streaming F64 operation on newly collected saved vectors.
It uses the unchanged F64 phase-I basis reconstruction, not its elastic LP.
It performs no model/VJP/codec calls and no parameter update.
"""
import hashlib
import os
from pathlib import Path
import stat

import torch
import anchored_norm_matrix as norm

ARMS = ("mean", "ndu", "resource")
P, CHUNK = 827123, 4096
NORM_SHA256 = "9a079b3be4c80c99655bca356da20cada0a40aaa2b114a3719aba496d6355cc0"


def need(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def identity(information):
    return (information.st_dev, information.st_ino, information.st_size,
            information.st_mtime_ns, information.st_ctime_ns)


def contract_objectives(theta_raw, collection, basis_report, scales,
                        root, check, norm_source_raw, charge_stream):
    """Exactly 202 blocks, 51 complete streams and 144 objective entries.

    The caller must have already received the 2304 quality matrix and common
    radius/basis admission. This function does not turn the exact norm of the
    represented pre-scaled vector into an exact norm of a rounded basis, nor
    certify that a saved vector is a mathematical network derivative.
    """
    need(hashlib.sha256(norm_source_raw).hexdigest() == NORM_SHA256,
         "fixed terminal basis reconstruction source")
    need(collection["schema"] == "common-theta-terminal-objective-collection.v1"
         and collection["objective_channel"] == "terminal"
         and collection["legacy_quality_channel"] == "fixed_actual_leaf_mass"
         and collection["old_legacy_proxy_LP_schema_compatible"] is False
         and basis_report["policy_mask_applied_before_new_scale_and_all_contractions"] is True
         and basis_report["frozen_parameter_words"] == 292035
         and basis_report["update_free_parameter_words"] == 535088,
         "new terminal collection and six-block projection only")
    need(type(theta_raw) is bytes and len(theta_raw) == 3308492
         and hashlib.sha256(theta_raw).hexdigest() == collection["seed_sha256"],
         "same common thetaF coordinate origin")
    native = collection["native_quality"]
    averages = collection["objective_averages"]
    need(len(native) == 48 and len(scales) == 48
         and len(basis_report["basis"]) == 48
         and len(averages) == 3, "complete common basis and objective average menu")
    need([record["arm"] for record in averages] == list(ARMS)
         and all(record["dtype"] == "f64le" and record["averaging_passes"] == 1
                 and record["divisor"] == 8 and record["summed_contexts"] == list(range(8))
                 for record in averages), "one already-applied global average")
    for ordinal, (record, basis, scale) in enumerate(zip(native, basis_report["basis"], scales)):
        need(record["ordinal"] == ordinal and record["context"] == ordinal//6
             and record["modality"] == 1+(ordinal%6)//2
             and record["family"] == ("continuous_q" if ordinal%2 == 0 else "legacy_fixed_mass_terminal")
             and record["dtype"] == "f64le", "original complete quality-vector ordering")
        need(basis["row"] == ordinal
             and basis["source_gradient_sha256"] == record["file"]["sha256"]
             and basis["normalization_exponent"] == scale["normalization_exponent"]
             and basis["basis_shift"] == scale["basis_shift"],
             "same common basis scale and gradient identities")
        need(type(scale["normalization_exponent"]) is int
             and -1074 <= scale["normalization_exponent"] <= 1024
             and type(scale["basis_shift"]) is int and 0 <= scale["basis_shift"] <= 20,
             "same bounded F64 normalization and dyadic shift")
    records = [record["file"] for record in native]+[record["file"] for record in averages]
    task_root = Path(root)
    need(task_root.is_absolute() and task_root.resolve() == task_root, "canonical private task root")
    need(len({record["name"] for record in records}) == 51, "51 distinct complete vector files")
    h = norm.headroom(norm.f32_vector(theta_raw).double())
    exponents = torch.tensor([-scale["normalization_exponent"] for scale in scales], dtype=torch.int64)
    shifts = torch.tensor([-scale["basis_shift"] for scale in scales], dtype=torch.int64)
    handles, initial_stats, hashes = [], [], []
    matrix = torch.zeros((3, 48), dtype=torch.float64, device="cpu")
    consumed = blocks = 0
    try:
        for record in records:
            relative = Path(record["name"])
            need(not relative.is_absolute() and ".." not in relative.parts
                 and record["bytes"] == 8*P, "bounded full F64 vector path and size")
            path = task_root/relative
            need(path.resolve() == path and path.is_file(), "existing canonical vector")
            handle = path.open("rb")
            handles.append(handle)
            information = os.fstat(handle.fileno())
            need(stat.S_ISREG(information.st_mode) and information.st_size == 8*P,
                 "complete regular native vector")
            initial_stats.append(identity(information))
            hashes.append(hashlib.sha256())
        for start in range(0, P, CHUNK):
            check()
            width = min(CHUNK, P-start)
            parts = []
            for handle, hasher in zip(handles, hashes):
                raw = handle.read(8*width)
                charge_stream(len(raw))
                need(len(raw) == 8*width, "full stream block, no parameter padding")
                consumed += len(raw)
                hasher.update(raw)
                parts.append(torch.frombuffer(bytearray(raw), dtype=torch.float64))
            quality = torch.stack(parts[:48])
            objectives = torch.stack(parts[48:])
            norm.finite(quality, "all quality source words")
            norm.finite(objectives, "all already-averaged objective source words")
            projected = norm.mask_basis_block(quality.clone(), start)
            u = torch.ldexp(projected, exponents[:, None])
            need(bool((u.abs() <= 1).all()), "same global column normalization")
            v = u*h[start:start+width][None, :]
            basis = torch.ldexp(v, shifts[:, None])
            norm.finite(basis, "represented common basis block")
            need(bool((basis.abs() <= h[start:start+width][None, :]).all()), "same box headroom")
            product = objectives @ basis.T
            norm.finite(product, "144 F64 objective block contractions")
            matrix.add_(product)
            norm.finite(matrix, "fixed 202-block objective accumulation")
            blocks += 1
            del parts, quality, objectives, projected, u, v, basis, product
        need(blocks == 202 and width == 3827 and consumed == 337466184,
             "complete finite contraction menu")
        for handle, information, hasher, record in zip(handles, initial_stats, hashes, records):
            need(handle.read(1) == b"" and identity(os.fstat(handle.fileno())) == information
                 and hasher.hexdigest() == record["sha256"], "complete stable source hash")
    finally:
        for handle in handles:
            handle.close()
    check()
    need(bool((matrix[2] == 0).all()), "structural resource objective remains numerically zero")
    return matrix, dict(
        schema="terminal-common-theta-objective-contractions.v1",
        seed_checkpoint_sha256=collection["seed_sha256"], arms=list(ARMS),
        shape=[3, 48], f64le_hex=norm.hexes(matrix.reshape(-1).tolist()),
        objective_f64=[[float(value).hex() for value in row] for row in matrix.tolist()],
        complete_source_files=51, complete_source_bytes=consumed,
        blocks=blocks, final_block_words=width, contractions=144,
        additional_averaging_applied=False, source_quality_contractions=2304,
        objective_and_quality_basis_identical=True,
        protected_projection_before_scaling=True, policy_projection_before_scaling=True,
        update_free_words=535088, resource_objective_structurally_zero=True,
        exact_neural_derivative_or_exact_dot_product_claimed=False,
        new_model_VJP_codec_solver_calls=0)
