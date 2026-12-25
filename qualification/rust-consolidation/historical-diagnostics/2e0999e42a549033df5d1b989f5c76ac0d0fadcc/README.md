# Historical native workflow source

Source commit: 2e0999e42a549033df5d1b989f5c76ac0d0fadcc
Source branch: fix/hepta-sandbox-host-python3123-metadata-20261028-80ce9e5

The original change preserves exact Python 3.12.3 on its two historical Ubuntu images and saves source metadata even after a failed preflight.

The original read-only workflow observes a bounded distribution sandbox capability; its recorded scope explicitly establishes no current native Rust or product qualification.

MANIFEST.json binds the exact original Git object, bytes and unique source history. The stored workflow is inactive historical source; current native execution and qualification require their own actual results.
