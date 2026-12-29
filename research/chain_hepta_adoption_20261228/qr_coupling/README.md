# P340 · Mergeable square-root summaries on a pinned public classifier

Use the public DSADS inputs projected by sufficient_statistics and the fixed 11,164-byte P319 subject-removal model. Supply tools/parameter_field/mergeable_readout.py at commit 4da9b93f48fae5ded3c5ff7b4f44aa4b63fca3a5 as MERGER. This is an offline, single-process functional regression.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -IB qr_reader.py "$MERGER" ../sufficient_statistics/merge306.py ../observable_compatibility/compatibility.py "$WINDOWS" "$MODEL"
```

Each of three subjects supplies a separate QR leaf in the same F144 affine basis. Enumerate six permutations and both bracketings. Retain the orthogonal residual when evaluating the original objective.

* For synthetic observations from the known reader, the centered log probabilities identify only a centered field. To compare the exact original file, this test supplies its original cross-class coefficient means.
* For training, the centered target is one-hot minus 1/19. These values also represent centered log probabilities of softmax of the one-hot scores. No reader weights participate in this solve. The intercept prior is 1/19. Obtain feature means from the products of the intercept column of R with its other columns, then subtract the means before taking column norms. The diagonal regularizer consists of the resulting population standard deviations scaled by sqrt(0.01n), with zero intercept penalty. Add 144 algebraic rows only after merging the participants.

Report 3,420 real observations in both paths. Keep the 144 numerical constraints separate from participant contributions, credits, identities and denominators. No labels for the held evaluation panel enter this procedure. The experiment checks the reported squared loss, not a new quality or privacy claim. The numeric byte count excludes row identifiers and transport.
