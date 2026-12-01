# Original Qwen failure diagnosed without replay

The original provider request remains **ERROR** and its scientific payload remains **FAILED**. The original normal artifact command correctly rejected a request that was not COMPLETE. A separately frozen, read-only ERROR diagnostic retrieved all 11 outputs; it did not resubmit the notebook, run a model, or modify the original journal.

## Exact failure phase

The worker saved Python 3.13.16, Torch 2.11.0+cu130, and Transformers 5.20.2 before downloads. The frozen scientific protocol required Transformers >=4.55.0 and <5.0.0. The exact source expression `installed package outside predeclared release API range: 5.20.2` hashes to the complete recorded exception hash. The worker therefore refused at its pre-download version admission. Hugging Face Hub 1.33.0 also lies outside its frozen range, but that later package check was never reached.

The source-bound failing branch precedes public model downloads, model/tokenizer loading, and the scientific runner. Zero such work in this original attempt is established by the source and retained records, not inferred from its short runtime. This is an environment admission failure and gives no evidence about the model edit's quality.

## Diagnostic history and evidence

The first local diagnostic used the wrong interpreter and stopped at SDK_CONTRACT before provider HTTP. Its original failure is retained separately. The reviewed v2 adds exact original-venv invocation admission; the collection algorithm and original eight prior records remain unchanged. The unique v2 invocation exited zero, completed the bounded read sequence, and retained all original files. No credential refresh occurred. Its complete private directory archive contains 76 members, including all parsed RPC observations and the original worker failure records; the original public source bundle has 22 fully checked members.

The original manifest is retained privately with its whole byte pin. `OUTPUT_INVENTORY.safe.json` is explicitly a projection, not a substituted original manifest. The public files marked `original` are exact independently read bytes. Private provider/account/host identifiers, credential values and URLs are excluded. Receipt and body CPU measurements overlap and must not be summed; interpreter startup, final write tail and full provider cost remain separately unknown.
