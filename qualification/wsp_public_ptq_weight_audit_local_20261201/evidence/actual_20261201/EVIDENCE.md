# Public PTQ weight-only replay — completed once

The frozen local request `wsp-public-ptq-weight-only-local-4cbd-v1` completed
with original exit0, waited cleanup and full byte readback. The eight scientific
source files are unchanged from fc8a622d63f010d9a93d0d7c3d66c515b9f1bc45.
The ordinary local execution source is 2833abd746ee85fedb0506e6064891e22673d7d0.
The earlier Kaggle DRAFT remains unexecuted; it must not be used to repeat this
weight-only arithmetic.

This replays public author artifacts from
`urbste/weight-space-programming-ptq@6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8`.
It is an original stored-patch replay, not a new LLM/editor result. No dataset,
neural forward, training or private Hepta input was used.

## What actually completed

- 20,280 original weights, five layers, 2,200 convolution groups and 10 FC rows.
- Original native RTN reconstruction was byte-identical for every original array.
- One stored P2 apply: 1,364 accepted Q edits, no invalid lines.
- One complete unchanged author convolution helper, then one complete unchanged FC helper.
- Four returned endpoints and four native dequantizations, retaining all code/scale/bias words.
- 8,840 group-arm reports and 162,240 exact residual coefficients.
- All input arrays, protected scales and biases remained unchanged; P2 and DET_CONV retained FC codes.
- The saved runtime was CPython 3.12.14 / NumPy 2.3.5, CPU 0 and single-thread pool settings.
This does not claim the author's original numeric capsule or a separate hardware RN/gradual certificate.

## Mechanism observed from saved exact scalars

Below are approximate displays of the fully retained exact Fraction sums.
“Group bias” is the sum of absolute group residual sums. It is not classifier loss.

| Endpoint | Sum of absolute ideal group residual sums | Ideal total weight squared L2 | Changed groups | Changed groups satisfying all-real-h contraction |
| --- | ---: | ---: | ---: | ---: |
| RTN |409.8942771304393|148.85482964680978|0|0|
| P2 stored |150.48633632098444|160.50148110023898|1174|0|
| Deterministic conv |147.18758363186845|162.7743082043928|1284|0|
| Deterministic conv+FC |144.43501968219408|162.81100077148804|1290|0|

For every changed group in each of the three edited endpoints, absolute group
residual sum decreased while L1 and squared L2 increased relative to RTN. The
native returned-F32 diagnostics have the same comparison counts; their exact
values are separately retained. All groups that passed the all-real-h predicate
were unchanged residual vectors.

The exact predicate concerns one fixed group's linear residual on all real
inputs. Failure does not show degradation on actual reachable image features.
Passing individual groups with different proportionality constants would also
not prove preservation of cross-group cancellation or whole-network error.
This run establishes no CIFAR accuracy, global optimal rounding, generalization
or Hepta Q/NDU improvement. The author's previously reported accuracies remain
separate from this execution.

## Evidence and costs

The original science archive is 1,192,784 bytes, SHA256
a30928a5c9d3d868b1b3a02277f7427dc478cad20d23daae38aa35940247d2a2.
All 9 archive members were reopened and independently checked for CRC, size and
whole SHA, against the local originals and exported copy.

The 18,140,617-byte journal has 8,893 confirmed complete records, SHA256
93b21cb30b75a4c4526ed6dbf56218dce619b3fc0c8678dba3712889593cca6c.
Readback checked all 12 original-byte objects and 210 returned ndarray blobs as
opaque bytes, all 8 original scientific sources, all 3 inputs and all 8,840 group
records. It did not decode NPZ arrays or rerun the quantizer/residuals.

| Scope | CPU seconds | Wall seconds | Notes |
| --- | ---: | ---: | --- |
| Scientific self before RESULT write |2.019700253|2.01862782399985|Contained within the following complete hierarchy cost |
| Local launcher plus waited loader/owner/science |2.53573|2.495271330997639|Final local receipt and launcher exit unmeasured |
| Independent original byte readback |0.762949347|0.7692053680002573|No scientific reexecution |
| Saved-scalar descriptive aggregation |0.843452813|0.845495364999806|No residual recomputation or new endpoint |
| Original-package assembly/readback |0.124136532|0.12423870699421968|No source/data execution |

The nested body CPU is not added a second time. Each postprocessing final
receipt/interpreter tail is separately unmeasured. These numbers are not a
claim to have measured all preparation, network or conversational costs.

The full durable packet has 56 members and contains the original frozen capsule,
public inputs, original output archive, every external/local return receipt,
readback source/results and descriptive summary:
`Hepta_Public_PTQ_Weight_Only_Originals_20261201.zip`,
2,692,208 bytes, SHA256
fc491db3ff268187b105534f975375ad236b219a87b1f7d41c937c8096cda082.
PACKAGE_READBACK.json and LIBRARY_ACK.original.json retain the exact identities.

Future fixed five-arm CIFAR evaluation can consume the original FP32 input plus
the four saved NATIVE_DEQUANTIZED endpoint records. It need not repeat any
quantizer, stored patch, deterministic edit or dequantization. Its dataset
delivery and actual forward protocol remain separate and unexecuted.
