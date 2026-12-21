# Hard codec direction bounds v1

本包给出实际整数SSE/量化单元、F32 Hamilton单元、固定feedback的head子族的条件性方向界。核心结论不是已有光滑Jacobian足以保证候选，而是提供在何种原始字节或可信包围证据下可以计算一侧质量下界。

阅读顺序：THEORY_ZH.md → FEEDBACK_INVARIANT_DIRECTION_ZH.md → QUANTIZER_CELLS_AND_COST_ZH.md → EVIDENCE_UPDATE_ZH.md。SOURCE_MAP.json 固定实际代码与R3已有证据；SCOPE.json 保留未闭合项。

R3 full93仍未通过原H/S，quarter仍是固定选择。下一候选可以从full93提出，但其接受参照必须是ROOT保留quarter；未声明新的θF。

本包0 H/模型/VJP/Gram/LP/codec/科学接收执行，0 refs。只正常Git不可变文本封存，原producer及全部负结果不改。
