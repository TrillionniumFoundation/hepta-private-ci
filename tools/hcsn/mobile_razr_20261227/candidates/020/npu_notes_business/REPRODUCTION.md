# Reproduction scope

The Java and transformer sources in this directory are the exact reviewed 020 r4 component sources. The recorded component JAR SHA-256 is `6c3bd9f14d3bcceeded5e7d9821b534abbe960b788bf6f4882ea3727b926b312`. No device acceptance is claimed by this source publication.

The Python scripts are preserved laboratory build and qualification recipes. They bind absolute paths, source archive hashes, the retained 019 baseline JAR, compiler inputs and separately retained synthetic fixtures. They are not a standalone clean-checkout build. Reproducing the reported result requires those exact authorized inputs and the documented laboratory layout; a portable build migration must have its own qualification rather than silently changing the published scripts. SDK binaries, original phone receipts, model assets and signing material are deliberately not included here.

The component has 12 Java source files and a narrow reversible transformation of two existing MainActivity methods. It preserves the baseline classes for which complete original source is still unavailable. A source-only clean rebuild of the entire App remains an open engineering dependency.

The final composed 020 JAR, signed APK and phone workflows require independent qualification against their exact artifact hashes. `qualify_final_jar_r5.py` checks the 30 owned class deltas and reruns the affected HOST suites on a supplied final JAR; it does not itself qualify the whole inherited application or execute the NPU hardware.
