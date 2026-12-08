# Tool v1：首次更新与发布成功，总工程门超时

原源码为 `fe353a55cf4aa99c64654444a5f34042e1c1f996`，原 job 为
`1a2561427c9-e37d-1ca62`。nextest 的这一个测试在 60.018 秒终止，
外围执行器用时 64.602088233 秒、返回 1；外围执行器本身未超时。
不得把后续新源码的完整祖先检查或普通工厂实现归到这次运行。

## 原件实际证明了什么

| 阶段 | 原始证据 | 状态 |
|---|---|---|
| Authored 根发布 | ROOT-PUBLICATION-RETURN | 实际 ACK，权限为空 |
| 初始 Dataset 冻结 | INITIAL-FREEZE | 完成，原独立角色签名与检查保存 |
| 初次 ModelUpdate | INITIAL-RETURN、worker TERMINAL/stdout | 子进程退出 0，全部已记录后查通过 |
| Derived 状态发布 | TRAINED-PUBLICATION-RETURN | 实际 ACK，来源后查通过 |
| 发布外层检查 | PUBLICATION-OUTER-CHECKS | Memory、Artifact、Dataset、角色均无错误 |
| 冷 CURRENT 重新冻结 | RESTORE-FREEZE | 完成，绑定已发布完整状态 |
| 第二次子进程恢复 | restored 目录、INTENT、STARTED、TERMINAL | 全部不存在；未见启动证据 |
| 撤回与最终 CHAIN | WITHDRAWAL-RETURN、CHAIN | 不存在，尚未完成 |

目录复核仍与原 90 项清单完全一致，没有新增项或缺失项。最后的持久
阶段文件是 RESTORE-FREEZE。它之后的具体执行行没有现场记录；原代码
在第二次 worker prepare 之前还要完成预览与来源检查，不能从文件缺失
推断具体函数超时，也不能断言已经发生了第二次 Python 执行。

只读派生程序逐 SHA 核对全部已下载原文件，并核对以下完整字节关系：

- stdout 中的完整 Artifact 规范编码等于实际已发布 payload，均为
  22,405 字节，SHA `9a2429551c286d96555b804bd6059b994591e591f3e28d7ea15f1f3cd639a773`。
- 初次输入 prior pin 绑定原 authored root；返回状态含 14 份公开来源、
  2 个历史阶段窗口、6 条条件函数事实。
- 冷冻结 prior pin 绑定上述完整 payload 及第二次 ACK 的 registry head，
  两次冻结的完整公开输入逐字相同。

这不是第二次 worker 的恢复完成证明。它也不是普通 Tool CLI、新任务
执行、独立 GoalError 标签、native DatasetV3、性能优势或 RSI 证据。
两次历史阶段窗口没有增加既有映射辨识度；本阶段没有新环境调用。

## 成本与时间边界

| 原始字段 | 实际值 |
|---|---:|
| 初次冻结 | 1.732876658 秒 |
| 初次原生更新总 elapsed | 18.841657884 秒 |
| worker scope elapsed | 10.937204006 秒 |
| 子进程内部 wall | 0.10966606298461556 秒 |
| 子进程内部 CPU | 0.10512778699999999 秒 |
| 私有源码 staging | 0.578267959 秒 |
| 冷冻结 | 3.741856506 秒 |

worker scope 包含实际来源检查与等待，不等于 Python 计算耗时。
子进程计时排除了其原 cost_scope 明示的导入、stdin 接收与响应编码。
完整 native scope 的子计时嵌套，不能相加：例如执行范围记录 93 次
Memory 检查共 9.958954927 秒，预览范围另记 48 次共 3.918101875 秒；
角色、Dataset 和 Artifact 回调时间会重叠。完整字段保留在
DERIVED-RESULT 与原始回执中。

## 完整原件保存与传输状态

只读归档 job `1a256221abd-e37d-1cb2e` 实际成功，CPU 0.363211165 秒、
wall 0.433021372 秒。它逐项核对并封存 86 个 realm 原文件和 7 个 gate
输出，另带完整清单与目录对账。4 个各 32 字节的私钥文件未被读取，
仍由原 owner 保管；排除记录只保留原清单中的名称、大小与摘要。

完整包位于 Desktop 已有 recovery 目录下
`cell-native-tool-owner-v1-safe-originals/originals.tar.gz`，
大小 1,007,630 字节，SHA
`894880d88857d18bb8542f7ac30ca0e1d6b3ad63fb4ffea754da0c2dc49eb38d`。
本地回读到 131,072 字节后连续两次只读请求超时。该前缀仅留临时目录，
没有冒充完整归档提交。关键完整原回执、两个完整冻结文件、所有归档
返回与传输错误已保存；完整包的远端成功状态与本地待完成回读分开记录。

## 下一唯一工程门

独立补丁 `033496c` 只为这一个 opt-in 测试提供 30 秒 × 6 的有界
harness，并设 retries=0。原配置结构其余部分逐项全等。Replay 90 秒、
Memory 120 秒、ModelUpdate 60 秒、child 25 秒及角色/Artifact 原期限
均未修改。补丁仍是 PRETEST；后续必须使用新源码、新 realm，实际生产
期限若失败就记录性能 blocker，不再通过延长权限期限掩盖它。

## 关键原件的冗余恢复

完整包回读仍待完成时，只读恢复程序从已经完整保留的冻结、公开输入、
stdout、终态、租约与接收回执构造冗余记录。三份结果分别与早先原 index
的字节数和 SHA 完全相同：authored root 为 3,266 字节 / `e9330db4…`，
原 request 为 23,023 字节 / `85f78f79…`，完整原 publication proof 为
162,206 字节 / `2b2b36e8181f7918edf83749d22b4c09a27c80b3cf934cdb0d2b583a85fbdf9d`。
它们保存在 `index-bound-reconstruction-v1`。这只恢复已存在字节，零
worker、零工具调用、零新签名，不补造第二次执行或已缺失的撤回结果。
完整归档和这些经旧 index 验证的关键原件具有各自独立的传输/恢复状态。

## 后续完整原件回读已闭合

H 恢复后，按原版本令牌、原 offset 131,072 继续只读接收，没有重启归档
或旧实验。完整 1,007,630 字节已回读，整体 SHA 与上述远端原包一致。
包内 95 个 regular members（93 原件加清单和阶段对账）全部逐项校验；
86 个 realm 原件与执行前保留的 90-file index 对应项逐字节一致，
另 4 个原私钥文件仍未读取。两个 gate/realm 清单与阶段对账的 SHA
也分别匹配原记录。此前按 index 冗余恢复的 3 份文件此次再与真正下载
的原文件逐字比对，全部相同。

完整包和逐块回执现在位于 `full-original-archive-v1`。本地独立验证
CPU 0.081485548 秒、wall 0.082688778 秒；这是新发生的读取与哈希成本。
旧传输超时和先前“只收到前缀”的阶段记录保留，不改写为当时已成功。
新增 worker、环境工具调用、签名和独立科学样本均为 0；旧总 harness
TIMEOUT 及第二 worker 未见启动证据的结论不变。
