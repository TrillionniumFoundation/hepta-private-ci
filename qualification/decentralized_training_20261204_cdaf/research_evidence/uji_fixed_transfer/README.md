# Frozen PenDigits heads on an external writer cohort

One locked evaluation ran the original physical checkpoint and three previously
fitted heads on all 220 digit samples from eleven UJI writers. No UJI sample was
used to fit or select weights, preprocessing, a writer subset or a calibration.
All four candidates and both prespecified coordinate-direction arms are reported.

**The measured outcome depends strongly on coordinate semantics.** The scalar
model accepts both sixteen-coordinate inputs, yet the original checkpoint gets
34 / 220 correct with the recorded UJI Y direction and 185 / 220 after the
prespecified Y reflection. Equal vector dimensions do not establish equal
feature meaning. A Cell interface or HIA message schema needs the applicable
coordinate convention and transformation identity as well as its shape.

The official UJI documentation explicitly says Y increases downwards. The
PenDigits primary metadata inspected before prediction did not independently
certify its Y direction, so neither arm was designated a certified primary
alignment. The evaluation must not retrospectively select the higher scores or
claim that the favorable arm was a preregistered primary success.

## All fixed outcomes

These are ten-class digit results, using the literal digit character in each
`.SEGMENT` record. UJI's different 35-class task combines `0`, `o` and `O` in
its `.COMMENT` label; that label was not used as the digit target.

| Frozen head | Orientation | Correct / 220 | Accuracy | NLL | Brier |
|---|---|---:|---:|---:|---:|
| Original | As stored | 34 | 15.4545% | 5.466567 | 1.523781 |
| Ridge | As stored | 36 | 16.3636% | 2.242011 | 0.893604 |
| CE | As stored | 26 | 11.8182% | 14.406905 | 1.541609 |
| LDA | As stored | 32 | 14.5455% | 27.196861 | 1.635380 |
| Original | Y reflected | 185 | 84.0909% | 0.565095 | 0.248598 |
| Ridge | Y reflected | 197 | 89.5455% | 1.752798 | 0.756096 |
| CE | Y reflected | 202 | 91.8182% | 0.239848 | 0.121540 |
| LDA | Y reflected | 195 | 88.6364% | 0.732245 | 0.180155 |

Ridge's net accuracy improvement over the original is observed in both fixed
arms, but its NLL improvement is not: NLL deteriorates in the reflected arm.
CE and LDA improve accuracy in the reflected arm and lose accuracy in the
as-stored arm. These are conditional measurements, not evidence that a chosen
coordinate convention is correct or that analytic edits generally outperform
gradient fitting.

## Actual writer-level paired effects

Writer identity comes from the original UJI filenames, explicitly documented
by the authors. Every writer contributes twenty digits. These are dataset-local
writer identifiers, not authenticated AI-agent users or identities shared with
PenDigits.

Differences below compare each head with the original checkpoint.

| Orientation | Head | Net accuracy change | Fixes / breaks | Improving / tied / regressing writers | Median writer change | Worst writer change |
|---|---|---:|---:|---:|---:|---:|
| As stored | Ridge | +0.9091 pp | 14 / 12 | 5 / 2 / 4 | 0 pp | −5 pp |
| As stored | CE | −3.6364 pp | 5 / 13 | 2 / 3 / 6 | −5 pp | −15 pp |
| As stored | LDA | −0.9091 pp | 7 / 9 | 3 / 4 / 4 | 0 pp | −15 pp |
| Y reflected | Ridge | +5.4545 pp | 18 / 6 | 7 / 3 / 1 | +5 pp | −5 pp |
| Y reflected | CE | +7.7273 pp | 24 / 7 | 8 / 1 / 2 | +10 pp | −5 pp |
| Y reflected | LDA | +4.5455 pp | 18 / 8 | 8 / 2 / 1 | +5 pp | −5 pp |

The positive reflected-arm pooled gains do not preserve all writers or all
previously correct examples. In particular, CE improves pooled accuracy while
two writers lose a correct prediction each. It is therefore unsupported to
declare the old-task retention requirement closed by any of these results.

Each table cell below is `errors fixed / correct predictions broken` against
the original. The manifest and machine-readable results also retain paired
comparisons against the fixed CE reference.

