# Classifier replay and quality accounting

The two programs measure a specific public-data development trial against pinned, local inputs. Use separate, empty private directories. No network access or external consumer activation is needed by either program. NumPy is required for the local programs. The pinned C++ binary runs in a bubblewrap subprocess.

```sh
python3 -IB native_scores.py SELECT350 HANDOFF READER WINDOWS > read.json
python3 -ISBO verify.py CLOUD350 CLOUD331 models > audit.json
python3 -ISBO compare.py CLOUD354 desktop.b64 CLOUD350 > paired.json
python3 -IB cohort.py COMPLETION verify.py HANDOFF READER WINDOWS models CLOUD350 CLOUD331 EMPTY_OUTPUT_PATH
```

Use the adjacent subject_minimax/select350.py for SELECT350 and cold_handoff/handoff.py for HANDOFF. COMPLETION is scripts/ci/completion_window.py from Chain commit c9cac1a419819f69c0d7b939bd0844c1a2eaa6f7. The P331, P350 and P354 base64 receipts, controlled binary, and input projection are separate study inputs. The cohort here uses fixed P331 and P350 receipts and explicitly checks the rejected-quality case. A new study requires its own data declaration, input identities, versions and acceptance checks.

A private local copy is reopened and compared to the pinned bytes, giving D. R requires the independent native process to produce the same classification digest as the Colab run. The previously declared two-baseline quality policy covers all four folds together. A failed decision is recorded as a rejected Q for every member. The observation does not claim complete external reporting, finality, adoption or useful throughput. It finishes as soon as the records are available. The four folds are the same 9,120 exposed examples, never new blind evidence.

Input data are derived from Barshan and Altun, [UCI Daily and Sports Activities](https://doi.org/10.24432/C5C59F), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The protocol in subject_minimax documents selection, projection, fitting and limits.
