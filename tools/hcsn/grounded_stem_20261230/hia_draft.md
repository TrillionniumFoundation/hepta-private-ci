# 一个时间草稿的 HIA V9 状态机

一个当前服务、一个分钟值、一个待答标志，共有 **2,881 个可达且两两可分的状态**。单次确认可以输出一个分钟提议，返回状态随即清空。系统提问本身不代表用户授权。所有输入均为自制事件。没有读取对话语料，没有设备调用，也没有真实执行回执。

## Python 与 HIA 接口

`hia_draft.py` 可单独导入。纯 Python 路径只依赖标准库。使用 VM 时才加载 `hepta.hia_program`。服务标识由前端管理，每次切换服务必须先输入 `switch`。事件名、分钟提取、来源身份、用户是否真正授权都由前端负责。

```python
from hia_draft import EMPTY, decode, step, vm_step, vm_steps

state, proposal = step(EMPTY, "draft", 0)
state, proposal = vm_step(state, "ask", 0)
assert decode(state) == (0, True)
state, proposal = vm_step(state, "yes")
assert state == EMPTY and proposal == 0
assert vm_steps(state, [("receipt_fail", None), ("yes", None)]) == [(0, None), (0, None)]
```

`step(state, event, minute=None)` 和 `vm_step` 同型，返回 `(next_state, proposed_minute_or_None)`。判断提议应使用 `proposal is not None`，午夜为整数 0。`vm_steps` 接收一串二元组，返回每步输出。它仅用于重放已知事件，不能预知外部动作的回执。调用者必须在发出提议前保存新状态。

| 编号 | 事件 | 分钟要求 | 迁移与输出 |
|---:|---|---|---|
| 0 | draft | 必须 | 创建或覆盖草稿并解除待答标志 |
| 1 | ask | 可省 | 仅明确的授权提问可使用。有草稿且省略分钟或同刻时置待答。异刻保留旧值但解除待答 |
| 2 | yes | 可省 | 已待答且省略分钟或同刻时输出旧分钟并清空。异刻更新已有草稿且解除待答。无草稿无输出 |
| 3 | repeat | 必须 | 没有明确肯定的同刻复述或新时刻改口。只更新已有草稿并解除待答 |
| 4 | reject | 不传 | 保留草稿，解除待答 |
| 5 | cancel | 不传 | 清空 |
| 6 | switch | 不传 | 清空，前端另行切换当前服务 |
| 7 | idle | 不传 | 其他消息，保留草稿并解除待答 |
| 8 | receipt_ok | 不传 | 无提议，不新建草稿，解除待答 |
| 9 | receipt_fail | 不传 | 同上。禁止自动重试 |

仅 `draft` 能从空状态建立草稿。`repeat` 与 `yes` 的区别由明确肯定与否决定。用户拒绝整个草稿时应由前端明确发出 `cancel`。消息冲突或无法确定意图时不能猜测成 `yes`。应优先发送明确的取消、切换或无授权事件。纯函数对非法类型、未知事件、越界和分钟要求不符抛出异常，不会替调用者改变其保存的状态。

独立 VM 模块使用 `graph()`。嵌入已有 HIA V9 图时，将 `functions("memory")` 的返回函数并入当前模块的函数列表，调用 `memory_turn(state, event_id, minute_or_1440)`。输入与输出为 i64，缺省分钟和无提议统一为 1440。原始 VM 非法数据触发边界陷阱。另建模块的午夜提议已经验证。`event_code` 将 Python 事件转为两个整数。批处理和连续处理共用与单步完全相同的转移函数。

## 充分性、最小性与一次消费

状态 0 为空。其他状态编码为 $s=1+2m+b$，分钟 $0\le m<1440$，$b$ 表示最近一次成功匹配的明确提问尚待回复。所有结果都在 $0\ldots2880$。只有 `ask` 能置位，任何其他合法事件都会消去该位。因而一次提议要求紧邻之前的有效提问和当前同意，且显式给定的分钟不能矛盾。成功输出使状态归零。之后的失败回执、再次同意、再次提问都不能从空恢复。需要新的草稿、匹配提问和同意。

每个分钟都能由空状态经一次写入到达，随后无分钟提问到达其待答状态。对任意两个前缀考虑两种共同后续，分别是直接 `yes`，或 `ask` 后 `yes`。写 $\bot$ 表示无提议，空状态的后续输出对为 $(\bot,\bot)$，未提问的分钟为 $(\bot,m)$，已提问的分钟为 $(m,m)$。这 2,881 对均不重复，故没有外部可读记忆的确定性在线实现至少需要 12 位。该下界只针对这一服务与事件契约。HIA 实际传递一个 i64，调用者的版本和并发控制另计。

