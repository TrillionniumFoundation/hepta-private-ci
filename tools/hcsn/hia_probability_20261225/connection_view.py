"""Project a retained connection observation to non-routing public facts."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def derive(raw_bytes,transform_sha256):
    raw=json.loads(raw_bytes)
    response=raw["current_discovery"]["result"]
    result=response["result"]
    return dict(
        schema="hepta.hcsn.hia-probability.connection-public-view.v1",
        original_raw_sha256=sha(raw_bytes),
        public_view_transform_sha256=transform_sha256,
        public_view_note="Task-owned projection of prior read-only discovery and execution status; no new issuer receipt.",
        status=raw["status"],
        historical_cached_observations=[
            dict(resource_type="historical_discovery_job",exit_code=o["exit_code"])
            for o in raw["historical_cached_failed_jobs"]],
        current_discovery=dict(
            resource_type="read-only HIA discovery manifest",
            status=response["status"],contract_version=response["contract_version"],
            catalog_sha256=result["catalog_sha256"],
            artifact_profiles=result["artifact_profiles"],
            backend_profiles=result["backend_profiles"],
            language_catalogs=result["language_catalogs"],
            manifest_sha256=result["manifest"]["sha256"]),
        native_observation=dict(
            resource_type="prior local native qualification",
            status=raw["actual_native_job"]["status"],
            exit_code=raw["actual_native_job"]["exit_code"]),
        runtime_changed=raw["runtime_changed"],
        permissions_changed=raw["permissions_changed"],
        interpretation="Historical cached failure does not establish present unavailability. Fresh read-only discovery and actual VM/native qualification passed.",
    )


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--raw",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    result=derive(args.raw.read_bytes(),sha(Path(__file__).read_bytes()))
    with args.out.open("x") as f:
        json.dump(result,f,indent=2,sort_keys=True);f.write("\n")
    print(json.dumps(dict(public_sha256=sha(args.out.read_bytes()),
                         original_raw_sha256=result["original_raw_sha256"])))


if __name__=="__main__":
    main()
