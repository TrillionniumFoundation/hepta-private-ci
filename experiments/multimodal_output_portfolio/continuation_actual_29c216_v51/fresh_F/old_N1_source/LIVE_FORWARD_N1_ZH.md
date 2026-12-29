# 新 fresh F 原件 → 一步真实惰性生成

本独立版本继承 df047137 的 N1 数值、费用、sampler、typed 保全和绝对资源限制。旧 df047137 不变。新固定 forward 来源为 MF `544fbf26137484340e58b8fb0bebd924fb29e141feb4e231a7e039891037a45f`，其 normal 必须来自新的 `ndu-live-encoder-forward-29c21622-v1` 根和新 key；不能把 08d 旧 F 改标签后输入。

## 实际调用边界

该流水线是两个明确的进程。第一进程在原 02 或 03 媒体上重新执行四个 foundation forward 和原共享 W/pooling，共12调用、42 captures、44 frames；输出新的 actual 票据。第二进程先完整准入这一新 F 的 normal、receipt、source、whole ZIP、typed store、raw/packet/embedding 关系，再执行本版本 N1。第二进程自身的 foundation 调用仍是0，前驱的4次应独立计费，不能只报第二进程墙钟作为端到端成本。

真正的新数据计算是新 F 返回的四个 unit-F32 embedding，以及 N1 重新执行的 input→初始场→common4→actor→event→至多一个 conditional candidate→codec。输入媒体首次仍固定在已准入 02/03，不声称新媒体覆盖。共享 W 与 foundation weights 不更新。没有新的自然质量 PASS、无 target/cost evaluator/梯度调用。

## 保持的门

`ld_sources.py` 原字调用原58b6 `eg_sources.configure`，新 forward 的19算法/helper/source-pins及 ep_entry/ep_environment 都与其参考字节相同，无白名单扩展。新 provider 控制由独立完整 manifest 准入。

`ld_origin.admit_one` 仍首先调用真实新 provider 的 `completed_unit`；只有完整成功 normal/receipt/source/档和原 typed 门均通过才有 packet 和 embedding。所有 actual 槽位未发生前保持 null。本版本只更改 origin 叙述和固定来源常量，不把新 F 的 metadata plan 当实际完成。

`ld_step.py`、`ld_budget.py`、`ld_retention.py`、`ld_io.py`、`ld_sources.py`、`BUILD_BINDING.py` 原字。SOURCE delta 的其它变化是新 profile/key、结果中区分旧F复用与新前驱F，以及空 actual 模板。物理400维、raw/output独立carry、Stop、单mask candidate和 typed alias 门均继承。

## 精确范围

第一文本槽的位置由 input 的 missing-mask 预先确定，是待补槽；原 compose 只填 missing 并保留 observed 内容。它不修改已观察字符。其余槽仍采用原codec。本一步并非完整94槽递归文本解码。

固定 entropy words 是可复核资格输入，不是随机性证据；os_urandom 分支如被 root 明确选择也只报告真实读取，不给出随机性质量证明。

同一 fresh-F 原件可被读取，不产生旧08d→新MF伪装；本包也不提供全局一次消费登记。根当前最小资格选择一行一次新F、一次新N1，各自唯一key/output，保留全部真实成本。

## Owner 与后续递归

本版本的 owner 仍是完整原checkpoint恢复的不可变 base/actuator/kernel/critic，return 前再次核 identity；它不是 Agentd runtime owner。结果保持 `owner_commit_performed=false`、`weight_updates=0`。

N1 返回完整 selected physical state、raws、outputs、parent/flow/physical identity 与 typed ACK。后续递归必须另定义当前 parent 的输入合同、remaining budget/clock、已消耗 RNG words 的 journal、连续 predecessor 与最终 commit；不能循环调用现 N1 并把重新 prepare_root 当状态延续。root-entry 的状态装载、currentness、规范费用与实际CPU/IO须分别保留。具体已有 API 和未接通项见 source-external `OWNER_AND_RECURSION_GAPS_ZH.md`。

本包 author 只有源读、差分、hash、AST/compile对象生成和封包；0模型、0N1、0sampler资格、0H、0ref写。
