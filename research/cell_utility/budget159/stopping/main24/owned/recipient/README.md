# 从 HIA 实际返回的字节到 Chain 本机检查点

**两轮都通过了本机写入和按序消费检查。** 每轮九个隔离场景共 12 个确认步骤，逆序重送 12 次，各自只返回原来的版本。四个待定请求均停在可确认的前缀。整个过程没有线上模型变化、支付或共识工作。已知 M24 收益未满足要求。

[预案](PLAN.md) · [事务证明](PROOF.md) · [回执投影](source.py) · [接收端](ledger.py) · [故障实验](run.py) · [结果](results.json) · [Chain 适配](chain.py) · [跨库核对](chain.json) · [回归测试](test_recipient.py)

## 本地事务

只读打开[原始服务的两套进程退出实验](../restart/README.md)留下的 SQLite 和实际产物。在单一读取快照内核对服务、声明、租约、代次、请求和返回，逐个读取并验证缓冲区的字节和来源。把实际模型字交付给单独的本地研究副本。新请求必须同时匹配版本与父模型字。四个字写入和历史登记共同提交。同一请求号换内容会被拒绝。

| 九个服务场景 | 已确认前缀 | 本机及 Chain 的模型 |
| --- | ---: | --- |
| 正常或已提交后退出，共五例 | 2 | 原版，当前应用版本为 2 |
| 前向待定，两例 | 0 | 仍为原版，第 0 版 |
| 逆写待定，两例 | 1 | 测试副本仍为候选，第 1 版，未恢复 |

两个方向各用八个本机进程争写。同键每次有 1 次提交和 7 次重复应答。不同键同父版本每次 1 次提交、7 次过期。恢复原字节后再以新键发送第 0 版请求仍拒绝。进程分别在更新、插入记录、提交后退出。前两个位置重新打开时仍是旧版，原请求随后可提交。最后一个位置的重发只读到历史回执。每轮 1,296 条四消息轨迹按每一步对照独立状态机，共 5,184 步，1,972 次接受、648 次键冲突、589 次重复、1,975 次过期。

## 跨库只做复验

[Chain 原生 V2 研究接口](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/77eb162997a4bb382cfebaa4d63d288c9739030b/qualification/trajectory-useful-learning/public_step.md)每次读写都冷开原生库。从已验证的模型副本和完整请求的本地摘要构造记录。每例新建独立的临时范围，重新读取每个已提交事件与状态，并对照本机模型的版本、当前内容和顺序。原生记录每个 672 字节，每轮共 8,064 字节，仅计检查点体。调用侧反向重送时，同一历史请求拿到原先的确认，不能据此断言该模型仍在线。

两次聚合结果字节相同，回执内的随机租约标识和本地模型原始内容不发布。九例的跨库墙钟合计分别为 1.074 和 1.175 秒，包括读取证据和反向重复。详见[本机计时一](time.json)、[本机计时二](time_repeat.json)、[跨库一](chain_time.json)、[跨库二](chain_time_repeat.json)。进程共用本机信任域，检查点和本机模型分开提交。存在两者之间的延迟。若二者均从旧副本恢复，这个方案不能提供独立外部见证。服务本身仍有未确认调用。此处没有自动补写或解除相关租约。

## 复验

沿用上级两个实验的输出和 E6 档案。先运行 Chain 项目预检，按上面链接生成 PROBE 并设置 STEP 为包含 public_step.py 的目录。服务输入与版本账本保留在私有工作目录，不复制到公开仓库。

~~~sh
base=budget159/stopping/main24/owned/recipient
for k in one two; do
  python -B -m budget159.stopping.main24.owned.recipient.run "$E6_CHECKPOINT" "$services/$k" "$local/$k"
  cmp "$local/$k/results.json" "$base/results.json"
  python -B -m budget159.stopping.main24.owned.recipient.chain "$E6_CHECKPOINT" "$services/$k" "$local/$k" "$STEP" "$PROBE" "$replay/$k"
  cmp "$replay/$k/chain.json" "$base/chain.json"
done
python -B -m unittest discover -s budget159/stopping/main24/owned -t .
~~~
