# Normal interface and exact call chain

The new grammar is added to existing hepta-compute plan and the actual adoption router:

```text
hepta-compute plan --provider colab --account ACCOUNT --accelerator cpu
  --timeout 60 --request-id TASK --source ABSOLUTE_UTF8_SOURCE
  --private-input-manifest ABSOLUTE_PRIVATE_MANIFEST
  --colab-private-inputs-v1 --artifact RELATIVE_OUTPUT ...
```

This is grammar documentation, not a submitted request. Account selection and allocation remain the normal plan/execute/inspect/collect workflow. Current ready-account evidence does not bind a runtime for this feature.

| Stage | Real entry | Required evidence |
|---|---|---|
| Declaration | base/adoption Router.plan, colab_private_plan, plan_contract | original file bytes; deterministic archive hash, process profile and helper hash in intent |
| Preparation | base Router.execute | unchanged source/manifest/account; recomputed archive; create-only context; no Kaggle input-prepare in this Colab branch |
| Scoped submit | dispatcher _parse and account main/scoped_profile | both private arguments, task-derived provision key, original account/journal/profile/session checks |
| Durable submit | Engine.submit, snapshot, Ledger.submit | account hash, full expected context, schema-2 request hash, private archive and job row |
| Run claim | Engine.run and original Ledger.claim | fixed runner/helper hashes; original single attempt and busy-state fence |
| Stage | _stage_private, SDK execute, prepare_remote | exclusive sibling namespace and full identity claim; no application process |
| Upload | OfficialSDKProvider.upload_private_archive | same authenticated Contents; absent destination; whole-byte upload and download SHA/length |
| Remote admission | original _hepta_main, stage_before_child | original scientific root claim; archive/manifest/per-file/namespace checks before Popen |
| Process setup | child_bootstrap | actual child RLIMIT/affinity/nice, Python and job/code identity saved before application source |
| Retained evidence | stage_after_child, original artifact manifest | unchanged inputs after stopped child; two reserved original receipts |
| Adapter acceptance | _refresh before ledger.reconcile | full manifest-bound receipt bytes and semantic contract |
| Final collection | finish_collection new Colab branch | original router intent, job/session/code, input and resource hashes |

Private data never uses write_bytes. Existing read_bytes, credential selection, validate_runtime_url, session-store identity and authenticated Contents are retained. The manifest cannot choose endpoint, kernel, session or credentials.

A preparation/upload exception after the durable claim remains unresolved, even if source execution may not have begun. No path unclaims or reuploads it. Existing observation/cancel/release ownership requirements remain; no new binding-reuse route is created.
