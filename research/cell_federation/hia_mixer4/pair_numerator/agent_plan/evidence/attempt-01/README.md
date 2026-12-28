# Register allocation attempt 01: independent refusal

The candidate preregistered in cab55cee065f2f697d1dc232aa87a2002d2490db passed
Core, explicit-plan and encoding checks. Independent final-ELF refinement was
unsupported: E_HIA_SAFE_CORE_ELF: function ranges do not exactly partition text.
The candidate was not evaluated, executed or adopted.

Actual ELF 0aeafb3393b055233c93e72671d1363a171d6846a46a6cafa3a381d10c353a93
has 420 text bytes: internal function [0,321), wrapper [336,420), and fifteen
unowned 0x90 alignment bytes in [321,336). The declared alignment was 16.
Frame storage 208 -> 128 and text 475 -> 420 are emitted size observations;
whole image size stayed 13728 bytes. No timing benefit is established.
The baseline independent check in the same context passed.

The gzip contains exact raw build/proof text, image/object bytes, inputs and
tool responses. Uncompressed SHA256:
fc2ff0e9d5addaf68f1ba180397eba87621d31f5ced3c4f83548b414b5ce9573.
Seven complete exported artifacts were decoded and individually SHA256-checked.
ELF_PARTITION.json records a static section/symbol read, without loading the image.
Earlier failed work and unknown external reasoning costs remain part of any
later discussion of total benefit. The separate ../../attempt_02 protocol
changes only the supported declared alignment to 1 and keeps every proof gate.
