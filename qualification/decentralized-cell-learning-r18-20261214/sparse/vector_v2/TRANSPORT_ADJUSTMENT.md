# Complete frozen inputs through the existing lossless transport

The first R18 Colab plan explicitly returned COLAB_SOURCE_LIMIT_EXCEEDED before
execution. Its 429,390-byte entry exceeds the provider's 262,144-byte source
limit. The failed plan and source are retained; this is not an unknown submission.

Use the original R17 nested-ZIP encoder, decoder and wrapper with their exact
fixed source hashes. A new adapter supplies the R18 bundle/entry hashes and sizes;
it does not alter those objects. The decoder reconstructs every original ZIP
header, compressed member, array, central directory and complete entry byte,
then checks all original SHA256 identities before executing that same entry.
The original algorithms, 12 runs, random order, comparisons and timing boundaries
remain unchanged. No declared input is omitted to fit the source limit.

Build and independently run the generated entry with --transport-verify-only
before the new plan. That local check must report original_executed=false. Keep
the actual cloud transport receipt separately: it includes reconstruction cost
and full outer time, which must not be hidden when discussing complete cost.
Unchanged R17 zlib compatibility checks may still refuse a different runtime;
such a refusal is preserved instead of relaxing any original byte identity.

Use a new v2 request identity for this complete transport representation on the
same currently eligible Colab account. No old unknown Kaggle request is replayed,
and no account, permission, source-size setting or runtime configuration changes.
