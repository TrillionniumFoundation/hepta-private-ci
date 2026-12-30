# 配对编辑的两个 HIA 标量算子

[权重合并源码](pair_join16.core.json)和[三条件判定源码](pair_pass3.core.json)使用 HIA v8 Core JSON。两者都经 hia-direct 生成 Linux x86-64 共享库，并在限定模型内通过独立机器码细化检查。本目录包含源码、工作负载、共享库的 Base64 文本、[服务回执摘要](HIA_RECEIPT.json)和[本地 CPU 核查](CHECK.json)。没有采用到服务槽位，无外部设备操作。配对筛选只反映两个分区上的一致性，不能据此判定真实任务收益或取得[独立回执资格](../lineage_risk/README.md)。

## 调用

从研究目录根引入[本地装载器](native.py)。只接受原生 Python 整数，包括拒绝 bool 和浮点。数组标量应由调用方先确保其整型域合法。版号、待写入地址、所选补丁、效用统计与防回退清单均由主机确定。

~~~python
from hia_lineage.native import Native

native = Native()
assert native.join(12, 16) == 16
assert native.accept(7, 2, 0)
assert not native.accept(7, 2, 1)
child = native.field(base, patches, which)
~~~

末行参数与[原配对写入](../pair_edit/edits.py)一致。field 深拷贝父版，只遍历所选中文七列补丁，缺失地址以七个零开始。每项实际调用一次 join。拒绝重复版本、未知补丁和长度错误的行。native.calls 按 join 与 accept 分别累计本地原生调用。默认在主机临时目录加载，构造器可传 tempdir 指定私有父目录。仅在源码原字节、规范化 Core 和解码后 ELF 的三个 SHA-256 全部与装载器固定值相同后才进入 FFI。

### 权重写入

pair_join16(old, proposed) 输入均为 0 至 16 的整数。HIA 先用带检查的减法验证两项不超过 16，再按 proposed 严格大于 old 时选 proposed，否则选 old。因此输出为逐项最大值。该运算交换、结合且幂等，不能从合并结果单独恢复被覆盖的旧值。撤回应保留父版或从祖先重放选中的补丁。

### 配对验收

accept(dev_delta, confirm_delta, protected_regressions) 的前两项是有符号 32 位增益，第三项是无符号 32 位受保护项退步计数。前两项在主机加上 2 的 31 次方，保持整数次序并将域平移到 0 至 2 的 32 次方减一。三个参数经 u64 ABI 传给 pair_pass3，HIA 均用带检查的减法核验上限。增益编码严格大于偏置才为正。两个正增益均成立且退步为零时返回 1，其他合法输入返回 0。原始导出符号接收的是已平移的两个编码值。

主机先核验输入，避免非法原始调用导致进程终止。原生算子返回的是数值判据。数据独立性、保护集合的完整性、识别真值、派生效用与参数装载权限均不在判据之内。

## 编译与证明范围

按[前一组 HIA 实验](../hia_feedback/README_ZH.md)的格式保留合约、配置、构建与验证结果。服务只接收本目录内两个标量程序和合成数字工作负载，未提交词表、任务语句或用户数据。以下步骤均使用对应操作返回的精确不可变引用。

1. 用 hia_describe 和 hia_read 核对目录、Core、算子与验证请求约定。通过 hia_artifact 保留每个 Core、对应工作负载、OBJECTIVE.json 和 COST_POLICY.json 的原始 UTF-8 字节。每个算子另建 hia_context，初始基准为空，预算见回执。
2. hia_candidate 以 core-json 导入。hia_verify 选 core，基准与候选设为同一候选，要求 core_admission 和 behavior_equivalence。后者只证明同一规范 Core 的自反等价。
3. hia_emit 用 canonical、shared 及上一步回执，产生两个各 13,720 字节的 ELF。没有 LLVM 生成或外部汇编器，使用了链接器。hia_verify 选 native_artifact，同时绑定构建回执与最终 ELF，要求 encoding_check 和 lowering_refinement。两项均为 proved。
4. hia_evaluate 把各自的同一 ELF 作为基准和候选，附 Core 与原生验证回执。对应的 27 与 53 例均核对输入、函数名、VM 和原生返回或中止。基准与候选相同，结果均为 unchanged。没有证明编译优化收益或提速。

细化检查覆盖指定模型中的单个无符号、无环标量函数，关联明确的 Core、目标文件和最终 ELF。调用者约定可满足，四项违例查询均为 unsat，覆盖建模内存边界、SysV 栈与保存寄存器、达到终止状态、返回或中止及调用者字节一致性。需要符合 SysV AMD64 的调用者与至少 16 KiB 有效栈、已检查的加载权限和立即绑定到非返回 libc abort 的入口。依赖验证器、机器模型、Python 运行时与 Z3 实现。没有证明整个 HIA 语言、全部硬件语义、FFI 调用者、并发和侧信道，也没有证明 Python 宿主决策。源码与业务含义的对应由上面的直接推导及有限实测支持。

## 有限实测

| 检查 | 合并 | 三条件判定 |
|---|---:|---:|
| 官方工作负载正确返回 | 25 | 50 |
| 官方工作负载预期中止 | 2 | 3 |
| 本地 CPU 有效调用 | 20,440 | 12,295 |

[本地检查](check.py)另写了只解释这两个直线程序所用指令的整数参考。穷举 289 对权重和 4,913 个三元组，另验 17 个幂等输入及三个补丁的六种顺序。验收函数比对 245 个边界三元组和 12,000 个固定种子样本。35 个非法调用均在进入 FFI 前拒绝。正式工作负载的五个越界用例由服务隔离执行并观察到预期中止，本地只用参考解释器核对，避免主动中止复验进程。服务回执在这里保留为摘要及校验值，本地核验它们与文件的一致性，不重新运行服务端证明器。

在本目录使用 Linux x86-64 和 Python 3.12 标准库执行。

~~~sh
set -eo pipefail
python -B check.py | cmp - CHECK.json
~~~
