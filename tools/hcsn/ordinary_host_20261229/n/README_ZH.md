# INT-02 从普通 ObjectiveStart 到实际 0.1B 应答

在与 [M](../m/README_ZH.md) 相同的 K 候选树上首次实际走通普通签名 ObjectiveStart。测试中有一次真实 0.1B CPU 前向，输出与 M 的第一条固定合成输入参照逐字节一致。Agentd 的策略门使用 production 剖面，账户、密钥、信任、权限、评价和观察均在一次性的隔离夹具内生成。没有真实业务授权。INT-02 仍为 OPEN。

## 去除手动准入

- [申请](record.rs) 使用上游 AuthBus 测试密钥，独立目录保存检查点，结构化目标绑定已登记的模型元组、物理整件摘要和 Prompt 快照。登记包含真实临时 FinalUse 授权，角色为 UserTemplate。测试分词器以 UTF-8 字节计价。篡改已签模型元组后普通调用必须失败，此时可观察的发布记录为零。
- [装配](modules.py) 按固定上游 Git 对象提取测试角色和算法输入。七个所有者分别运行目标编译、NDU、Sparse、Prompt 优化、直觉策略、上下文编译、评价证据检查。Sparse 使用上游五维测试输入，独立于稍后实际推理的 HCSN 网络。只允许预先映射到唯一登记 Prompt 的 action.read。策略转到学习账本时自行加入保留项 abstain。此例没有评测多个动作中的择优能力。
- [端口](port.rs) 仅对已选候选和已编译上下文签发本次测试评价。上游评价数据是固定的合成资格区间。Generator、Observer 和 Evaluator 使用不同的公开测试密钥。调用方持有全部测试身份。准入时核对原政策决策、登记来源和授权。测试只在生产路径确实返回 canonical_ready、实际入账且重放同一申请被拒绝后，才通过 OrdinaryNativeWorkerV1::run_next_detailed 取工作。它不再调用 M 的手工 admit 或自行写 Decision、ContextAttached。未试验常驻 serve_detailed。
- App Server 模型仍有测试传输别名。真实数值来自单独 CPU 进程。只按观测到的完整帧是否等于预计算数值帧判定值 1。保留实时观测、错误绑定、历史回查、日志重开和单次消费检查。测量结果见 [RUN.json](RUN.json) 和 [CHECK.json](CHECK.json)。RUN 中 changed 记录候选行与原行差异数。本轮没有切换权重。

## 复现

沿用 M 所述的路径、独立安装和运行约束。以下命令从上一级运行。仅读取证据可只执行第一条。后一种核验也重建公开脚本并检查 [JOB.json](JOB.json)。真实运行需另用新的输出文件，CLI_SHA256 是隔离 CLI 的实际摘要。

~~~bash
set -eo pipefail
python3 -B n/ordinary_check.py | diff n/CHECK.json -
roots=("$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT" "$LATER")
python3 -B n/ordinary_check.py "${roots[@]}" "$REPO" "$ASSETS" | diff n/CHECK.json -
python3 -B n/start.py "${roots[@]}" "$REPO" "$ASSETS" --job "$OUT/n.py"
export HCSN_NUMERIC_LIB
python3 -I -B -S "$OUT/n.py" loopback "$NEW" "$CLI_SHA256"
~~~
