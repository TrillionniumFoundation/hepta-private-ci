# INT-02 终值归因和冷读

三档各运行一次 [O](../o/README_ZH.md) 的双代普通申请，沿用同一 CLI 和候选树，在每次新建的测试信任分发中增加独立的 CreditAllocator。四组公开测试密钥、控制者、凭证和签名身份互异。每档均产生两次实际物理前向、两条 Decision、两条 Terminal 和两笔守恒 Credit。归因单位是完整数值帧与离线参照逐字节相等，值均为 1。第二代仍按预设 s=3 编辑。**没有在本轮学习外部任务、获得业务权或通过原始 RSI 目标。**

## 写入过程

- [run.py](run.py) 记录实收响应摘要、模型权重摘要，同时与原观测、登记输入和完整参考帧核对。两条历史确认后停止数值进程、关闭测试端点、释放普通工作者，要求原独占学习写入者已销毁。没有更改 Agentd 的签署、准入或共享终端请求接口。
- [credit.rs](credit.rs) 仅在原写入者退出后用同一签名信任分发、本轮独立见证和 LedgerWriter 恢复原四条记录。先验证前缀逐条相等，再分别将全部终值分配至对应物理权重的 64 位十六进制摘要，剩余量为零。支持摘要按固定顺序绑定决策、终值事件、终值支持、实收响应和物理权重。目标和模型身份的对应是测试桥的责任，通用账本并不解释权重内容。
- 每条分别拒绝错角色、签名后改目标、改签名、破坏守恒、旧前驱、有效签名但错回合、有效签名但错终值、改批次号重复分配。每次拒绝均检查记录数及账本、见证文件字节未变。另验证原请求幂等重放、两笔历史均有见证。每档在释放写入者后由新进程只读检查六条事件，使用旧的四条锚点读取完整文件必须被拒绝。父、子分别验证冷读不改变文件。
- [credit_check.py](credit_check.py) 从 [归档摘要](RUNS.json) 单独重算每笔支持承诺、完整六步链头和 600 字节非分段见证文件，逐档与实测核对。[复核](CHECK.json) 另检验 135 个归档字段改动被拒绝。未发布完整私有临时账本或签名，归档不足以独立恢复每个事件的签署过程。测试通过仅证明隔离写入和恢复过程，生产共享运行时仍没有在线分配接口。

## 复核

沿用 [O](../o/README_ZH.md) 的环境和隔离约束，在上级目录执行。脚本只创建独立测试。第二条只重建公开的测试传输内容和数值摘要。

~~~bash
set -eo pipefail
python3 -B p/credit_check.py | diff p/CHECK.json -
roots=("$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT" "$LATER")
python3 -B p/credit_check.py "${roots[@]}" "$REPO" "$ASSETS" "$OUT/child.so" | diff p/JOBS.json -
export HCSN_NUMERIC_LIB
for s in 0.1B 0.5B 1B
do
    python3 -B p/run.py "${roots[@]}" "$REPO" "$ASSETS" "$OUT/child.so" "$s" --job "$OUT/p-$s.py"
    python3 -I -B -S "$OUT/p-$s.py" loopback "$NEW" "$CLI_SHA256"
done
~~~
