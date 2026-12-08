# 原始所有者、签名后继与冷恢复：有限闭环证据

本阶段闭合一个明确的工程子问题：从两个实际原始 Memory 来源，经
Current 和 ModelUpdate，完成一次 generation 1→2 的 typed gated-margin
更新、真实 Artifact 签名发布、冷启动重建，再以新 NextUse 许可执行原生
模型。它没有证明长期自主训练、独立任务泛化、自动组织形成或 PoUW 安全。

## 实际结果

同一组已知有限输入包含 8 个控制状态和 7 个保护状态，共 15 个不同输入。
父模型正确 10/15，子模型正确 15/15：5 个错误被修正，10 个原有结果保留，
其中 7 个保护状态全部保留。数值更新是显式限定的二坐标非负门控裕量程序，
不是把手工程序重新命名为 ridge 学习，也不是 BP 速度比较。

所有结果都来自实际模型和实际所有者路径。原始 Memory、Current、Artifact、
训练 journal、独立 witness 冷重开之后才执行后继模型。15 个重复请求均在
再次派发前拒绝。签名、完整前驱来源、原始 payload、模型身份、动作解释、
原始 source policy、publication purpose 和 NextUse purpose 均是独立检查。

## 真实失败与修复

独立复核发现，旧冷恢复会把本地完整日志后缀自动推进为已确认状态，而没有
独立 witness 的 ACK。修复后，未 ACK 的完整后缀必须拒绝或进入明确协调；
它不能仅凭本地磁盘内容推进 witness。控制覆盖仅 admission、结果已落盘但
CAS 未提交、篡改后重新计算本地链，以及 CAS 已提交但 ACK 响应丢失。
前三类不能获得新确认；最后一类从实际 witness 恢复，且不重新派发。

另一个红测证明，冷记录校验曾漏掉零裕量时“首个最大值”的选择规则；当时
出现 cold Ok/live Err 的不一致。修复同时绑定 winner 和输出变化。原始失败、
修复后的运行、实际已发生数值工作和之后的权限撤销均保留在原始归档中。
输出已经产生不代表之后仍有使用它的权限。

最终 scoped 运行通过 460 个 neuron 测试和 6 个实际 agentd owner 测试，
无跳过。最终 owner 组测试体耗时 127.182 秒，连同构建为 145.288630009 秒；
这不是孤立的数值算法性能数据。随后执行 scoped fix/fmt，没有在格式化后
重复声称重新通过测试。实际测试 Mach-O 为 62,512,600 字节，SHA-256：
`1540a0d762ea25fa5a56fd2b0bb33f4e2f2a3e1da8c531133c4fd445154a6fbe`。

## 源码映射与编译输入补充

GitHub 基线是 #8128 的 `2c17ffd4ae6ce17d2914b42ed4c9190d6e66ba63`。
它与本地基线 `3c629fa9a956981bbcc63c6de6163dbd11e38f5b` 的 `codex-rs`
子树严格相同：`99718d32aa4215f2c74ce9a5c0ee2d8af2a59f9f`。
不能把不存在于 GitHub 的旧本地提交伪造为远端祖先。

完整已验证源码提交为 `40e1124570529781e3dac1ada4ace70207f09d21`，
`codex-rs` 子树为 `9921196116824dde4108d63dc285e5b4d2328a44`。
在真实 GitHub 基线应用原始区间补丁后，再次得到这个完全相同的子树。
发布只排除两个零字节工具生成文件；排除后的源码子树为
`ac3e6b9ac9f1ed1101230eb7531a15ccc4149a10`。原始补丁、原始文件集合、
排除清单和全部映射仍在补充归档中，不把文件集合差异隐藏成“完全相同”。

另查明 `hepta-fleet` 编译时读取的 `docs/modules/MODULES.json` 不在旧的
scoped 源码清单内。现已分别读取实际构建目录和 GitHub 基线的完整字节，
独立确认二者均为 60,117 字节，SHA-256：
`be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5`。
这是对旧清单遗漏的显式补充，没有重写原始归档来假装当时已经记录。

## 分阶段审阅

下面均为草稿。它们是同一完整限定源码的审阅切片，必须结合依赖审阅；
没有逐片独立构建通过的声明，也没有合并主分支。每片均少于 500 变更行。

| 阶段 | 内容 | 变更行 | PR |
| --- | --- | ---: | --- |
| 1 | signed-action | 360 | #8143 |
| 2 | gated-program | 456 | #8144 |
| 3 | action-controls | 396 | #8145 |
| 4 | program-retention | 407 | #8146 |
| 5 | publication-lineage | 430 | #8147 |
| 6 | publication-owners | 475 | #8148 |
| 7 | current-next-use | 386 | #8149 |
| 8 | next-use-journal | 471 | #8150 |
| 9 | publication-fixtures | 459 | #8151 |
| 10 | publication-postchecks | 429 | #8152 |
| 11 | publication-issuer | 438 | #8153 |
| 12 | typed-successor | 461 | #8154 |
| 13 | successor-denials | 392 | #8155 |
| 14 | successor-fixtures | 353 | #8156 |
| 15 | successor-recovery | 494 | #8157 |
| 16 | successor-owner | 317 | #8158 |
| 17 | successor-publisher | 286 | #8159 |

完整代码 head 为 `8b8ce87ef016121808853ac8ec1c441f36bee3b6`。
每一片创建远端 tree 后都与本地相应 tree 做精确比较；完整记录在
`SOURCE_MAPPING_AND_ORIGINAL_DIFF.tar.xz` 中。

## 归档与剩余边界

`NATIVE_OWNER_EVIDENCE.tar.xz` 原样保留 1,086 个归档成员，2,227,648 字节，
SHA-256 为 `8b1e82757bff5142426616e4c58368d73d336937b858d0a33cd56a2ddacebc3b`。
源码映射、原始补丁及编译输入补充另存，所有文件哈希见 `EVIDENCE_INDEX.json`。
测试使用明确的研究所有者和测试工作区，不代表接管生产权力或真实用户授权。

本阶段没有修改 HIA。真实教师的 3072 维训练、8 MiB/128 来源新材料路径、
严格唯一最大动作合约、跨模型路由与独立最终任务各有另一个证据集。
特别是 generation 2→3 的 ParentUse、反复在线更新的来源累积与撤销、
动态拓扑、对抗性有用工作奖励和 foundation-model 能力仍须继续验证。
