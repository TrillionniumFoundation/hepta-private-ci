# Restoring the frozen qualification inputs

The archive contains eight original files byte for byte. It preserves the
manifest-bound inputs without changing the repository's spelling rules or
rewriting the original research evidence. Extract in a disposable checkout
before using the research scripts:

```sh
tar -xJf qualification/pft-anchored-head-20261210/frozen-inputs.tar.xz \
  -C qualification/pft-anchored-head-20261210/continuation
node qualification/pft-anchored-head-20261210/continuation/verify.cjs
```

The existing verifier checks the original file paths, SHA-256 digests and
fixture results. This does not rerun the full models.
