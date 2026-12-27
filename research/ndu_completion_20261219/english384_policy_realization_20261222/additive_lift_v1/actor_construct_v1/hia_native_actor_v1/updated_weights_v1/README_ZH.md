# 更新权重复用原 HIA actor 的实际结果

原始代码生成产物保持为 ACTOR.so（30,152 字节，SHA256 5f8e536ab3fdf602b8f7c141afe44461e6702140ffe6cba2c5799cb73d545124）。本次只装入已接受的保策略一步更新权重；未重新发射、编译或链接。

## 实际闭合

- 新参数共有 3,204 个 signed i64 words，其中 2,491 个相对基线变化。240 行输入和全部 legal mask 的打包字节保持一致。
- 原 HIA ELF 实际加载一次，240 次调用与返回全部 status 0；输入、参数和输出 guards 均保持。
- 原 Reader 实际完成 1,920 次 HEAD 调用。全部 960 个分数、960 个左右投影对和 240 个动作选择，与本次新原始 READOUT 一致。
- 最小合法动作分差为 2,074 Q24 ticks，clip 0。基线分差是 4,093；此项不报告为分差改善。
- Root 对源码与输入作 4,708 次独立检查；对实际 H 记录、字节、运行身份和数值作 201,693 次检查，重新计算 768,000 个 BigInt affine products。Root 未追加 target、Reader 或训练调用。

## 完整原件

SOURCE_BUNDLE_ENVELOPE.json 无损包含原始 source blob 446793e6eaa198469b07c2f229fb2a333f6accac 的完整原文，4,445,715 字节，SHA256 c8d942ac86565cb5ca2af89643310e00e582b44d0328515505be591b5a62d5cc。121 成员全部逐 pin 复核。96 个执行源码中 92 个完全继承，4 文件发生已双向重建的 22 hunks（+178/-88）。

ACTUAL_TRANSPORT.json 和四个 UTF8 分片无损保存原始 actual blob 5a970f4c5f4b8d5c63364a551a4f81f0499bf69e 的完整原文，7,386,902 字节，SHA256 72b0593773c6facea56c642502c4c8b67a1b23fdc8a3b2a58dab64fb964fd263。86 成员包含 32 个原始输出和四阶段 H 的完整请求、状态、分页与双流。

原记录里的 root_final_acceptance:null 是当时状态，保持不改写。独立最终接受由 ROOT_ACTUAL_ACCEPTANCE.json 给出。ROOT_SOURCE_REVIEW.js 与 ROOT_ACTUAL_REVIEW.js 不执行科学目标；ARCHIVE_HELPERS.js 提供字节和无精度损失的 JSON 读取。

## 本次结果的作用

这关闭已登记 240 行上“保策略新参数能否在既有 HIA actor 中正确执行”的数值接续。真实 owner 生命周期接线是后续独立实际运行。此结果未计作新的 NDU 提升、自然多模态生成完成、全 HIA 后端 refinement 证明、生产采纳或速度优势。

原受控训练和原 owner 的 NDU/风险结果继续使用各自原件。输出分数仍为排序 logits，不变成校准的 NDU 值。所有代价与时钟口径保持原 profile，后续实际 native 调用数与既有逻辑预算分别报告。
