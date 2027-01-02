# Actual combined020 NPU qualification

Use `qualify_final_jar_r7.py` for final composed-JAR qualification. The frozen r5 source remains as historical evidence. r7 only corrects isolated output locations to the original engine/UI qualifier contract, with both calls inside the loop. The r5 output-path failures and intermediate r6 missing-engine failure remain false and retained; see QUALIFIER-R7-DERIVATION.json.

On actual JAR `e77ec93aaf71abdac6536a4a18e757cde15df49f2823152a202835a749a56731`, all four groups passed: 180 Java boundary assertions, 220 bytecode assertions plus four negative controls, 59 actual engine assertions using an explicit JNI fixture, and 38 actual UI assertions using an explicit dialog fixture. All 30 frozen NPU class deltas were checked. This is HOST qualification; synthetic fixtures and device shadow receipts do not establish NPU business execution. A fresh real NPU Notes transaction and CPU replay remain required.
