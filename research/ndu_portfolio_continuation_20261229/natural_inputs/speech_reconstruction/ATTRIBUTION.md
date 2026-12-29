# FSDD source attribution and transformations

Source: Free Spoken Digit Dataset (FSDD), contributed by the FSDD contributors and maintained in the `Jakobovski/free-spoken-digit-dataset` repository.

- Repository: https://github.com/Jakobovski/free-spoken-digit-dataset
- Fixed source commit: `26eb9aaf76e81b692f806f9140c2d2777410d7a1`
- Source license: Creative Commons Attribution-ShareAlike 4.0 International, https://creativecommons.org/licenses/by-sa/4.0/
- Exact publisher README is retained as `UPSTREAM_README.md`; this attribution does not replace its notices.

The reconstruction study deterministically selects recordings by filename hashes, holds out whole speakers, keeps at most the first 4096 original PCM samples of each selected recording, and pads shorter inputs with explicitly masked zeros. It does not resample, denoise, normalize by each utterance's peak, or concatenate recordings. Training represents original signed PCM16 values as float32 divided by 32768. Learned reconstructions are modifications of these short recordings. Source recordings, selected PCM and reconstructed WAV files remain in private study artifacts with this attribution and the source-license reference; publication of those adaptations must retain the source attribution and applicable ShareAlike terms.

Only pure spoken digits are used. No music, demographic speaker metadata or external speaker-identity model is requested or imported.
