"""Freeze official UCI digits inputs only. No model access or scoring."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import csv, gzip, hashlib, json, time, traceback

ROOT=Path(__file__).resolve().parent
START=time.perf_counter()
URLS={
"optdigits.tra":"https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/optdigits.tra",
"optdigits.tes":"https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/optdigits.tes",
"optdigits.names":"https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/optdigits.names",
"digits.csv.gz":"https://raw.githubusercontent.com/scikit-learn/scikit-learn/1.8.0/sklearn/datasets/data/digits.csv.gz"}
REFERENCE="09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_json(name,value):
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    with (ROOT/name).open("xb") as stream:
        stream.write(raw)
    return sha(raw)

PLAN={"schema":"hepta.digits-uci-input-integrity-plan.v1",
"created_utc":datetime.now(timezone.utc).isoformat(),"urls":URLS,
"reference_sklearn_gzip_sha256":REFERENCE,
"expected_rows":{"optdigits.tra":3823,"optdigits.tes":1797,"digits.csv.gz":1797},
"row_shape":"64 integer pixels in [0,16] plus integer label in [0,9]",
"reference_equality":"official optdigits.tes pixels and labels must equal pinned sklearn 1.8.0 data in exact original order",
"cross_source_rule":"Exclude every optdigits.tra row whose 64 pixels equal any of all 1797 reference pixels, regardless of label; retain all exclusions and cross-label conflicts",
"within_source_rule":"For repeated tra pixels with equal labels retain first original row; if any tra pixel group has conflicting labels refuse finalization",
"evaluation_pool":"All remaining rows in original optdigits.tra order, with no outcome-based selection",
"max_download_bytes_each":1048576,"download_timeout_seconds":30,
"model_files_opened":False,"predictions_computed":False,"final_scored":False,
"writer_statement_source":"UCI metadata states 30 training writers and 13 different test writers; individual writer IDs are not present in these numeric rows",
"metadata_urls":["https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits","https://scikit-learn.org/1.8/modules/generated/sklearn.datasets.load_digits.html"],
"license_attribution":"Alpaydin, E. and Kaynak, C. (1998), Optical Recognition of Handwritten Digits, UCI ML Repository, DOI 10.24432/C50P49; UCI lists CC BY 4.0",
"source_role_notice":"optdigits.tra is the dataset's original training partition, reserved solely as this experiment's new final evaluation pool"}

def fetch(name,url):
    started=time.perf_counter()
    with urlopen(Request(url,headers={"User-Agent":"Hepta-digits-input-integrity/1.0"}),timeout=30) as response:
        final=response.geturl()
        if urlparse(final).scheme!="https" or urlparse(final).hostname not in {"archive.ics.uci.edu","www.archive.ics.uci.edu","raw.githubusercontent.com"}:
            raise ValueError("unexpected download destination")
        raw=response.read(1048577)
        if len(raw)>1048576:
            raise ValueError("download too large")
        metadata={"requested_url":url,"final_url":final,"http_status":response.status,
        "content_type":response.headers.get("Content-Type"),"etag":response.headers.get("ETag"),
        "last_modified":response.headers.get("Last-Modified"),"sha256":sha(raw),"bytes":len(raw),
        "download_wall_seconds":time.perf_counter()-started}
    with (ROOT/name).open("xb") as stream:
        stream.write(raw)
    return name,raw,metadata

def parse(raw,name):
    rows=[]
    for index,tokens in enumerate(csv.reader(raw.decode("ascii").splitlines())):
        if len(tokens)!=65:
            raise ValueError(name+" column count")
        values=[Decimal(token.strip()) for token in tokens]
        if not all(v.is_finite() and v==v.to_integral_value() for v in values):
            raise ValueError(name+" noninteger")
        numbers=[int(v) for v in values]
        if not all(0<=v<=16 for v in numbers[:64]) or not 0<=numbers[64]<=9:
            raise ValueError(name+" range")
        rows.append(numbers)
    if len(rows)!=PLAN["expected_rows"][name]:
        raise ValueError(name+" row count")
    return rows

def main():
    plan_sha=write_json("SOURCE_PLAN.json",PLAN)
    outputs={}
    metadata={}
    failures=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(fetch,name,url):name for name,url in URLS.items()}
        for future in as_completed(futures):
            name=futures[future]
            try:
                _,raw,entry=future.result()
                outputs[name]=raw
                metadata[name]=entry
            except Exception as error:
                failures.append({"file":name,"error_type":type(error).__name__,"error":str(error)})
    write_json("DOWNLOADS.json",{"downloads":metadata,"failures":failures})
    if failures:
        raise ValueError("download failed; retained all outcomes")
    if sha(outputs["digits.csv.gz"])!=REFERENCE:
        raise ValueError("pinned sklearn bytes differ")
    tra=parse(outputs["optdigits.tra"],"optdigits.tra")
    tes=parse(outputs["optdigits.tes"],"optdigits.tes")
    reference=parse(gzip.decompress(outputs["digits.csv.gz"]),"digits.csv.gz")
    if tes!=reference:
        raise ValueError("official tes does not equal pinned sklearn rows")
    reference_by_pixels={}
    for index,row in enumerate(reference):
        reference_by_pixels.setdefault(bytes(row[:64]),[]).append((index,row[64]))
    tra_by_pixels={}
    for index,row in enumerate(tra):
        tra_by_pixels.setdefault(bytes(row[:64]),[]).append((index,row[64]))
    internal_conflicts=[{"pixel_sha256":sha(key),"rows":[{"index":i,"label":label} for i,label in entries]}
                        for key,entries in tra_by_pixels.items() if len({label for _,label in entries})>1]
    excluded_cross=[]
    duplicate_rows=[]
    kept=[]
    seen={}
    for index,row in enumerate(tra):
        pixels,label=bytes(row[:64]),row[64]
        if pixels in reference_by_pixels:
            matches=reference_by_pixels[pixels]
            excluded_cross.append({"tra_index":index,"tra_label":label,"pixel_sha256":sha(pixels),
            "reference_matches":[{"index":i,"label":y} for i,y in matches],
            "label_conflict":any(y!=label for _,y in matches)})
        elif pixels in seen:
            duplicate_rows.append({"dropped_tra_index":index,"kept_tra_index":seen[pixels],"pixel_sha256":sha(pixels),"label":label})
        else:
            seen[pixels]=index
            kept.append({"index":index,"label":label,"pixels":list(pixels),"content_sha256":sha(pixels),
            "source_row_sha256":sha(("hepta.digits.uci-final-row.v1|"+metadata["optdigits.tra"]["sha256"]+"|"+str(index)).encode())})
    exclusions={"cross_source_rows":excluded_cross,"within_tra_duplicates":duplicate_rows,
    "within_tra_label_conflicts":internal_conflicts,
    "cross_source_rule":PLAN["cross_source_rule"],"within_source_rule":PLAN["within_source_rule"]}
    write_json("EXCLUSIONS.json",exclusions)
    if internal_conflicts:
        raise ValueError("conflicting labels within tra; final pool not published")
    final={"schema":"hepta.digits-uci-final-rows.v1","source_sha256":metadata["optdigits.tra"]["sha256"],
    "source_role":PLAN["source_role_notice"],"rows":kept}
    final_sha=write_json("UCI_FINAL_ROWS.json",final)
    source_counts={str(label):sum(row[64]==label for row in tra) for label in range(10)}
    kept_counts={str(label):sum(row["label"]==label for row in kept) for label in range(10)}
    assert source_counts==dict(zip(map(str,range(10)),[376,389,380,389,387,376,377,387,380,382]))
    report={"schema":"hepta.digits-uci-input-integrity-report.v1","status":"completed",
    "finished_utc":datetime.now(timezone.utc).isoformat(),"source_plan_sha256":plan_sha,
    "optdigits_tra_sha256":metadata["optdigits.tra"]["sha256"],"optdigits_tes_sha256":metadata["optdigits.tes"]["sha256"],
    "optdigits_names_sha256":metadata["optdigits.names"]["sha256"],"reference_gzip_sha256":REFERENCE,
    "official_tes_equals_reference_all_pixels_and_labels_in_order":True,
    "source_tra_rows":len(tra),"source_tes_rows":len(tes),"reference_rows":len(reference),
    "source_tra_per_class":source_counts,"final_per_class":kept_counts,"final_rows":len(kept),
    "cross_source_excluded_rows":len(excluded_cross),"cross_source_label_conflicts":sum(row["label_conflict"] for row in excluded_cross),
    "within_tra_duplicate_rows_removed":len(duplicate_rows),"within_tra_label_conflicts":len(internal_conflicts),
    "final_rows_sha256":final_sha,"reference_unique_pixel_count":len(reference_by_pixels),
    "writer_disjointness_scope":"source-provided UCI partition description, not independently authenticated per-row writer identities",
    "model_files_opened":False,"predictions_computed":False,"final_scored":False,
    "wall_seconds_from_entry":time.perf_counter()-START}
    write_json("INTEGRITY_REPORT.json",report)
    readme="""# Official UCI digits input freeze

