# PEN coordinate semantics: metadata follow-up after prediction exposure

Status: **PEN Y direction remains unverified for this particular archive and
export path.** The format's usual convention supports an upward-Y inference,
but the evidence below does not certify that this dataset obeys it. No model
was run, fitted, edited, calibrated or selected in this follow-up.

This investigation took place after the UJI predictions and all eight fixed
scores were visible. It is a separate metadata investigation. It does not
change the frozen protocol, turn either direction into a preregistered primary
alignment, or replace any reported result.

## What was inspected

`HEADER_RECEIPT.json` records the two original PEN headers, all observed
directive names, decompressed-file hashes and archive membership. The archive
SHA256 is
`1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64`.
Both original splits include `dene.doc`; the six-member official archive does
not contain that file. Neither split contains a `.COORD` or `.WRITER_ID`
declaration. These are observations about the inspected files, not a claim that
the missing documentation never existed or cannot be recovered elsewhere.

The [official PEN documentation](https://archive.ics.uci.edu/dataset/81/pen-based+recognition+of+handwritten+digits)
names the WACOM PL-100V and describes coordinate ranges, resampling and
normalization. It does not independently state the Y-axis direction. Device
name, numeric range and input width therefore do not resolve this question.

The [official UJI documentation](https://archive.ics.uci.edu/dataset/160/uji+pen+characters)
explicitly states that X increases to the right and Y downwards. It also
describes its files as UNIPEN files. Thus the use of the UNIPEN format name
alone cannot establish that these two particular datasets use the same axis
directions.

## Format convention versus this dataset's declaration

The UNIPEN definition preserved in Lambert Schomaker's
[UnipenTools2023 repository](https://github.com/GrHound/UnipenTools2023/blob/cf855dd5a8509c91de17a3965a3a216f05b31560/unipen.def)
defines coordinate channels and units, horizontal reference-line positions
relative to the bottom of the bounding box, and writer identifiers. Its
[README](https://github.com/GrHound/UnipenTools2023/blob/cf855dd5a8509c91de17a3965a3a216f05b31560/README)
also exposes an explicit Y-sign inversion option in the associated tool. These
are useful semantic evidence, but neither is the missing PEN acquisition
configuration. The pinned repository commit is
`cf855dd5a8509c91de17a3965a3a216f05b31560`.

There is stronger positive evidence for the **usual format convention**:
Franke, Guyon and Schomaker's 2003 *WandaXML* technical report describes the
UNIPEN origin as the lower-left corner. The search index retrieved that passage
and the report's authorship; opening its complete
[indexed PDF](https://citeseerx.ist.psu.edu/document?doi=9d3af1909e0fb32058f7b72f46c8aafdaa2a30ae&repid=rep1&type=pdf)
failed in this session. Guyon and Schomaker were UNIPEN's initiators, as recorded
in the [1997 primary chapter](https://haralick.org/book_chapters/guyon_97.pdf).
This supports the upward-Y hypothesis and should not be omitted. It still does
not demonstrate that this PEN archive follows the convention, particularly
given UJI's explicitly different convention and PEN's missing include file.

The [official Wacom WinTab reference](https://developer-docs.wacom.com/docs/icbt/windows/wintab/wintab-reference/)
documents configurable coordinate scaling and direction through signed
extents. This establishes why a device family alone is insufficient to infer
the stored coordinates. It is **not** evidence that the 1996 PEN collection used
WinTab or any particular WinTab setting; the effective PEN driver and export
configuration were not recovered.

The old author thesis URL, the UCI `dene.doc` URL, and the journal's full-paper
download were attempted without retrieving the missing acquisition settings.
The available [authors' journal abstract](https://journals.tubitak.gov.tr/elektrik/vol9/iss1/1/)
does not resolve them. Failed retrieval is not evidence of nonexistence.

## What the fixed evaluation establishes

The following numbers are copied from the already completed, unchanged UJI
results, whose SHA256 is
`fff649bd3ae8273d7483e6aa4741427ca16cc5629fb55bd80370ea4897a9441b`.

| Frozen head | As-stored correct / 220 | Y-reflected correct / 220 |
|---|---:|---:|
| Original | 34 | 185 |
| Ridge | 36 | 197 |
| CE | 26 | 202 |
| LDA | 32 | 195 |

Both transformations produce sixteen-coordinate inputs accepted by the same
model. The original checkpoint's accuracies differ by 68.6364 percentage
points. This directly demonstrates sensitivity to coordinate semantics despite
matching dimensions. It does not, by itself, identify the scientifically
correct alignment. Both prespecified arms remain separate. Ridge improves
accuracy relative to the original in both arms; CE and LDA reverse the sign of
their accuracy change between arms. None of those comparisons justifies
choosing a coordinate convention from the scores.

## Consequence for Cell composition and HIA

A numerical merge or readout theorem assumes a common feature map, not merely
vectors of equal length. With source transforms T_s and a frozen encoder phi,
the pooled design matrix contains phi(T_s(x)). A shared dimension cannot imply
that phi(T_a(x)) and phi(T_b(x)) represent the same variable or that a common
target index means the same action. A digest commits to a declared transform;
it does not prove that the producer applied it correctly.

A reviewable interface should identify coordinate frame and units, field and
stroke order, resampling and rounding, normalization, encoder version, and the
target/action vocabulary. A deterministic transform identity plus a few
source-bound conformance examples can make these declarations executable.
For agent trajectories the analogous declarations include tokenizer, tool
schema, observation timing and action meaning. This is one concrete use for
HIA as a typed, checkable interface. Syntax or dimensional typing alone does
not resolve the semantic mismatch or demonstrate useful learned communication.

The minimum evidence that could settle the PEN direction is the original
`dene.doc`, an author-maintained acquisition/export implementation with its
actual configuration, or an unambiguous author record linking physical axis
direction through raw coordinates to the exported features. If recovered
later, it should be recorded as a new metadata resolution with its own date
and provenance. The present transfer evaluation remains an exposed historical
measurement; its primary status cannot be rewritten retrospectively.

## Attribution and unchanged evidence

PEN: E. Alpaydin and F. Alimoglu (1996),
[Pen-Based Recognition of Handwritten Digits](https://doi.org/10.24432/C5MG6K),
UCI Machine Learning Repository, CC BY 4.0.

UJI: D. Llorens, F. Prat, A. Marzal and J. Vilar (2007),
[UJI Pen Characters](https://doi.org/10.24432/C5731G),
UCI Machine Learning Repository, CC BY 4.0.

The separately packaged evidence archive is unchanged:
`RESEARCH_EVIDENCE_PACKAGE.zip`, SHA256
`79d0a5ae0e1a88274212ef6db13d732de490122b31c476b3808e14a48a374886`.
This supplement adds documentation and header inspection only.
