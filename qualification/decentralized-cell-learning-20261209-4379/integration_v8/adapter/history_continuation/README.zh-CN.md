# 合法长历史的迭代依赖检查

## 问题与修复

原 `local_owner.Unit._active` 递归核查已封存父子历史。正常 `begin` 只接受已存在、当前有效且已封存的 parents，因此合法持续事件形成 DAG，但其长度没有对应 Python 调用栈的上限。Python 3.12.16、递归限制 1000 下，600 条普通逐条提交事件在第 497 条触发 `RecursionError`；前 496 条已提交记录完整保留。

本修改仅将 `_active` 改为显式 DFS 栈。input、withdrawn、revoked、ordered parents 的检查和短路顺序不变，原 memo 仍限于现有调用／SQLite 事务。Epoch、不可变事实、授权、撤销、cut 比较和事务代码不变。共享祖先只复用已完成的 memo；`visiting` 只表示未完成祖先，不把菱形 DAG 当成环。

相同 600 条事件在候选上全部完成，递归限制仍为 1000。没有通过扩大调用栈、改变输入或吞掉异常来报告完成。此修复不改变模型、训练目标、feature epoch 或统计聚合规则。

## 冻结身份与实际结果

基线提交 `446d13f04462858e0136720574533212edd27e15`，原源码 Git blob `26f3319d27df6d4afed20307904aece263a1ed78`。

| 原件 | 结论 |
|---|---|
| [original-chain.json](evidence/original-chain.json) | 600 请求、496 已提交，第 497 条 RecursionError |
| [candidate-chain.json](evidence/candidate-chain.json) | 同一 600 请求完整提交 |
| [targeted-history.json](evidence/targeted-history.json) | 64 行精确 Cut 对照；14 个普通 DAG 撤销场景；短路和回滚门通过 |
| [independent-review.md](evidence/independent-review.md) | 独立源审确认 AST 仅 `_active` 改动及迭代语义；没有重复执行这些行为测试 |
| [SOURCE_PINS.json](SOURCE_PINS.json) | 上述原件、候选与验证脚本身份 |

原源码 SHA-256 `2841ac272c5cac424e5ed491f7e795a2054ebcd6d4b4f247df987efad15c5c71`；候选 SHA-256 `ecaeba250a55f37046335fefc821dc69b7a07207a59852070c93b499ceb8ec08`。

8 节点测试图包含共享祖先、菱形、跨分支依赖和独立分支。14 个普通 withdrawal/revoke 组合分别对照独立拓扑布尔递推以及原实现；完整 Cut、逐次读取轨迹和 memo 一致。首 parent 失活时，后 parent 的只读测试守卫未触发。事务中断回滚、旧 cut 拒绝、错 generation 拒绝与重复撤销幂等均已检查。

模型调用、GPU／云作业、真实用户数据和生产采用均为 0。原 `qualify_owner.py` 与全仓测试没有重跑。两次长链的成功长度不同，31.671 秒与 54.095 秒不能用来宣称加速。

## 在仓库内复验

从仓库根目录运行，使用 Python 标准库即可：

```bash
owner_history_dir=qualification/decentralized-cell-learning-20261209-4379/integration_v8/adapter
owner_history_output=$(mktemp -d)
python -B "$owner_history_dir/history_continuation/qualify_history.py" --output "$owner_history_output/history.json"
python -B "$owner_history_dir/history_continuation/observe_chain.py" --module-dir "$owner_history_dir" --count 600 --expect-complete --output "$owner_history_output/chain.json"
```

第一条用 `git show` 从固定基线读取原源码，并检查 SHA-256；浅克隆缺少该对象时明确失败，不自行联网。也可用 `--original-source` 指向同摘要的原文件。测试不允许 `python -O` 禁用断言。

第二条的 `--expect-complete` 使未完整执行退出非零。要观察原失败，可将固定原文件单独保存到临时目录，再将 `--module-dir` 指向该目录并省略该标志；观察程序成功写出失败 JSON 不代表被测实现通过。逐条正常事件的逻辑与原保存的实验相同，打包只增加了这个退出状态选项。

## 范围

仅关闭本地研究资格 owner 的递归深度故障。显式栈及 memo 仍需要与历史规模相应的内存；每次新事件重新核查历史的累积工作仍可能为二次量级。没有证明无限容量、持续 20 小时吞吐、跨 owner 事务、生产授权、模型收益或奖励资格。发布本补丁不更改原源分支或主线的采用状态。
