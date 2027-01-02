# Gaussian / prior 固定 helper 的 RNE 证明

完整推导见 `RNE_HELPER_PROOF_R0_ZH.md`；机器可读范围见 `PROOF_SCOPE_R0.json`。本次没有执行候选、parser、compiler、VM、native、参考模型或新数学控制。

证明绑定原 Gaussian `4c21386b…`、prior `44e83c6b…` 和官方 `dc7c2d…` 整数语义。十二个 helper 完整函数体逐字相同。正加、正乘、实际补数和正正规除法的 RNE 由 sticky、余数和指数不变量证明；最小正规半格和二次幂进位单列。实际调用域的最小精确结果至少 `2^-998`，足以使用 `u=2^-53` 的相对误差模型。

后续结果包括固定字 metadata 相对 raw-lift 的严格 `<2^-48` 局部界、固定树 `γ12` 界，以及保留实际共同 normalizer 的 projective 分解。原精确保存的 `h+hn` 与其 RN 值1保持区分。

`check_static_sources_r0.py` 只核原文件身份、函数完整字节和源码锚点；实际128项通过。它不验证数学结论、不执行浮点算法，也不构成官方执行资格。原九件输入的完整路径及 Git/长度/SHA 在 `SOURCE_INPUTS_R0.json`；完整 Library 包保存这些原文。复核脚本要求这些相对路径按原字节恢复后运行，且结果文件必须不存在。

若现有浮点定理以这些固定 helper 正确和正常数范围为条件，可以用本证明替换该局部条件；编译器精化、内存/借用/分配、真实历史与 owner 权限仍须分别成立。尤其不能仅凭“除法返回正常数”套用 u 界：本文保留最小正规 half-tie 的反例及实际调用域排除理由。
