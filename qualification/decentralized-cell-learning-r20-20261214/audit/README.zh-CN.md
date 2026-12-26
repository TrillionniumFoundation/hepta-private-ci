# 两仓库冻结引用与执行路径复核

按 2026 年 12 月 14 日美东时间、发布本次研究分支之前所见的 refs/heads 取样。[Hepta 引用](updated/hepta_tips.csv)与 [Chain 引用](updated/chain_tips.csv)是边界。所有分支仅用于只读审查。没有切换、写入或删除 HIA 分支。

|核对范围|[Hepta](hepta_all.json)|[Chain](chain_all.json)|
|---|---:|---:|
|分支头|5,792|208|
|不同头提交|5,633|206|
|不同根树|5,597|206|
|递归树对象|73,616|8,609|
|路径出现次数|82,805,799|8,943,858|
|完整重读的不同文件对象|222,230|44,341|
|这些对象的字节数|19,196,092,892|9,627,456,852|
|main 路径数|12,578|41,834|
|main 不同文件对象|12,358|29,429|
|main 按路径累计字节|175,995,912|3,999,565,648|

两个集合有 235 个共有对象，大小 3,796,275 字节。[并集](union.json)为 **266,336 个对象，28,819,753,469 字节**。对每个文件按 Git 的 blob 头和实际长度重算对象名，对内容另算 SHA-256。按对象名排序后，每行依次写入对象名、十进制长度、内容 SHA-256，以单空格分隔，以 LF 结束。对全表和前两位桶分别求摘要，合并之前验证重合对象的长度及内容摘要相同。仓库按路径后缀的统计取代表路径。多路径下同一对象只占一次。

这里的全量覆盖是分支头文件树及文件字节。没有把标签、只出现在父提交里的旧文件、工作区未提交状态、外部大文件服务或压缩包中的每个逻辑条目计为独立 Git 文件。语义复核以本任务涉及的接口、算法与实验为主。字节校验不能证明逐行理解、构建成功或真实服务已采用。当前研究分支的根树来自连续保存 R13 至 R19 的 [0bff999c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0bff999ce29f912943e852665ebe50201a6713cf)。研究代码与当前主线分别核对。

## 从代码到实验

[矩阵](interface.json)按固定相对路径复跑了 16 个 Hepta 和 6 个 Chain 文件的版本及两两共现。路径共现只说明同树含有文件。其他名称的等价实现、功能开关、调用时序、访问权限仍须独立验证。与 R15 冻结清单相比，Hepta 增加 52 个分支名，1,001 个原名称未再出现，44 个同名分支移动。Chain 相应为 16、0、2。Hepta [主线变化](main.tsv)共 86 条路径，增加 13,861 行，删除 570 行。Chain 主线未变。

1. [学习协调器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs) 接收 IterationEnvelopeV1，已部署包保持不变。认证观测、保存进度属于 agentd 选择加入的持有者。[本机桥](../stream/README.zh-CN.md)验证了迟到结果、撤回和预测后写入。生产宿主同意、接入和来源证明仍须单独验证。
2. [状态分裂](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_split.rs) 给出确定性子状态投影，发布日志、选取产物和路由更新另有持有者。[共享编码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/shared_encoder.rs) 的索引缓存及 ID 查询保持外部次序。产生新的表征仍需学习目标。七角色文件只在 30 个头中出现，5 个共存数值头，2 个共存原生路由，0 个共存上述状态分裂文件，0 个共存所查分裂拓扑投影文件。不能由这些分支拼出一个已部署的七角色系统。
3. [决策头](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_head.rs) 的输入、动作上限分别为 4096、16，另有值与不确定性。[原生路由](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-intelligence/src/cell_circuit_route.rs) 在宿主记录选择后调用实际数值头，外部动作另行授权。R20 在 HIA 执行 14 位提议，并独立校验 Q24 行、Rust 旧回执和拒绝语义。多动作掩码需要单独的解释器。R13 的 27 类工具任务不能原样装入单个 16 动作头。
4. [离线代际评估](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-ndu/src/generation_rollout.rs) 可在指定范围计一次时间费。[本机登记](../ledger/README.zh-CN.md)把支付前的费用、重试、预留和挑战绑定起来。Chain [主线](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88)不含所用 V2 脚本。开发脚本出现于 22 个头，含两个内容版本，配套测试只出现于 7 个头。执行的是[固定候选](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/432b52fad4a1bfe62ea6240ee73312a57db88be6/scripts/dev_clustered_usefulness.py)。208 个头中的所查 Rust 共识文件只有一个内容版本。没有将该开发脚本视为已上线共识或真实支付。

## 复核命令

使用独立、可读、带 origin 的普通 Git 克隆，Python 3.12 及支持 --no-lazy-fetch 的 Git。目录变量均为绝对路径。建议在新的工作目录下载固定头的树。旧分支若已不可达，需要保留原 Git 对象的镜像。interface 另需 98a3f57d 与 7f467abb 的变动文件。下面命令在本目录内运行，输出另存。

~~~bash
set -eu
tmp=$(mktemp -d)
for repo in hepta chain
do
  path="$HEPTA"
  if [ "$repo" = chain ]; then path="$CHAIN"; fi
  tail -n +2 "updated/${repo}_tips.csv" | cut -d, -f2 | sort -u | split -l 375 - "$tmp/$repo.part"
  for batch in "$tmp/$repo.part"*
  do
    git -C "$path" fetch -q --no-write-fetch-head --depth=1 --no-tags --filter=blob:none --stdin origin < "$batch"
  done
  python -B bytes_at_tip.py "$repo" "$path" "$tmp" > "$tmp/${repo}_all.json"
  cmp "${repo}_all.json" "$tmp/${repo}_all.json"
done
python -B union.py "$tmp" > "$tmp/union.json"
cmp union.json "$tmp/union.json"
git -C "$HEPTA" fetch --no-tags --depth=1 --filter=blob:none origin 98a3f57d140d50f3c5d6f75b666c196f5c54443a
git -C "$HEPTA" diff --no-renames --numstat 98a3f57d140d50f3c5d6f75b666c196f5c54443a 7f467abbd6d64bf4c939010d2f0863499f3fd09c > "$tmp/main.tsv"
python -B interface.py "$HEPTA" "$CHAIN" > "$tmp/interface.json"
cmp interface.json "$tmp/interface.json"
~~~

分支名如果含逗号，请用 CSV 读取器输出第二列。这里的执行依赖同一仓库相邻的 R13/audit 及 R15/audit。完整对象重读需要网络和存储。不要使用来自其他快照的续传缓存。三次通过 [HeptaRuntime](https://github.com/TrillionniumFoundation/hepta-runtime/tree/70ff5927b1605cef632ea5c15c2bd6847a2d4886/tools/cloud-compute) 的 evaluate 分别查询 Colab 和 Kaggle，均返回 [ACCOUNT_CONFIGURATION_UNAVAILABLE](runtime)。本轮计算均在当前 Linux 环境完成。没有复用历史云运行号。
