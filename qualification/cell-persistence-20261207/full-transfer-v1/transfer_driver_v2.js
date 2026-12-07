(async function runTransfer(config) {
  const manifest = load(config.manifest_store);
  let cursor = 0;
  const records = [];
  const begin = Date.now();
  function parse(result) {
    if (result.isError) throw Error(JSON.stringify(result));
    return JSON.parse(result.content.find(x => x.type === "text").text);
  }
  async function transfer(index) {
    const expected = manifest.parts[index];
    const path = manifest.remote_root + "/parts/" + String(index).padStart(6, "0") + ".part";
    const started = Date.now();
    const record = {index, path, size: expected.size, sha256: expected.sha256, status: "FAILED"};
    try {
      const local = await tools.exec_command({
        cmd: "python /workspace/scratch/ca1a004c2239/checkpoint-transfer-v1/read_bound_part.py " + config.manifest_path + " " + index,
        max_output_tokens: 200000
      });
      if (local.exit_code !== 0) throw Error("bound local read failed: " + local.output.slice(0, 300));
      const part = JSON.parse(local.output);
      if (part.sha256 !== expected.sha256 || part.size !== expected.size) throw Error("local planned part mismatch");
      let remote;
      try {
        remote = parse(await tools.mcp__codex_apps__h_binary_write({host: "rog", path, expected_version: "absent", data_base64: part.data_base64}));
        record.status = "WRITTEN_VERIFIED";
      } catch (error) {
        record.write_error = String(error);
        remote = parse(await tools.mcp__codex_apps__h_file_info({host: "rog", path}));
        record.status = "RECONCILED_VERIFIED";
      }
      if (remote.sha256 !== expected.sha256 || remote.size !== expected.size) throw Error("remote part hash/size mismatch");
      record.remote_version = remote.version;
    } catch (error) {
      record.status = "FAILED";
      record.error = String(error);
    }
    record.elapsed_ms = Date.now() - started;
    records.push(record);
    if (records.length % 16 === 0) {
      const checkpoint = {schema: "hepta.create-only-chunk-checkpoint.v1", batch_id: config.batch_id, bundle_sha256: manifest.bundle_sha256, records: records.slice()};
      await tools.apply_patch("*** Begin Patch\n*** Add File: /workspace/scratch/ca1a004c2239/checkpoint-transfer-v1/" + config.batch_id + "-checkpoint-" + records.length + ".json\n+" + JSON.stringify(checkpoint) + "\n*** End Patch");
    }
    const previous = load(config.receipts_store) || [];
    previous.push(record);
    store(config.receipts_store, previous);
    if (records.length % 4 === 0) notify({batch: config.batch_id, completed: records.length, planned: config.indices.length});
    return record;
  }
  const workers = await Promise.allSettled([0, 1].map(async () => {
    while (cursor < config.indices.length) await transfer(config.indices[cursor++]);
  }));
  const receipt = {schema: "hepta.create-only-chunk-batch.v1", bundle_sha256: manifest.bundle_sha256,
    batch_id: config.batch_id, workers: workers.map(r => ({status: r.status, error: r.status === "rejected" ? String(r.reason) : null})),
    records, elapsed_ms: Date.now() - begin};
  await tools.apply_patch("*** Begin Patch\n*** Add File: /workspace/scratch/ca1a004c2239/checkpoint-transfer-v1/" + config.batch_id + ".json\n+" + JSON.stringify(receipt) + "\n*** End Patch");
  text({batch: config.batch_id, attempted: records.length,
    verified: records.filter(r => r.status.endsWith("VERIFIED")).length,
    failed: records.filter(r => !r.status.endsWith("VERIFIED")).map(r => ({index: r.index, error: r.error})),
    elapsed_ms: receipt.elapsed_ms});
})

