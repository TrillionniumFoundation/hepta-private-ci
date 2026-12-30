# DAVIS RGB prediction subset attribution

Source: the publisher's DAVIS data-only archive linked by https://davischallenge.org/davis2016/code.html, served at https://cgl.ethz.ch/Downloads/Data/Davis/DAVIS-data.zip. The immutable object observed for this experiment is 1,958,016,855 bytes with ETag `"74b4f757-585a1da143ce4"`; only exact selected member ranges were fetched.

Credit: Federico Perazzi, Jordi Pont-Tuset, Brian McWilliams, Luc Van Gool, Markus Gross and Alexander Sorkine-Hornung, *A Benchmark Dataset and Evaluation Methodology for Video Object Segmentation*, CVPR 2016. The package README is retained unchanged as UPSTREAM_README.md, SHA256 `a99c97a7c801aae2722f18d503baaffaa073c4161138bccbc8d76429f9c0f0a7`.

The package Terms of Use and publisher dataset metadata specify CC BY-NC 4.0: https://creativecommons.org/licenses/by-nc/4.0/. The README's Credits also says Attribution 4.0; this experiment records the discrepancy and makes no commercial-use authorization claim. All eight explicitly listed third-party YouTube source exceptions are excluded before selection. No YouTube video, audio, preview movie or segmentation annotation is fetched or used.

Selected captures: train dance-jump, mallard-water, stroller, horsejump-low; validation boat, hockey; test camel, goat. Each uses original frame indices 00000 through 00023. Selection uses filename/capture metadata before pixel decoding and is capture-disjoint. Frame index spacing is preserved; no physical frame rate is assumed.

Changes: complete JPEG decoding, RGB conversion and bilinear resize to 32 by 32 pixels; no augmentation, interpolation between different frames, synthetic replacement or orientation rewrite. Four consecutive real frames condition four future frames. This is an experimental derived research subset, not the publisher's segmentation benchmark protocol. Original media, resized tensors, learned weights and predicted raw outputs remain in private task storage; only code, attribution, metadata and numerical aggregate evidence are published.
