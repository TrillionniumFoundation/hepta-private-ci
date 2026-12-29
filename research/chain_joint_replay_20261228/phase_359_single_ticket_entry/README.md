# 359 前向预算和跨进程票据的一次性进入

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > forward359.zip
echo "e4e88770e5c172c0c8ce4bb8586e16f56cacbf25798b5999f675cdb103d6fe37  forward359.zip" | sha256sum -c -
~~~

# 同库待完成票据的单次进入与跨进程回放

## 交付与范围

固定私仓 24bc6b3d7f50cb6fad647b50b2218c488c79b545。source.zb64 是相对该提交的全部 4 个新增文件，按“仓库相对路径 → 全文”的 UTF-8 JSON 字典编码，先 zlib，再 Base64。metadata.json 列出大小、SHA-256 和 Git blob。forward359.patch 是同一内容的相对补丁。提交者应使用其中一种增量形式。其余文件属于测试证据。

- [已实现] 新增 forward_once.py 与 test_forward_once.py。原 #355 的 forward_meter.py、test_forward_meter.py 逐字保留。四件都在 experiments/multimodal_output_portfolio/。没有修改已有控制器、BudgetOwner、OwnerProcess、模型或默认执行路径。
- [已验证] 本机 Python 3.12.3、PyTorch 2.9.1+cpu。旧 14 项在真实小张量上通过。四文件合并后共 18 项，首次装入和另一个目录按补丁重建后各 18/18。另有跨进程对照，两次原始结果字节相同。仅使用 CPU 计数调用和形状测试，未载入模型或业务数据。
- [理论可行] 在单一 SQLite 文件、全体参与者使用新入口、票据由协调方控制的前提下，同一 run 与 operation 最多一次取得启动标记。提交与用户实际收到结果之间仍需独立协议。
- [未解决 / 纯概念] 未覆盖任意程序直接调用、多个数据库副本、数据库回滚、任意中断时刻结果恢复、生产授权或外部交付。程序不会从已写启动标记推断实际有过调用、成功或某项物理成本。无真实模型推理、训练或收益实测。

## 上游核对

GitHub 对 a8119162 到 24bc6b3d 的单次比较返回 300 项，改用连续六段各八提交比较，得到 308 个不同路径，其中实验组合目录有 33 项。新增 baseline_policy_guard 是策略守卫，另有 research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1/ 的真实适配器及执行记录。范围限这两个快照、所列源码和归档摘要。

upstream.zb64 固定 6 件直接依赖与对照源码。controller.py、budget_types.py、shared_budget.py 与 #355 的 Git 对象完全一致。owner_bridge.py、real_adapters.py、state_codec.py 和两份预算模块还与上游运行来源登记的 5 个摘要相符。review.json 只保存选择后的字段。未复制完整私仓，也未读取云账户、检查点、私有输入或媒体。

| 已有路径 | 正常语义 | 此轮验证 |
|---|---|---|
| OwnerProcess.step | 先按适配器报价调用 owner.admit，只有成功取得新票据才进入内核，随后完成。旧前沿不能重新准入 | 两个不同进程基于同一初态调用同一新操作。第一个进入一次，第二个准入失败，只有一条预留 |
| NeuralAdapter | 合法动作 initialize、advance、readout、stop，按模型根调用、序列长度、线性层形状和发射张量字节计量 | 原生 NEW → stop 路径正常终止，零模型前向，使用禁止 forward 的无权重对象 |
| #355 ForwardMeter | BASE、MEMORY 的既有待完成票据，只观察一次进程内使用集合 | 三个测试进程可重复观察同一待完成票据。原实现作为对照保留 |
| #359 SingleUseForwardMeter | 仅面向已有 BASE、MEMORY 票据，在同一 owner 文件内写入唯一启动标记后才进入原侧路 | 成功及回调异常两组均仅一进程进入，其他两次收到 AlreadyClaimed |

对已有新动作流程，继续使用 OwnerProcess.step。其入口不接受已经签出的待完成票据，也不声明 BASE 或 MEMORY 为合法动作。不能将这些名称互换。本次没有另建预算系统。独立计数适配器只用于调用原 OwnerProcess，未将计数函数冒充真实生成。

