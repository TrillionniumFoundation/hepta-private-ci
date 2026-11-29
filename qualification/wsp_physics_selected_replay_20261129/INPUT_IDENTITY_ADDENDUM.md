# Actual public input identities

The original two-file readback completed with two HTTP 200 responses. The 2,825-byte README and 82,583-byte SHA256SUMS each matched the MD5 advertised by the previously authenticated Zenodo record. MANIFEST_RESULT.json preserves the original result bytes, including the 43 relevant member hashes; MANIFEST_RECOVERY.json preserves the preceding HTTP 406 failure and the bounded content-negotiation amendment.

The author advertises the complete small checkpoint as **34,605,223 bytes**, SHA256 `7e8331b0953303502fcc64461e8e2332a7582184c8e3592db2e27d752612b1bc`, at https://portal.nersc.gov/cfs/m4567/checkpoints/best_model_pretrain_s.pt. These are authenticated metadata, not a completed checkpoint download. The earlier 3.3-million-parameter estimate was not a file-size measurement.

The selected run2 edit hash independently agrees between the author's run.json and SHA256SUMS. No patch, model, or jet-array bytes have been downloaded. Original complete jet_sets.zip and edits_agents.zip remain respectively 2,820,861,830 and 7,859,276,428 advertised bytes. Their complete-file identities and the member identities remain distinct.

## Resource scope

The old Renewal study's 32 MiB file constraint must remain unchanged. It is not evidence that every official Colab job or every future scientific protocol has that limit. This independent public-paper replay needs a separately reviewed official profile supporting the actual complete input objects, their working arrays, and the prescribed computation. No original file may be split, recoded, or silently reduced to evade a platform or tool limit. No allocation or new model execution is authorized by this metadata receipt alone.

The pre-existing two replay questions are unchanged: complete original classification and generator gates, versus a bounded fixed-row mechanism check. The latter cannot claim generator AUC retention, the original full gates, or a Hepta capability gain. No new patch selection, SAE training, or agent rediscovery was performed.

## Attribution and limits

Sources: the author repository at commit 197604775ca7bc7b2474cf38025679bc38486c8d and [Zenodo record 24377675](https://zenodo.org/records/24377675), [README.md](https://zenodo.org/api/records/24377675/files/README.md/content), and [SHA256SUMS](https://zenodo.org/api/records/24377675/files/SHA256SUMS/content). Record metadata declares CC BY 4.0, while the author README retains the qualification “TO CONFIRM”. Preserve that distinction; neither statement establishes a repository-wide source-code or pretrained-checkpoint license.
