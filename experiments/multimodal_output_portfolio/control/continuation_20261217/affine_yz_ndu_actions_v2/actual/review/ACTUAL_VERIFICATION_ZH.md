# 仿射 NDU V2 正常工程门实际原件验收

## 结论

run 50508622291 / job 155847677021 的完整原 archive 与原 receipt 已独立纯数据核验。固定 source 0a263443d951ba28eb2f989f0dc9767625af5423、tree 83d6357c137b7c63753484de8c49229f63d07ef3、正常 push event 81aa71dbec842a6f50cfba07221619cc55edb293；format/history base 均 85399b21ad734277bd969a55d9e6491fc4c35b84。实际 gate_passed=true，无错误字段，无需本轮源码修复。

## 实际原件及独核

- artifact 17320061566：2,235,703 B，SHA256 90c20c6a04a7c452c91a31028d6f4c65c34f0fb9eb5bc4f62d37a779ba1924c8。完整 ZIP 已正常 Git create_blob 成功返回 4b21475b9d264a409d480458a112ce8261b7b07b，与本地独算相同；本次未声称 binary blob 文本回读成功。
- 620 ZIP 成员，8,829,907 B 展开；全 CRC、无重复/越界路径/加密/特殊文件。614 manifest 成员逐 bytes/SHA256/Git 核；其外六成员精确闭合，workflow 两元数据 SHA 另核。
- 74 个真实源 pin、1,102,362 B，加两个 engineering 源共 76 admitted pins 全相同。正常 Git 在 event 的 helper/RUN/WF 又独立取回，与 archive 字节相同。
- 50 个真实命令全部 completed/exit0/group_absent；每条完整 stdout/stderr 均对原针。保原 test1200/fix600/fmt120 及2040共享命令窗口。
- JUnit 176 唯一 testcase：170 个库测试＋6 个 ndu-modality-portfolio binary 测试，176 成功、0失败、0 XML skip。nextest 完整原 stderr 同为 176 run/176 passed/0 skipped；未把未列 XML 的 skip 隐去。
- 37 必需测试逐唯一 XML leaf、原属性及对应源码定义匹配，所有原 required 保留。
- 五阶段各 74 文件均与实际测试源逐字相同，tracked/untracked/status 全空，五份 patch 均 0 B。3 路径×5 阶段的 protected_lines 原比较全真；函数完整正文与原失败门相同，没有忽略断言、删保护行或放松门。
- 数据读者3688项核，0失败，exit0；未执行 Rust/候选源码、AST、编译器、模型、H 或 CI。

## 保留范围

原 postprocessed_content_tested 字段仍 false，因为管线没有在后处理后另跑测试。本次后处理未改变任何字节，最终源码与已测试固定 source 完全一致，且 patch_requires_review=false。旧 run50501371957 的176成功但保护门失败保为历史，不改判它通过。

正常 jobs API 实际返回13条 step 记录（编号1–9、16–19），13条均成功；最大编号19不是19条实际返回记录。此精确数量写在正常原件中。

这项结论仅覆盖固定 source0a263 的 whole codex-hepta-ndu 工程门。后续真实树 fixture 新回归尚未在此 source 中，因此不能借本次176测试为新增代码验收。数学有效域、外部原件来源、生产 owner/部署范围不因工程门成功扩大。