**纯函数没有防止调用者回放旧值的能力。** 将同一个已提问的旧状态两次送进 `vm_step`，会两次得到相同提议。需要共享进程内消费时可选 `hia_draft_owner.DraftOwner`。它在同一把锁下核对调用者提供的快照对象、运行 VM、替换为新快照，再返回结果。即使状态数值后来相同，旧快照仍然无效。非法请求或 VM 失败使当前封装实例清空。示例只处理逻辑提议。

```python
from hia_draft_owner import DraftOwner

owner = DraftOwner()
token = owner.snapshot()
token, _ = owner.advance(token, "draft", 719)
token, _ = owner.advance(token, "ask", 719)
token, proposal = owner.advance(token, "yes")
assert proposal == 719 and token.state == 0
token, _ = owner.advance(token, "receipt_fail")
token, proposal = owner.advance(token, "yes")
assert proposal is None
```

对 0、719、1439 分钟分别用 8 线程同时确认同一快照，每组只有一个线程得到提议，另外七个收到 `StaleDraft`。回执失败后重试均无提议，经新一轮草稿和授权才成功。也验证了相同数值恢复后的旧快照拒绝。封装只用于可信单进程。它没有跨重启事务、跨进程互斥、回执归属认证或设备端幂等能力，不能推断外部动作恰好执行一次。

## 覆盖范围和测量

合法输入共 $4\times1440+8=5768$ 种。Python 枚举全部 $2881\times5768=16617608$ 个具体组合，与另写的判定表逐项核对。只有 2,880 项输出提议，即每个已提问状态的无分钟同意和同刻同意。该核对耗时 8.045 秒。

VM 利用分钟置换对称性。对任意分钟排列，同时重命名状态内的分钟和输入分钟，空值标志及待答位保持不变。检查只涉及有无时间及是否相等，输出只复制旧分钟、新分钟或空值，故重命名与转移可交换。所有内部算式均在 i64 范围内。给定非空状态后固定它的旧分钟，所有不同分钟仍可任意互换。因而每个非空状态有 16 个输入类别，空状态有 12 个。真实 VM 对每一类各跑一个代表，另跑 1,439 个首次写入，覆盖从空写入每一分钟。完整 16,617,608 个具体组合的逐项执行在 Python 完成。

| 项目 | 实际输入事件 | VM 调用 | 尾部填充 | VM 步数 | 实测秒 |
|---|---:|---:|---:|---:|---:|
| 独立状态和类别 | 47531 | 186 | 85 | 3714420 | 7.251 |
| 连续状态传递 | 70333 | 1099 | 3 | 5488406 | 11.631 |

每个混合周期包括拒绝、异刻提问、复述、纠正、取消、切换、消费、失败重试与重新提议。对全部分钟各跑一遍后继续 4,093 个确定性混合事件。连续批次仅将上一个 VM 批次最后实际状态传入下一批，未注入参考结果。全部 70,333 个状态与提议逐项相同，共 5,763 个逻辑提议。另有 62 个 VM 边界陷阱、20 次 Python 入口拒绝和 0、1、63、64、65、257 长度的公开流式接口验证。填充从不计入事件数。

单步规范程序 7,281 字节。批宽 256 的独立程序 94,074 字节，连续 64 步程序 24,997 字节。合法批步数为 $2+78B$。时间为单调时钟下的调用循环，包含宿主组织、入口重验和输出合并，未含首次编译或外部 I/O。

## 复算

Linux CPU，CPython 3.14.4，标准库和冻结 26 个原版 HIA V9 文件。无训练、GPU 或外部输入。仓库根目录下将 `VM` 指向已固定的 HIA 源目录。标准库核验只复算参考状态和既有回执。后两项实际运行 VM，重测时间会变化。

```bash
D="$PWD/tools/hcsn/grounded_stem_20261230"
export PYTHONPATH="$VM:$D:$PWD"
(cd "$D" && sha256sum -c hia_draft.sha256)
python -B -S -W error "$D/hia_draft_verify.py"
job=$(mktemp -d)
python -B -S -W error "$D/hia_draft_eval.py" "$D/hia-vm-sources.sha256" > "$job/results.json"
python -B -S -W error "$D/hia_draft_owner.py" > "$job/owner.json"
```