上游独立摘要显示 19 项主资格和 3 项子进程资格。其完整对照与续接试验分别登记 2,532,864 个 dense_macs、20 个 neural_calls、171 个 events、19,536 个 output_bytes。整个历史资格还包括其他调用，父子合计 7,853,056、61、541，末项只统计 events。这里重新相加并核对摘要，未复跑这些模型。两套口径均不用于反推 #347 的标量事件成本。

## 为什么单次进入成立

仅显式创建 DispatchOwner.create(new_path) 的新数据库增加 forward_entries_v1 表。沿用原生独占创建与预算方法。打开旧文件不会为其安装新表。每个参与者使用独立连接，保留原 BEGIN IMMEDIATE、同步提交及外键语义。

1. 调用方按既有策略使用 owner.admit 预留一次，保留处置权。将同一票据、绑定和数据库传给受控调用者。
2. SingleUseForwardMeter 在原有进程内串行门内，先向同一 SQLite 事务提交启动标记。事务复核当前 pending 前沿、原生票据、操作编号、动作与绑定。标记键为 run_id、operation_id。
3. 同一时刻只有一个写事务可以进入临界区。第一个成功提交后，其他参与者读到原标记即停止。主键也保证无法存在两条同键记录。原预算与 operations 表均由原生 owner 维护。
4. 事务完成后才进入原 ForwardMeter，不持有数据库写锁运行任何回调。预检拒绝、异常或启动后状态不明时不删除标记，不退款，不自动完成或重试。即使未真正进入前向，也可能已经消耗唯一机会。
5. 由原协调方根据确切结果处理 ticket。若执行结果未知，保留 pending。恢复同一操作只做状态读取。没有凭据时不生成终态。

该结论限于所有参与者都使用新入口且共同连接同一数据库，协调方应在执行者退出之前保留票据的待完成状态。原 ForwardMeter 仍可用于单进程观测，不能混入上述单次进入约定。新方案提供“至多一次开始”，无法提供任意故障后的“恰好完成一次”。

## 进程证据

每组使用独立空数据库、相同的本地计数约定和小型 CPU 整数张量。相同夹具产生的票据摘要可以相同，不代表多组共享数据库。先启动两名 spawn 调用者，各自开库并会合。两者退出后再启动第三个独立解释器。操作在三个观察期间一直 pending。每个实际进入的基线函数另写入本进程的计数文件，用以对照 meter 回执。结果按状态归并，无需固定胜者。

| 路径 | 第一对进程 | 再启动 | 回调进入 | owner 预留 | 处置后重读 |
|---|---|---|---:|---:|---|
| 原 #355 | 两者均返回 | 再返回 | 3 | 1 | pending，保留未达标结果 |
| 新入口 | 一次返回，一次拒绝 | 拒绝 | 1 | 1 | succeeded |
| 新入口受控异常 | 一次异常，一次拒绝 | 拒绝 | 1 | 1 | failed |

每个进入的回调接收 3 个位置，逻辑余额从 17 减至 5。新测试预留仅为本地计数约定下的一次 events，四轴实际耗用保持未知。异常后的 failed 由调用方在所有测试进程退出并核对原始回执后明确提交。拒绝属于测试预期，进程本身正常退出。另测逻辑预检拒绝后仍保留标记且零次调用，以及新的独立操作仍能被接纳。

首次附加试验脚本把 check_owner 导入路径写错，子程序退出 1、外层作业退出 2，未开始该轮进程测试。first-import.log 为路径脱敏的原错误。修正为从 forward_meter 导入后实跑成功。运行状态见 runs.json，早期对照失败与脚本导入失败分开保留。

## 复验

```sh
sha256sum -c SHA256SUMS
python3 -IBO selfcheck.py
python3 -IBO verify.py | cmp - verified.json
```

两份自检入口均只用标准库检查归档，不运行源码。可选的 --rerun 限已授权且配有相同 CPU PyTorch 的本地解释器，临时目录应由操作者单独设置。会创建并清理本地测试 SQLite、spawn 子进程和临时计数文件，无远端请求。

```sh
python3 -IBO verify.py --rerun
```

已在相同环境独立执行一次 --rerun，重新运行 18 项测试及跨进程对照，核对输出与首次回执逐字节相同。该额外复验没有增加历史分母。

在已有依赖的仓库根目录也可执行以下测试。此次实际在精确来源的最小隔离目录执行，未运行完整仓库 CI。

```sh
python3 -m unittest -v experiments.multimodal_output_portfolio.test_forward_meter experiments.multimodal_output_portfolio.test_forward_once
```
