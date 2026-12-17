# HIA manifest observation and retained original job

The read-only manifest request returned HIA_OBSERVATION_UNAVAILABLE and referred to retained operation `hia_288457d6c23f4c0e6679a7d67014a8f92c05fc3a62a0d8a5eef20c8862ab75c4`, host x230, original job `1a1be0a6eb4-138b0-7f7`. The normal status read of that exact job reported terminal state failed, exit127, timed_out=false and terminal_publication_confirmed=true. Its configured historical Python executable was absent. The returned terminal timestamp is retained verbatim rather than relabelled as a fresh execution.

This did not produce a new HIA language/backend manifest. The previous integer/bool profile remains evidence about its observed version only; it cannot establish the capabilities of all newer HIA versions. No compiler, verifier, evaluator, native measurement or model was rerun, and no installed configuration or permissions were changed.
