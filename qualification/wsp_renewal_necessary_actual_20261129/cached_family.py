"""Original cached worlds for the necessary-certificate audit; no neural fallback."""
import io
import numpy as np
from cell_data import source_manifest
from cell_io import bound, array_hash
from minimum_hit import count


def load_family(fit, data, score_path, score_pin, target_sha, original, bank,
                modules, work, budget):
    count(work,budget,"gen_input_reader_calls_attempted")
    base,items=modules["study_io"].gen_items(original,data/"inputs",fit)
    count(work,budget,"gen_input_reader_calls_completed")
    parent=modules["data_contract"].head(base)
    if parent.shape!=(4,49) or parent.dtype!=np.dtype("<f8") or not np.isfinite(parent).all() or len(items)!=32:
        raise ValueError("original complete F64 parent family")
    spec=original["fits"][str(fit)]
    source=source_manifest(spec,bank["parents"][str(fit)])
    count(work,budget,"score_archive_reads_attempted")
    raw=bound(score_path,score_pin["sha256"])
    count(work,budget,"score_archive_bytes_read",len(raw))
    if len(raw)!=score_pin["bytes"]:raise ValueError("original complete score archive size")
    count(work,budget,"score_archive_pins_verified")
    count(work,budget,"target_archive_reads_attempted")
    target_raw=bound(data/"envelope"/str(fit)/"ENVELOPE_ACTIONS.npz",target_sha)
    count(work,budget,"target_archive_bytes_read",len(target_raw))
    worlds=[]
    with np.load(io.BytesIO(raw),allow_pickle=False) as scores, np.load(
            io.BytesIO(target_raw),allow_pickle=False) as targets:
        required={str(row["world_index"])+"/"+kind for row in spec["graphs"]
            for kind in ("terminal_winners","fixed_b_actions","all_actions")}
        if set(targets.files)!=required:raise ValueError("complete original envelope keys")
        for item in items:
            index,graph,h=item["world_index"],item["graph"],item["H"]
            count(work,budget,"cached_worlds_attempted")
            if (item["graph_pin"]["sha256"]!=source[index]["graph_sha256"]
                    or h.shape!=(len(graph["states"]),49) or not np.isfinite(h).all()
                    or np.any(np.abs(h)>1) or not np.array_equal(h[:,48],np.ones(len(h)))):
                raise ValueError("original graph/H49 profile")
            row=scores[str(index)+"/original_belief"]
            if (row.dtype!=np.dtype("<f8") or row.shape!=(len(h),6) or not np.isfinite(row).all()
                    or array_hash(row)!=source[index]["scores_sha256"]["original_belief"]):
                raise ValueError("original complete six-score bytes; no forward fallback")
            target=targets[str(index)+"/fixed_b_actions"]
            if target.dtype!=np.dtype("int8") or target.shape!=(len(h),):
                raise ValueError("original fixed target words")
            worlds.append(dict(world_index=int(index),graph=graph,hidden=h.tolist(),
                terminal_scores=row[:,[0,4,5]].tolist(),target=target.tolist()))
            count(work,budget,"cached_six_score_arrays_verified")
            count(work,budget,"cached_six_score_rows_verified",len(h))
            count(work,budget,"cached_worlds_completed")
    return parent,worlds
