# HIA Q24 head：原训练候选的真实原生数值执行

本轮已用固定 Hepta B3 编译器构建新的 HIA head 内核，并在 ROG 的 Linux x86_64 上执行。**28 次真实 native 调用全部通过：4 次读取 A5a 实际源/候选的配对样本，24 次检查边界和拒绝行为。** 其中 8 次拒绝调用保持输出原字节不变。两个样本上的源和候选 action/value/uncertainty/abstain 与真实 Rust 结果逐项一致。

这项交付验证数值实现和来源交接。实际候选在这两个样本上的误差更大，结果仍完整保留；生产采用数为 0。

## 1. 实现与范围

入口 `f0` 使用 Linux x86_64 六参数 ABI，处理有界 HEPTACH1 head。输入宽度为 1–64，动作数为 1–16；每行先完整累加 Q48 点积，再一次向零截断到 Q24。源参数、偏置与特征不进行 Q12 转换，也不逐乘积舍入。

在每个有符号 Q24 输入属于闭区间 `[-8Q, 8Q]`、`Q=2^24` 时，累加的绝对值不超过

\[
2^{51}+64\cdot 2^{54}=2^{51}+2^{60}<2^{63}.
\]

因此该有界域中的 i64 累加能与 Rust 的较宽整数参考精确对齐。输出还要通过有符号范围和非负 uncertainty 检查。第一遍验证所有行，第二遍才写输出；拒绝路径不会留下半份输出。详细输入布局、错误码和推导见 [CONTRACT_ZH.md](CONTRACT_ZH.md)，独立复核见 [REVIEW_ZH.md](REVIEW_ZH.md)。这不是不受输入范围约束的任意维矩阵内核。

## 2. 实际执行身份

| 项目 | 固定结果 |
| --- | --- |
| Hepta 编译器 revision | `ef784f65c50bcc3c72ffffbb715caadcf0f96b44` |
| B3 image SHA256 | `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a` |
| 生成 HIA 源 SHA256 | `e65d4d387cb7df803a1121c4252c4eb339ec34c32504457211842b592c3a9a29` |
| 新共享库 SHA256 | `c8635ebdb6339ee380c46cce1d9aaabe6cb3391d7a8f17ea5f25135168f9c730` |
| 共享库大小 | 25,384 bytes |
| 对象代码 | 12,378 text bytes，导出 `f0`，无外部重定位，非执行栈标记 |
| 真实执行 job | `1a297606149-d253-2ae3`，host `rog` |
| 新 HIA native 调用 | 28；原 A5a 输入 4，边界 24 |
| 实际源 SSE Q48 | 719355482472448 |
| 实际候选 SSE Q48 | 768833505722368 |
| 生产 activation / adoption | 0 / 0 |

原始摘要可直接阅读：[BUILD_RESULT.json](execution_v1/BUILD_RESULT.json)、[QUALIFICATION_RESULT.json](execution_v1/QUALIFICATION_RESULT.json)。源与候选之间确实有数值差异，不能用“解析计算正确”推导“候选更好”。本轮没有性能比较或加速比结论。

## 3. 完整证据与重放

[HEPTA_Q24_NATIVE_HEAD_EVIDENCE.tar.xz](HEPTA_Q24_NATIVE_HEAD_EVIDENCE.tar.xz) 保留 39 个原文件及逐文件 manifest，包含源码快照、原构建输入、对象/库、完整原生 trace、stdout/stderr 和结果。归档大小 50,384 bytes，SHA256：

`32e9a2b1c1e2032f6651e2e2f4552d841167f490965f594e87ea81eedf737e4c`

对应 A5a 的原始训练、candidate、native head 和评价输入在相邻的 [A5A_TEST_EVIDENCE.tar.xz](../handoff_validation/A5A_TEST_EVIDENCE.tar.xz) 的 `round4/retained/handoff-candidate/`。A5a 重建和执行入口见 [交接验证说明](../handoff_validation/README_ZH.md)。

若仅复核本轮记录，可以检查归档 manifest、构建摘要与全部 native trace，无需重新训练。若要在兼容的 Linux x86_64 上重新执行，先将两份归档解到两个新的目录，再调用归档中的验证源：

```bash
python NATIVE_EXTRACT/build_v1/source_snapshot/verify_native.py \
  --build NATIVE_EXTRACT/build_v1 \
  --a5a-case A5A_EXTRACT/round4/retained/handoff-candidate \
  --output NEW_VERIFICATION_DIRECTORY
```

路径大写部分是需要替换的本地路径，输出目录必须尚不存在。重新构建还需要固定 compiler-root、B3 image 和 recovery receipt；`build.py --help` 列出四项显式参数。归档不重复提交 B3 编译器大文件。

## 4. 构建后的一处文档修正

原构建合同把闭区间 `[-2^27, 2^27]` 所需 signed 位宽写成 28 位；正确值为 **29 位**。本轮已修正文档。修正前合同 SHA256 为 `d12e307d3621edf4dacd3c12d041713ef764befceb01bb8b9a251dac534b873a`，当前为 `8e6bb0b3edbb77c7b653b17a3fccb8a7be9de2e4e7f7eda6fd55137a0441284a`。

HIA 源、生成器、参考、构建器和验证器没有因该修正改变。历史 BUILD_RESULT 仍绑定归档内的原合同，不回填旧摘要；重放历史构建时使用 `source_snapshot`，新构建记录当前文档身份。

## 5. 与后续发布和学习的关系

该 head 可数值执行不意味着可直接进入 Agentd。A5b 另外要求训练前已绑定的非负身份 encoder、5–64 维 source 与有序 action IDs；原 A5a 二维案例会被明确拒绝，不能补零后改称兼容。发布证据见 [temporal_publication](../temporal_publication/README_ZH.md)。独立任务质量、保持能力、成本比较、选择、激活以及真实任务采用仍是后续条件。