This package downloads and validates public inputs only. It loads no model and computes no predictions.

The original UCI optdigits.tra partition is reserved as the new final evaluation pool for this experiment. All 1797 optdigits.tes rows must equal the already used scikit-learn 1.8.0 arrays exactly, including labels and order. SOURCE_PLAN.json records the filtering rules before downloads: exclude any tra pixels matching any of those 1797 images regardless of label; deduplicate identical tra pixels by first source row; refuse conflicting labels.

UCI states that 30 people supplied the original training partition and 13 different people supplied the test partition. This is source-provided partition metadata; the numeric files do not contain per-row writer IDs.

Sources:
- https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits
- https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/optdigits.names
- https://scikit-learn.org/1.8/modules/generated/sklearn.datasets.load_digits.html

Attribution: Alpaydin, E. and Kaynak, C. (1998), Optical Recognition of Handwritten Digits, UCI Machine Learning Repository, DOI 10.24432/C50P49. The UCI page lists CC BY 4.0.

DOWNLOADS.json retains source URLs, HTTP metadata, byte sizes and hashes. INTEGRITY_REPORT.json contains the actual counts and equality results; EXCLUSIONS.json retains every excluded row. UCI_FINAL_ROWS.json contains the entire retained pool. The native experiment must freeze candidate selection on its existing development set before scoring this pool. If no development candidate passes, this pool must remain unscored.
"""
    with (ROOT/"README.md").open("x") as stream:
        stream.write(readme)
    files={path.name:{"bytes":path.stat().st_size,"sha256":sha(path.read_bytes())} for path in sorted(ROOT.iterdir()) if path.is_file()}
    write_json("MANIFEST.json",{"schema":"hepta.digits-uci-input-manifest.v1","files":files})
    print(json.dumps(report,sort_keys=True),flush=True)

if __name__=="__main__":
    try:
        main()
    except Exception as error:
        write_json("FAILURE.json",{"error_type":type(error).__name__,"error":str(error),"traceback":traceback.format_exc(),
        "model_files_opened":False,"predictions_computed":False})
        raise
