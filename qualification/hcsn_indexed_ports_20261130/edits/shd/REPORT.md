# Held-voice SHD event packets

This corrected head uses exact 25-ms bins. Original SHD float16 event times are converted to double and multiplied by 40 before flooring. A previous evaluation retained float16 while dividing by .025; the corrected procedure moved 99,457 of 16,595,101 training spikes and 113,587 of 18,631,462 official test spikes into the appropriate adjacent bin. The original frozen receipt is retained in 3b1d7f685858e49ee631db00a2056732c2642c01. correction.json quantifies all strict-held score changes.

The source is Cramer, Stradmann, Schemmel and Zenke, *The Heidelberg Spiking Data Sets for the Systematic Evaluation of Spiking Neural Networks*, IEEE TNNLS 33 (2022), 2744–2757, DOI 10.1109/TNNLS.2020.3044364, CC BY 4.0. Official archives are available at https://zenkelab.org/resources/spiking-heidelberg-datasets-shd/. The 2,112 selected real training utterances came from ten speakers. Strict evaluation used the 1,840 utterances from entirely unseen speakers 4 and 5. The other 424 official test cases share a training speaker. A separate ten-fold evaluation held out every original training speaker in turn. This is a causal encoder of binned asynchronous input spikes; it is not an event-driven implementation at arbitrary continuous resolution.

Each frozen encoder supplies 360 matched features. Hard LIF uses three binary threshold states per band; the financial channel uses five alive masses and one refractory mass per band. Thus equal readout width does not imply equal compute, sparse active state or energy. All chronological and shuffled experiments fitted their own train-only heads.

|Encoder|Ridge held speaker 4|Ridge held speaker 5|Ridge pooled new|Ridge shuffled new|Ridge auxiliary mean|OAS pooled new|
|---|---:|---:|---:|---:|---:|---:|
|Financial expected prices and mass|69.22%|61.81%|65.43%|26.68%|50.71%|69.35%|
|Same transport with moments and mass|68.00%|61.49%|64.67%|26.41%|49.96%|68.86%|
|Financial price bank without recurrent state|64.33%|66.49%|65.43%|37.17%|51.82%|73.97%|
|Hard LIF, three thresholds|53.67%|46.49%|50.00%|17.72%|33.60%|57.66%|
|Hard LIF plus membrane residue|52.56%|46.49%|49.46%|18.15%|33.95%|56.41%|
|Raw cochlear event statistics|70.33%|74.36%|72.39%|43.48%|59.07%|80.76%|

The registered superiority criterion required a 2 percentage point gain over hard LIF and raw statistics on each new speaker. Prices exceeded hard LIF by 15.56 and 15.32 points, but fell below raw by 1.11 and 12.55 points. Among the ten additional held speakers the financial-minus-hard mean was +17.11 points (subject-bootstrap 95% interval +14.16 to +19.62). Financial-minus-raw was −8.36 points (−11.62 to −5.22) and financial-minus-moments +0.75 points (+0.12 to +1.38). The two official new speakers do not establish population-level uncertainty. No frozen-arm ranking establishes how trained spiking networks compare, which is tested separately under SUPERVISED_PROTOCOL.md.
