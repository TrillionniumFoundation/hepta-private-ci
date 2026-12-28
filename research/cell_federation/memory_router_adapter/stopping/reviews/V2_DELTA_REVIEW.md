# Independent delta review of stopping proof V2

The complete V2 display was compared with the previously reviewed V1. Its
displayed text was also checked against the exact raw bytes returned by the
file tool, including the file-ending newline.

V1: 18,375 bytes, SHA-256
943174db41f93dd2bb65720c2fe4e579797550b009e975d3f53010c3dffa0270.

V2: 19,282 bytes, SHA-256
1127a9075ae3b89fb1eaa6990ece3ff7e7a7176ddee193baceba573cd88812b0.

The complete delta consists of the version/review provenance paragraph and
three substantive wording changes:

* The five-coordinate cost statement now applies explicitly to the baseline
  +/-1/4 own-ready specialization. It no longer claims that a general admitted
  two-port feature row can be checked from own-ready alone.
* The strict range bound now specializes to the actual Q=2^24>40. This repairs
  the unused Q=40 endpoint without changing the specialized integer gate or
  i128 conclusion.
* The owner contract explicitly retains the exact materialized input vectors
  independently of ordinary short-history pruning, or preserves their exact
  immutable history references. It correctly marks missing old references as
  unavailable and forbids substitution of a newer snapshot.

All three changes close the review points. The main residual theorem,
simple gate 16L<=5Q, support-spread expressions, same-map/latest-committed
record requirements, source/quiescence obligations, conditional older-map
extension and OR with the existing 78/52 sufficient fallback are unchanged.

This is a read-only text/algebra review. It runs no arithmetic checker, Memory
method, Cell operator, native kernel or new trajectory. It changes none of the
57 frozen continuation sources or original failed-suite files. Implementation
and finite experimental qualification remain separate work.
