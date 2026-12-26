# 已完成：严格负价值与 UNKNOWN 触发同 owner 逆向恢复

唯一冻结 V3 请求已实际通过。desktop job `1a29791559e-d253-2d1c`，request digest `e3b800b7b2ead1410fb82647aafd6805f877b2f36aba79dd8056b0f0faf0d6e2`，原外层终态 succeeded/exit0，stdout661B、stderr0、完整 EOF、无 timeout 或自动重试。

本次执行的是实际 V5 test ELF（214954256B，SHA `ded84345c6a67b979cf9ac4ea3e0aea6c06c3b3d047228d3e86f664038362955`）。新五次 HIA patch 已完成：3次 forward、2次 inverse。完整journal独立枚举为6个 native.intent、5个 native.returned；唯一未返回intent是预先声明的合成 UNKNOWN 前缀。没有第六次实际调用，也不把它称为真实crash恢复。连同旧V2失败请求真实完成的2次，累计实际patch为7。

## 实际结果

| 分支 | 实际行为与检查 |
|---|---|
| 已完成严格负价值证据 | 原R3→固定fcfc候选；确实完成同模型、head、owner、implementation、generation绑定的value consumer；报告六严格共同law负根，自动逆向恢复完整R3 |
| 同key完成对账 | 返回稳定完成结果，新增native调用0；改变绑定被拒绝 |
| owner/generation不一致 | 消费者身份拒绝，新增native调用0 |
| 缺少固定roots证据 | 独立UNKNOWN分支，仍自动恢复完整R3；不谎称已完成负价值证明 |
| inverse已有intent但无return | 保存真实候选及已完成负价值gate；两次对账均保持UNKNOWN并禁止重放，新增inverse0 |
| 调用者伪造passed字段 | typed参数拒绝，新增native0 |

十个原事务case全部通过。另22个纯元数据方向用例实际完成，6接受、16拒绝；覆盖lower正残差、upper负残差、两方向全零，以及反向/混合符号、不完整/过量/溢出计数、方向错误、类型错误、非哨兵、非零拒绝与缺字段。完整输出 SHA `b571d011b1594a9258d294df7a40c1b57cf04ef8f189eed87a14bdd716ab403e`。这些是已有计数predicate的检查，没有再次运行原24图。

完整五个native回执逐个核对status为完整u64的0、原request/header/source摘要、输入未改、canary未改及1568B完整输出原字；3个输出全等原R1 head、2个全等原R3 head，B49尾部完全保留。两条成功逆向路径的完整162023B R3 gzip都与原件逐字相等，三个失败候选仍保留。27件原输入及9项固定输入的前后完整身份相同。

## 结构失败与价值拒绝分开

固定fcfc候选原46686门的旧23、新4失败索引没有被删除，本次没有重跑该门。known-loss分支并未先调用结构门来代替价值消费；实际 `rejection_source=SavedRawMassRootLoss` 且 `value_consumer_completed=true`。缺少证据分支明确不宣称known loss。原24图、六负根与27项结构失败都来自原已完成证据，新的model/head/Actor/DP/reference/训练/量化/候选选择调用为0。

六条负值界仅覆盖原三world、两共同law上的固定R3/fcfc策略；不是candidate own-law，也不是全177世界重新验收。`model_quality_admitted`、`NDU_quality_admitted`和`production_eligible`均为false。该结果闭合的是拒绝坏候选并保留证据的研究事务功能，不是候选能力提升。

## 完整原件与成本

原 OUTPUTS.zip 为6699726B，SHA `574c10711e45ceb3ca310ae29b4b37b3383b9eb70bd579a6d0a144bf34d676ef`，98成员。97个manifest载荷合计6651367B已全部读回核长度、完整SHA与CRC；103个固定版本读取块完整拼合。中间4个SSH读取失败原样保留，随后仅按同一文件版本补读；没有重启测试。

实际 `RESULT.json` 18313B，SHA `499cd417e77d30ef387f600329e9cca79b52c9e826c54b4a898e3aaa13c37e52`；`LAUNCH_RESULT.json` 2639B，SHA `3c4ac29784f607f005755f81ea241d6c2d04b52e9250645827bbbd8d27ce6253`；`COMPLETION.json` 1522B，SHA `026c692a557d775bbbd689c0cad3a377e75fb9aadeccbbf352bd3ee89a2cdb70`。功能、监督与收集三层均passed。

| 成本范围 | 实际值 |
|---|---:|
| 本次test child wait4 CPU | 17.251081s |
| 本次test child wall | 18.01776269869879s |
| 本次test child maxrss | 100948KiB |
| 完整driver CPU | 2.41786721s |
| 完整driver wall | 19.952968588098884s |
| 完整cgroup CPU | 19.694261s |
| cgroup memory.peak | 88158208B |
| 旧V2失败功能cgroup CPU | 5.545821s |
| V4失败构建cgroup CPU | 77.919016s |
| V5成功构建cgroup CPU | 224.541656s |

计时分别保留原口径，不把owner事务总时间当纯native算术性能。以上也不是整个研究或全部Agent的完整成本账本。旧失败没有改成成功；原方向缺陷和随后测试模块路径编译缺陷均保留。

## 当前工程边界

这是研究二进制中的Rust typed owner功能资格，实际MCP transport调用为0。根节点本轮已重新正常读取live HIA目录，其当前integer/bool scalar profile与此研究F64 buffer ELF属于不同入口；本次不证明live profile支持F64。恢复只产生原字immutable artifact，不修改运行中的生产pointer、installed provider、权限或Pocket4。

214954256B完整test ELF仍在原desktop研究目录保留并全SHA核过，尚未声称该大ELF已上传Library。源码、编译小原件、原成功/失败记录和本次全部事务输出分别保全。下一接缝是以相同已完成研究owner、同一请求和原完整产物，经隔离MCP wire进行只读对账；其源码、封套和执行仍需独立冻结，不能由本次本地测试直接推定已完成。
