# MEM 在跨进程、迟到和丢失返回时保留什么

[事前设计](PROCESS_PROTOCOL.md) · [进程编排](credit_reopen.py) · [Agentd 示例](credit_process.rs) · [结果](process_recovery.json) · [独立复核](process_check.py) · [核账](process_audit.json)

## 结果与可用范围

同一 Linux 启动期间，使用两份新建的真实 CJ04 所有者目录、测试签发的参数、实际 Worker 参数解析和三份 HIA 动态库。每一步另起一个已编译的 Agentd 示例进程。没有给正在运行的用户任务发指令，没有部署新权重。

| 序列 | 进程 | 实际返回 | 恢复结论 |
|---|---:|---:|---|
| 写 A，写 B，读第一份和最新一份，同窗重复读，先结算 B 再结算 A，两次只读检查 | 8 | 21 | 两份信用分别回到正确的参数父版本。重复、最终复核与过期拒绝没有增加原生调用 |
| 写 A，写 B，首次读的桥接端保存 BEGIN 后截断，两次断开端口再开 | 5 | 15 | 调用下界 15、上界 16、待定 1，修订号保持 2。两次检查一致，均未重发 |

完整链有 2 次 quarter、6 次 trace、13 次 memory。两笔后果到达时最初的 3 秒读窗均已过期。旧请求被拒绝，各自的结算使用新窗口。端口关闭时仍能重建原参数、读取版本、已接受前缀与候选头，拒绝冲突和过早释放。另一路的观察者知道截断早于第 16 次核调用，所有者仅有开始凭据，恢复过程不得把观察者的额外信息当作自己的事实。

两个目录保留 59 和 42 个文件，合计 280,962 字节。独立进程按清单重算摘要、逐笔核对桥接请求和响应、再查文件未变，另拒绝 8 份改写后的记录。发布的是去除路径的观测记录以及摘要。本地离线复核可以检查数值和约束，原始目录的保管检查另需保留现场。

## 候选更新的边界

固定 $Q=2^{24}$，A、B 的偏置为 $0,Q$，发布读数为 $\theta/4$，目标预先给定为 $Q/4,0$。平方损失关于偏置的导数为 $(\theta/4-y)/2$。单位步长得到 $Q/8,7Q/8$。两笔的训练损失分别由 17,592,186,044,416 降至 13,469,017,440,256，Q48 差值均为 −4,123,168,604,160。这里用 `MemDirectLossInputV1` 的材料和独立整数计算核对两笔，额外历史损失原生调用数为零。两笔均未采用。未来任务收益未知。[长前缀反例](PREFIX_HISTORY_ZH.md)说明不宜把单步下降用作发布条件。

## 复核

上游基准固定在 [0709c7d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089)。相对先前使用的 `102190b`，本次单独准备该快照的 codex-rs 目录。默认测试 Worker 197 通过、2 跳过，Agentd 375 通过、8 跳过。这里的数字不包含后来对操作恢复适配器的测试。测试跳过项没有计为通过。示例在格式化前编译并运行，源文件 SHA-256 为 `1f26ec4dfabc756a5dbfa244b3472aa7128b738c3dabf9c78b4e05a28280af1f`，ELF 为 `25ca6736d9265e18919ac2b013ffb6ec51abea0e816d9752efc092af20f91d92`。本次提交的格式化版本源文件 SHA-256 为 `a9a022a03b704276c4278643b82967eda904f8ccaf4dd8a92cddf50732fa2ee8`。未用同一执行目录二次派发。

`R` 指向本研究目录，`TREE` 指向本研究分支，`UP` 是上述上游版本的新临时检出。先按[构建说明](REPRODUCE_MORE.md)产生 `$T/libs`。只核对公开数值时，直接执行第一行。重新实测时每次用新目录，保留其原始状态。新的时间、执行文件和历史摘要随现场而变。

```sh
python3 -B "$R/process_check.py"
E="$UP/codex-rs/hepta-agentd/examples"
mkdir -p "$E/mem_credit_native"
cp "$R/credit_process.rs" "$E/"
for f in owner ports
do
    cp "$TREE/codex-rs/hepta-agentd/examples/mem_credit_native/$f.rs" "$E/mem_credit_native/"
done
(cd "$UP/codex-rs" && cargo build --locked -p codex-hepta-agentd --example credit_process)
EXE="${CARGO_TARGET_DIR:-$UP/codex-rs/target}/debug/examples/credit_process"
python3 -B "$R/credit_reopen.py" "$EXE" "$T/libs" "$T/new-process"
```

复核新现场时从该目录的 `result.json` 读取 `x`，调用 `process_check.offline(x)` 和 `process_check.custody(root,x)`。历史记录默认指向本次已发布结果。测试没有覆盖机器重新启动、跨机器时间基准、正式外部后果到达或默认 daemon 自动学习。
