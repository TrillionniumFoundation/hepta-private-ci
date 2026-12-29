# Independent root archive review

The original root verifier completed successfully as job 1a2be59c813-49c7-c84c. It independently checked all 10,923 original payloads, 10,924 ZIP members, and 126,115,315 payload bytes against original files and archived SHA256/CRC. The reviewed source snapshot count is 10,841. It performed zero compiler, test, or model replays.

verifier.py preserves the exact executed source. READBACK.json.gz preserves the full original result. ORIGINAL_JOB.zip retains the original durable request, terminal record, stdout, and stderr. These are copies of an already completed review; the verifier was not run again for this publication.

The compile result's original text records the state at its creation. After that result, this separate evidence-only publication tree ran normal just fmt for its copied documents and audit scripts. All prior published files stayed unchanged. That later publication formatting did not touch the frozen compile-source tree, and no second cargo check or old test was run.

Original READBACK.json SHA256: 31ba545e1dffdd129da1d4fd031cee8129189218c2999f6c7cc2ed1593a10ecd
