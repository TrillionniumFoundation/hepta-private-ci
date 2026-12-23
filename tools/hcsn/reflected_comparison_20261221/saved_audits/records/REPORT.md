# Saved comparison records audit

Complete: True; passed: True.
Checks: 21052; inconsistencies: 0.

No model forward, model finite difference, VJP/JVP or training was executed.
Direct algebra and preflight FD arithmetic are covered by their separate audit.

| Arm | Fit CE | Fit correct | Development CE | Development correct | Process wall s |
| --- | ---: | ---: | ---: | ---: | ---: |
| bp_search | 0.830401245551 | 195/256 | 0.882501383789 | 1133/1495 | 20.7838644 |
| direct_search | 0.831053066266 | 195/256 | 0.883163424429 | 1133/1495 | 22.2380843 |
| plain_bp | 0.830401245551 | 195/256 | 0.882501383789 | 1133/1495 | 6.53698847 |

Development was previously exposed. Shared search and plain BP have different query counts.

Search checkpoints are compared bitwise with their saved selected candidate arrays.
Plain updates have no separate candidate array: frozen, unchanged and linear-coordinate bits are checked,
and gain inverse encoding receives explicit numeric/ULP diagnostics across libm implementations.
Nested timing intervals are not added twice; absent external archive timing stays unknown.
