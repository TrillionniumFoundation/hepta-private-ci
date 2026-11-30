# Editing a shared twenty-way acoustic classifier

Unlike a separate, known-language German head, this experiment makes all English and German labels compete on every test utterance. Four English-trained encoders, two spaces, two source seeds, four German support seeds and three budgets were evaluated. The old head is fitted by ridge on English labels, with missing German columns zero. English vectors are available only to the independently separated replay check. The update functions receive the old Gram, linear target cross-product, base weights and, for projected updates, the prescribed right singular vectors, plus new labeled German support.

Write A=X_oldᵀX_old+Λ, B=X_oldᵀY_old and W0=A^{-1}B. If G is the German support matrix and λ the training-language sample balance, the direct update equals W0+A^{-1}Gᵀ(I/λ+G A^{-1}Gᵀ)^{-1}(Y_new−G W0). Its full-data oracle explicitly concatenates the original old examples and the properly weighted new ones. Across every scored split and budget, the maximum difference between sufficient-statistic update and literal replay scores was 4.51e−11. This establishes exactness for the chosen objective even when held classification is unsatisfactory.

For a constrained edit ΔW=P D, choose columns of P in the right null space of old keys. Then X_old ΔW=0. Width or the presence of nonlinear financial features does not itself guarantee room to edit. In this real task, the 361-dimensional augmented financial key (360 features and one intercept) have full augmented key rank for both English-trained models. With the exact constraint, only the zero edit is available. The 11-dimensional score-space problem also has full rank. The raw feature bank contains 45 exact null directions on average, yet its 16-shot exact edit achieves only 0.05% open German accuracy. This ports the null-space-preservation principle of Fang et al., *AlphaEdit*, ICLR 2025. It does not purport to implement or evaluate the paper's LLM layer localization and value-target production. Source: https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html

|Financial native features, 16 labels per German class|Held English, 20 candidates|Held German, 20 candidates|
|---|---:|---:|
|Original English head before editing|87.76%|0.00%|
|Combined ridge update, also Woodbury|76.39%|40.03%|
|Install new columns and freeze all ten old score columns|86.77%|14.16%|
|Exactly protect all twenty outputs on all English training keys|87.76%|0.00%|
|Protect leading directions carrying 95% of key energy|34.22%|23.31%|

The protected 95% key energy does not translate to 95% reliable classifications. It permits output motion in the remaining span. The exact new-column method retains all ten old score values, while new values can still overtake them. Native attention features yielded English/German 74.01%/43.22% for the combined ridge update. Across all registered 16-shot combinations, none met the joint criterion of an old-English loss at most two points and German open accuracy at least 50%. Conditional German-only numbers in LEXICON.md use a restricted label vocabulary; these open results quantify the cost of removing that routing information.

With 16-shot financial native inputs, old-matrix factorization is cached; the low-rank update averaged 3.9 ms and fully replayed fitting 7.4 ms. Lower-dimensional score banks can have cheaper primal updates. Input preparation, English pretraining and target feature extraction were outside this head-update latency. All held class decisions, restricted and unrestricted scores, diagnostics per speaker, support, dimensionality and timing were retained.
