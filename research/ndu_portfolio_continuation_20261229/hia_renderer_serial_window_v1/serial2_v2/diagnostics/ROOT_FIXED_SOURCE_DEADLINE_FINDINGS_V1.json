{
  "schema": "hepta.hia-evaluator.deadline-retention.source-finding.v1",
  "status": "SOURCE_FINDING_INSTALLATION_EQUIVALENCE_PENDING",
  "actual_review": "94805e84ba24686311f5484d8bf5e03c281506e2",
  "actual_failure_review": "ac10cdecb5c3efb00e3ee81e4ae61b73868eedd3",
  "actual": {
    "worker_state": "timed_out",
    "exit_code": 124,
    "client_science_elapsed_at_collection_ms": 334006,
    "client_science_remaining_ms": 205994,
    "worker_profile_timeout_seconds": 120,
    "stdout_bytes": 0,
    "stderr_bytes": 0,
    "VM_calls": null,
    "native_calls": null,
    "internal_failure_stage": null
  },
  "source_snapshot": {
    "repository": "TrillionniumFoundation/Hepta",
    "commit": "f9d9ed74298cf323c15df3371d5f89642c371c27",
    "service": {
      "path": "hepta/hia_agent_service.py",
      "git_blob": "bc5ff81a47e0b10070f3712941a15d4ff9af8d57",
      "bytes": 285420,
      "sha256": "f75dbeeb69e49f644ad47bf623f71e43e55aeb0254c878b701b33a801b195fe0"
    },
    "runner": {
      "path": "hepta/hia_agent_runner.py",
      "git_blob": "20d6e54eb9ea582db31fbc13aea95f14abddf85b",
      "bytes": 23893,
      "sha256": "e640a8dfa0d07239449985a99fe4f5715477d726b1d8634d8241876fe6097aa7"
    },
    "contract": {
      "path": "hepta/hia_agent_contract.py",
      "git_blob": "132f70fbf562dc675eeb86f897b1a60c434b5be4",
      "bytes": 35778,
      "sha256": "978350836097d7d99a985433f0a25ff6b0ba3e88c9758c4da88452f858f2352c"
    }
  },
  "provider_basis": {
    "repository": "TrillionniumFoundation/hepta-runtime",
    "git_blob": "4d486fe087cfb84c0d8bee3d7d078cf809044161",
    "bytes": 106143,
    "sha256": "959a4c8e9d3f5b646e1e87f82d1f98c8781237774955d6e11007a1801ab424ae"
  },
  "read_scope": [
    "Complete service _hia_evaluate and relevant identity entry",
    "Runner parent deadline, reference entry and complete child request branch",
    "Provider timeout field and ProcessStartParams construction",
    "Contract installed source inventory and worker aggregate digest construction",
    "Actual retained Core dr_round function"
  ],
  "findings": [
    "Provider uses profile.timeout_seconds for the outer worker",
    "Service reference batches use remaining context time; native batches have a separate shared owner budget",
    "A context remainder does not establish equal remaining outer-worker lifetime",
    "Measurement, full cost ledger and evaluation receipt are written after the reference/native stages",
    "Reference child keeps case observations in memory and writes its complete stdout JSON only after the loop",
    "Hard interruption before those writes can leave actual case counts unobservable",
    "Retained dr_round uses highbit/guard/sticky logic; Python oracle search counts do not identify HIA runtime cost"
  ],
  "necessary_next_changes": [
    "Bind actual installed service/runner/contract bytes through the exact installation inventory before attributing the old failure to these Git files",
    "Use the minimum of applicable remaining deadlines with a declared parent finalization allowance and verified clock domains",
    "Retain bounded ordered attempt/return evidence for stages and cases, including accounting for write/sync costs",
    "Recover only persisted original prefixes after hard interruption; keep unknown counts unknown",
    "Validate deadline handoff and interruption retention under a new source identity before one bounded actual evaluation"
  ],
  "qualifications": [
    "Installed worker SHA is an aggregate inventory identity, not any single source file hash",
    "This is a structural source finding, not a proven explanation of the original internal timed-out stage",
    "returned_before_science_deadline=false is not evidence of a late successful return",
    "No profile limit increased, no original 540/900-second window reset, no automatic scientific retry authorized",
    "Nine contract-declared artifacts are complete; diagnostics' indirect source_map reference is outside that collector"
  ],
  "execution_counts": {
    "AST": 0,
    "imports": 0,
    "scientific": 0,
    "model": 0,
    "VM": 0,
    "native": 0,
    "provider": 0,
    "Git_ref_writes": 0
  }
}
