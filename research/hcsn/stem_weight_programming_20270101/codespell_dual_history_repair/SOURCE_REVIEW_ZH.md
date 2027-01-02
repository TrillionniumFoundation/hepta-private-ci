# Codespell 双历史重放修复：源码审查与待执行全仓门

## 固定范围

基线：`144a6be6ab67a2ec2c4ad76c35b22011097879a3`；完整树：`df4fdd05479945426dbfd66817d2f92fb255c61d`。
本修复针对真实 required CI 在扫描前发现的历史绑定漂移，不改变诊断接受规则。
相应原始失败是 run 53251113733 / job 164908394245 / attempt 1；本目录保留完整日志。
本阶段不包含全仓扫描结果。

## 完整绑定清点

读取原 sealed ledger、冻结 addendum 及所有现有 current review，得到 337 个唯一绑定路径。
按固定 Git 树逐级核对全部路径，共读取 335 个非截断树对象；清单见 BINDING_INVENTORY.json。
只有 CONTROL_ARCHITECTURE_V2_ZH.md 的历史源预期 6452bea、live 实际 5172f8a 不同。
其余受绑定路径均相等。该检查不覆盖未绑定新文件的拼写诊断，不能代替全仓 scanner。

历史账本保持 220 条诊断、16 条编码警告；冻结 addendum 保持 4 条诊断。
既有 current review 的并集保持 875 条诊断、16 条编码警告。
sealed ledger、各 current review JSON、配置、ignore 和精确行排除文件均未修改。

## 三份原件与拒绝条件

- 保留原 19fca2fe7e490e1f214404d8c849fb681f1ee210 archive。
- 新增已审 6452bea856c55a30274e5a892cb93016dac359a6 archive，直接复用原 Git blob。
- live 单独绑定 5172f8a3cec386f4934b0e9f1544101cb5cf1699，仍须通过当前全仓扫描。
- ledger 指向 6452 代时从该 archive 重放；旧 19fca 代只能从旧 archive 重放。
- 两种历史代均要求原 sealed review；不接受未知代、归档路径别名、目录逃逸或额外字段。
- 两份 archive 和 live 均须通过 worktree 与 index 的字节绑定；复制归档时再次核对 Git blob。
- 新 archive 的单路径 `-text` 属性保留换行字节；不增加 scanner 跳过范围。
- 其他五个历史映射仍使用原来的两个字段和拒绝规则。

## 分阶段代码

A：`17e859b8e2470a60bcb6f16e8ea5e34a0a37adae`，保留归档与属性，共 479 新增行。
B：`f5d06b7063948fe6073b7f747df98d34f67b4fa2`，检查器与测试共 191 增删行。
四份候选文件已与远端对象完整逐字读回一致。
本地保留原 63 个测试并新增两项；实际执行与依赖补齐记录单独保留。

## 完整 checkout 的下一门

通过既有 `.github/workflows/codespell.yml` 执行 pinned Codespell 2.4.3：
先运行 maintenance 单测，再运行 `python -I -B scripts/check_codespell_evidence.py`。
原 checker 仍会重放历史全集、扫描当前完整仓库、保留原 stdout/stderr、拒绝新增或缺失诊断。
其原配置、wheel hash、required CI 事件及权限规则保持原样。
如果真实当前扫描出现新诊断，须核对每项原文和原输出后另作实际修正或受审记录。
不得凭此绑定清点或本地单测宣称全仓通过，也不得把过去的审阅迁移到新字节。

此次维护来自任务授权，不声明取得原文个人作者批准。
