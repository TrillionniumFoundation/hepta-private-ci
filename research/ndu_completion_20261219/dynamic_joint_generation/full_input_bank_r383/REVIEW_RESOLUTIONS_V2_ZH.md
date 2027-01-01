# 输入 bank V2：两项失败证据接口窄修

状态 SOURCE_ONLY_UNRUN。保留最终 V1 52 件包 5b87a8e247b79954509a592455fda64b2e3782a1（411037 B / 22ebb2709563744e1ba33feb377126ddcde9e10f4ecd0d38d88c8810129a764c）。本包不改普通 Git ref；没有 AST、Python import、资格运行、模型、Torch、风险、H、isqrt、provider 或原 normal-plan 恢复观察。

## Q1：caller 持有真实输出前缀

storage_qualification_cases.py 的唯一 API 后继为 run_storage_cases(journal, retained)，两个参数须是新鲜空容器。十份固定 factory fixture 在首次 factory 前进入 retained.fixtures；fixture bytes 始终标为输入，不当成实际输出。每次 factory/token 的尝试记录先对 caller 可见；返回后依次写返回状态、返回计数和实际 payload_le/words_le，再做 descriptor/断言。若保存动作本身失败，RETURNED_CAPTURE_INCOMPLETE 或 STARTED_OUTCOME_UNKNOWN 是明确缺口，不推断输出未产生。

四正常、八拒绝、原 factory/token 调用菜单及算法不变。成功调用数仍为 factory 10 started / 4 returned、token 157 started / 156 returned。B10 只尝试越界 token；B11 只尝试 frozen 字段赋值。拒绝状态及实际异常进入 caller 记录，整个函数失败时原异常继续 raise；追加记账异常不取代首错。成功返回只引用同一个 retained 字典，不复制并伪造另一份实际原字。物理入口需只序列化一份 retained，另列 scalar result，避免同一 raw tree 双计。

成功菜单有十份 fixture 共 195192 B、四份实际 bank 共 104704 B、156 份实际 token 共 39936 B；合计 339832 B，hex 679664 个 ASCII 字节。170 个二进制字段包括 10 fixture + 4 bank + 156 token。fixture 中 NaN 按原 binary64 bytes 保留，不以非标准 JSON 数字输出。新的物理 owner 另定 JSON 装帧和错误上限；这些数字不是已执行输出大小。

## Q2：历史工作只按接受时合同计费

context_input_bank.py 仅 report() 变化。初始化 _contract_json 原字解析出历史 kind、parent_generation、checkpoint、完整 registry/config SHA、read_budget、tariff、prepaid fee/invoice；完成工作按这些原价格计算。accepted_contract 与其 SHA 全部返回。当前公共字段仅通过 observed_current_contract 另列，观察失败（例如 tariff=None）保留错误，不把新字段用于重计旧工作。

_run 的合同变化拒绝、原模型/decoder/body/预算/提交逻辑一字未变。当前观察的失败消息有界且独立；这里只保护合作异常后的报告，不承诺任意 Python 反射/内存耗尽安全。generation/cursor/已提交 bank 等仍是实际状态观察，不回写旧状态。未完成/失败只报 known subtotal，未量化工作不当作零；多 stream 预付份额仍须按共同 invoice 只付一次或预分。

Q2 是独立 Torch stream 源码修正，不进入纯标准库 bank12 的四 Python runtime，也不据 bank12 成绩宣布 Q2 的 Torch 路径已运行。

## 审阅依据与当前范围

已全文阅读 peer 最终 V1 主文 6157bb2436a90179f2f95f4d9d2e6d395086a55f（13077 B / 3caecc12e99e0d215b607f4362e6ec650b5df5bae8e7be4939b0dbb648c482dd），完整包 a3e0a973727bd5bc5797cafc172d1f77e5f8daa5。其 Q1/Q2 原发现、其余 source-only 接合范围一并保留。本 V2 待独立源码复核；完整输入可读取、模型重构、质量/成本/NDU 和实际 Torch资格是不同门。原 normal-plan UNKNOWN 不变。