| Writer | Ridge as stored | CE as stored | LDA as stored |
|---|---:|---:|---:|
| w01 | 3 / 2 | 2 / 1 | 1 / 0 |
| w02 | 1 / 0 | 1 / 0 | 0 / 0 |
| w03 | 0 / 1 | 0 / 2 | 0 / 1 |
| w04 | 1 / 2 | 1 / 2 | 0 / 3 |
| w05 | 1 / 0 | 0 / 3 | 1 / 1 |
| w06 | 1 / 1 | 0 / 1 | 1 / 2 |
| w07 | 1 / 2 | 1 / 1 | 0 / 2 |
| w08 | 1 / 2 | 0 / 2 | 2 / 0 |
| w09 | 2 / 0 | 0 / 0 | 0 / 0 |
| w10 | 1 / 0 | 0 / 0 | 0 / 0 |
| w11 | 2 / 2 | 0 / 1 | 2 / 0 |

| Writer | Ridge Y reflected | CE Y reflected | LDA Y reflected |
|---|---:|---:|---:|
| w01 | 1 / 0 | 4 / 2 | 1 / 0 |
| w02 | 1 / 1 | 2 / 0 | 2 / 1 |
| w03 | 1 / 1 | 1 / 2 | 1 / 1 |
| w04 | 1 / 0 | 2 / 0 | 1 / 0 |
| w05 | 0 / 1 | 0 / 0 | 0 / 1 |
| w06 | 2 / 0 | 2 / 0 | 2 / 0 |
| w07 | 2 / 0 | 2 / 0 | 2 / 1 |
| w08 | 3 / 1 | 4 / 0 | 2 / 1 |
| w09 | 3 / 0 | 3 / 0 | 2 / 0 |
| w10 | 2 / 2 | 2 / 3 | 3 / 3 |
| w11 | 2 / 0 | 2 / 0 | 2 / 0 |

## Source, protocol and execution evidence

Data attribution: D. Llorens, F. Prat, A. Marzal and J. Vilar (2007),
[UJI Pen Characters](https://doi.org/10.24432/C5731G), UCI Machine Learning
Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The [official dataset page](https://archive.ics.uci.edu/dataset/160/uji+pen+characters)
documents writer filenames, labels, coordinate convention and license.
The original archive is unchanged. Filtering literal digits and converting
their paths to the model's input representation are the transformations here.

The downloaded archive is 289,046 bytes with SHA256
`06e484103d21ead80ec7675059d3ffe66f39f51bfcb9c77a00fbbfb1c85546dc`.
All eleven writer files and both examples of each digit passed the fixed
format/count checks. Their exact hashes and source URL are in `acquisition.json`.

`PLAN.md` was frozen before archive access with SHA256
`b97fb7d821767bb598d49b3341d5b9c0a466d3aa0424ac42b5c4f408ca93ccae`.
The lock SHA256 is
`5a93408977186af1f84129321a17333fc45858575c8f965db79f29a6ff116982`.
The preprocessing block is literally reused from the successful PenDigits row
mapping, with block SHA256
`f7c45486cbcfe7fe0dd2d726f979db497f56652b1cc8c6f19115ffa6ab0aa973`.
This reuse preserves repeated points and pen stroke order. No code, candidate,
sample cohort or convention changed after UJI access.

The original checkpoint's 610 learned F32 words match the pinned exported
PenDigits `phase` model exactly. Source review traces its random initialization,
readout initialization and 64 gradient updates to the original PenDigits training
arrays. This establishes the inspected source/export path, not an exhaustive
attestation of every unrecorded historical action. The three later heads also
predate UJI acquisition. All candidates preserve the encoder prefix and produce
identical feature bits within each orientation.

The single run used 0.2775 process CPU seconds, 0.0067 child CPU seconds and
7.6696 measured wall seconds, including the official download, parsing,
eight full forwards, metrics and result writes. Network latency dominates this
measurement. Startup before the timer, final manifest writing and research are
outside the scope. There was no model training, optimizer, teacher or GPU use.

`results.json` SHA256:
`fff649bd3ae8273d7483e6aa4741427ca16cc5629fb55bd80370ea4897a9441b`.
All transformed inputs and F32 logits are retained in `outputs.npz`; row
identities remain tied to original writer filenames and segment ordinals.

This public external dataset was unused by the inspected model-fitting path
and unused for this protocol's parameter selection. It is not a secret future
set, and eleven writers do not establish population-wide noninferiority.
The prior historical PenDigits results remain historical. No adoption or
universal replacement of BP follows from this fixed-candidate transfer probe.
