# 本批交付状态及发现分类

固定 main 为 `bbe2f802c42748a3fbc53ad04937058f0dc459d9`。本批 51 个 NDU direct src 和 5 个 bin 已逐文件完成全文覆盖：45+6、3+2 分别区分本代理与 ROOT。连同明确列出的邻接实现、CI 与约定共 94 个固定 main 文件。`COVERAGE.json` 其余目录记录仅为 metadata-only；这不是全仓所有实现已全文审毕的声明。

## 发现、已有修复、待验证

| 项目 | 最终分类 | 证据与后续边界 |
|---|---|---|
| original ZEstimate 与 whitened conversion 不应混用 | 固定 main / 研究分支整合差距；研究已有较窄消费点修复 | main 两原件 `6643f52aee0c689142323d967f976b76395c7c8b` / `274029ed1b0d86e4f3ff172e57db56b6d6d9e8a3`，研究为 `8bd0abef9adf60d42a0b03606479f965b0462aec` / `6faa47601f833b8a93227847410c22cafb70b776`。保留通用转换能力，专用 projection 拒绝基底误配。 |
| 原 23c1 admission 候选 | 撤回当前研究应用；保留未应用、未执行历史 | 不覆盖研究独有字节，不新增重复修复。其 publication 仅作为历史引用，不进入产品变更列表。 |
| 新增研究坐标回归测试 | 现有测试定义已全文读；本批未核实际执行结果 | 两项分别覆盖 Increment/Rate 的真实 regression 投影、专用 projection 拒绝 whitened 配置且通用 converter 仍有效。不能从源码推导“测试已通过”。 |
| NDU/组合生成文件没有 lib export | 不构成 orphan 证据；已找到实际 bin/path-module caller | 固定 bin 与协议、rollout→真实 evaluator 调用均已读。API 存在也不构造未观察到的跨接口 producer 边。 |
| Cell/native inference、Cell→Group、Agentd 训练/发布/预测 | 已确认真实实现和类型交接 | 不是默认启用的实测证明，也不等于完整四模态 chance law、32 conditional floor 或一般 recursive g。 |
| 完整四模态下一决定 law / 已发生费用到 prospective quote | 已读入口的契约缺口，尚需真实 producer 原始数据 | 要由对应 decoder/runtime/owner 供 payload、可见 history、条件概率/质量、费用时点、未知状态及原 clock/epoch。保持 canonical utility→neural 次序，不再添加未被消费的 shadow。 |
| Q32 标量递推、f64 条件 Z 回归、QVI、Q64 费用备份 | 各自有明确实现；跨 profile 等价未证明 | 不把它们改名为一般随机 BSDE，也不把局部 shadow 当作实验 Python Fraction 全树 floor 的替代。 |
| CI 入口/测试约定 | 工作流与正常命令定义已全文读；本批无执行 | 自动 blocking/postmerge 与 reusable/manual qualification 已分清；source-head 不覆盖未来 merge，定义不替代 JUnit/命令原件或后像。 |
| 已报告 menu-cap / projection-store 等历史项 | 本批不重复认定为新缺陷 | 不借旧 main 前像重复改研究分支；如需整合必须另对当前准确前像。 |

## 研究 HEAD 后继身份

本批原比较报告固定于研究 `757a69d99948483c7961ba90e2e941b4c2b06cfc`，不重写其历史。按 ROOT 新给出的 `9c5cf3b412524554ce30c1d3fe9543a579f7491d`，正常固定 ref 再取上述两文件，完整 size/SHA-256/独算 Git 身份共 8 项均与已审研究原件相同。原 normal 读取保存在 `CURRENT_RESEARCH_READS.json`，精简核验在 `CURRENT_RESEARCH_IDENTITY.json`。这只闭合两文件当前身份，不冒称已全文审阅两个研究提交间的全部增量。

## 发布范围

本交付只增加审阅报告、覆盖与来源账、原字比较、正常读取证据和发布清单。产品源修改为空，测试/模型/solver/AST/H/HIA 执行为空，ref 更新为空。ROOT 独占任何后续合入或正常验证。
