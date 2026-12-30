# 固定 85f 语义审计：检查点 010

固定提交 `85f378d4738b655294ff3b31647a2817ba87232c`，根树 `eee74624a5298d89daeb1000a3ded54535275ee8`。本包新增 12 件真实完整正文：prompt registry 的七件实现和 hepta-runtime 的五件实现，合计 323,467 原始字节。严格覆盖变为 205 件本轮 + 385 件完全同 path/blob 的旧全文继承 = 590 件；29,080 路径仍只有身份/未读。917 个 hepta/src 实现候选剩 537 件。上包 Cargo 补充件仍不额外加分子。完整树身份、研究/数据分类和语义账保持分开。

## 内容字节到执行的真实边界

Registry 确实存储、持久化并交付已批准的精确 prompt payload。单 payload 64KiB，整体 payload extent 32MiB、metadata 32MiB，16384 records；当前 snapshot、model/tokenizer/template/tool-schema/context/locale、生命周期、到期和 payload digest 都在交付前重新核对。FinalUse 的一次批准与 registry 的状态持久化相接。未知 rename 后目录同步结果会 poison 所有权威读写，重开后才允许恢复。旧 V1 缺失的 payload/model lineage 被明确禁用，未补造其身份。

这条路径提供的是可信内容、批准和交付边界，不是质量/成本估计器。factor relations 在纯内存 registry 中存在，但本次完整读取的 durable schema/公开 owner 没有相应关系存储/注册入口；不能把 clone 中的关系自动当成持久事实。

HeptaRuntime 的具体默认组装是两个只读 status organs，空请求返回状态，model_invocation 与 automatic_transition 等全部关闭。真实 topology apply/recover 另需 independently issued FinalUse、精确 next generation、已准入 successor host 和 migration owner 的 handoff digest。它能够搬迁已选择的候选状态，不从这里产生新权重、执行 encoder/decoder 或证明 NDU 改进。生产 Agentd 的其他 native 调用路径继续沿先前覆盖单独核对，不能由这个状态 shell 推断整个仓库没有模型执行。

## 可落实的准入/恢复问题

1. protocol::validate_factor_fields 在 8192-byte dimensions cap 之前先 clone 为 Strings 并 JSON serialize。公开 DTO 编码和 FinalUse binding 均到此函数。应在 borrowed 输入上先核严格上界，合法 canonical bytes/digest 与批准规则不变。
2. durable::register_realization_payload_final_use_v2 在内层 64KiB 限额前先 hash 任意长度 payload，且经 authority claim 和 registry clone 后才拒绝。应把原空/64KiB 条件前移，回归应检查拒绝不会消费 grant。
3. cell_split_persistence::read_journal 没有完整 journal-byte cap，使用 read_to_end。parent 的 64KiB snapshot cap 不能替代 journal cap；需要以现有合法 plan/state/message 域冻结总上限后再补 bounded read。
4. reopen_persistent 复核 envelope/plan/parent，却没有逐个用 validate_child 复核已解码 committed children 的集合、selected weights、cache generation 和 message fence。修复要保留 phase/quarantine/unknown 语义，不能把未完成状态改判为成功。

这些是全文源码观察和最小修复方向，本包没有改生产代码、测试或运行 IO。更晚 main 是否已修应另按固定 SHA 核对。所有旧失败、未知资格与未读路径保留。

## 原件

完整 12 件 source、每件语义结论、source_findings、累计 read ledger、全部剩余 hepta/src 名单、同固定 commit 的原 GET 对象和封包脚本均随包。只进行文本/长度/SHA 检查；H process、模型、数值参考、求解、编译、测试及普通 Git ref 写入全部为 0。
