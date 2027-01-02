# Guard48 R2：原 runner 返回保全与 prepared-case 契约

## 1. 修复事实与范围

R1 的两次目标编译和两批共 96 个 VM 病例已有 Root 的实际返回记录。随后 native runner 的 profile 入口因 FORTY_EIGHT_FIXED_CALLS 拒绝：旧观察器把 native cases 逐字比作原 planned cases，但官方服务会给所有 native case 加入 baseline VM 的 expected。R1 的 16 个 unsupported planned case 正确省略独立完整 expected，因此这两份列表必然不同。R1 仍为失败，既不重入 store，也不从失败摘要重建 VM 返回。

R2 仅修改观察器接线、新的返回保全模块、相关失败字段和 v2 namespace。原作者、48 例与 8 个 host 拒绝、Fraction 独立预期、SDK、Core 数学、open guard、spawn/reap、时间/CPU/内存/输出上限保持。源生成须在新身份中执行一次，并硬核 Core 等于 R1 的 331253 B / 2991c75c0234b3c5d4e07e2784ffd680b61f834beac018225b8e893632aae26d。该相等是未来成功条件，当前不声称已生成。

## 2. 正式源码依据

固定 Hepta commit 329f2fa161091262ae6f24bff91256a66047e4f5：

- hia_agent_service.py：243296 B / 14f626182dc44715b00cb706a48e9ece25ab54d93c146916ebbaf6988928c621。原 _value_observation 对 returned 取 status 和 values；其他状态只取 status；若有 buffers 则保留同 buffers。
- _hia_evaluate 先执行 baseline VM 与 candidate VM。原 declared expected 若存在则检查；随后比较每例的 value projection、first_trap 与 ledger.resources。每个正常 native prepared 对象严格为 function、arguments、expected 三项，expected 来自 baseline VM。
- hia_agent_runner.py：22432 B / 9fed1cd0b443723cf4dd9de28c966ed04929180b665d0abe343a814fdb2d5091。run_reference_batch 调用同 runner 的 reference 模式。native 对 declared expected 作完整观测相等检查。

包中保留逐行原字摘录及完整原件 descriptor；运行时仍核完整原服务/runner 文件。没有复制或替换 SDK helper；新模块从已冻结官方模块取得原函数对象，并核 module/name/co_filename 和完整服务 SHA。调用它不会调用 runner、VM 或 native。

## 3. 四个入口的顺序与保存

仅允许如下顺序：reference baseline、reference candidate、native baseline、native candidate。每一入口先递增 attempt，登记活跃 frame，再写 fsync 的 RUNNER_ENTRY_ATTEMPT；之后才检查 mode、48 例、函数顺序、warmup=0、repetitions=1 和具体 cases。拒绝也保留 attempt、原入参快照、活跃 frame 和 unknown，不能因为 accepted 计数未递增就称没有尝试或历史工作。

两 reference 入参必须等于原 planned 的完整规范 JSON。原 planned 中 32 个完整独立 expected 和 16 个 omitted expected 均不改。

每个原 runner 的 return 事件先记下实际观测到的 termination/count 字段，再把整个返回 Python 对象以规范 JSON 写入独占文件、fsync 并核 descriptor。任何 reference 投影都在完整返回保存之后。记录是实际返回对象的 JSON 序列化，不是子进程 stdout 原字、网络 wire 或 native 输出 buffer 原字。保存失败则失败闭合，已有 journal/前缀保留。

baseline 完整返回必须证明 started、returncode=0、termination_confirmed、reference report complete、48 完成和 48 returned 行。按原 helper 投影 48 行，复核原 32 个 declared expected，并构成全部 48 prepared 对象；函数、参数与顺序直接来自原 planned。保存 baseline descriptor 与 prepared 全列表。

candidate 完整返回同样先保存，再投影其 48 行。逐例比对 value、first_trap、ledger.resources 三项与 baseline，全部通过才保存 candidate 语义收据。

native 入口必须同时已有两份 VM 返回、prepared 列表、candidate 语义收据；它的整个 48-case 规范 JSON 必须等于保存的 baseline prepared 列表。没有删除、忽略或仅局部比较 expected。此检查发生在原 runner 函数体执行之前，不改变它的参数或返回。

## 4. 最终绑定与计数

实际 measurements 保存后，reference_runs 的两个完整对象和 native_runs.normal 的两个完整对象必须分别逐字等于独立保存的返回 JSON。随后原 check_measurements 原函数执行不变，继续要求 128 个独立完整输出哈希比较、192 个输入哈希比较、192 个 paired buffer identity 和 64 个 unsupported discard 观测。

新增成功计数固定为：4 entry attempts；reference/native 各 2；拒绝 0；4 return events；VM/native 各 2 完整快照；96 次原 helper 投影；32 次原 declared expected 比较；48 个 baseline prepared 对象的一个完整文件；48 对 candidate 语义比较；2 次 native 全列表比较。这些只是观察与 JSON/函数投影，不增加目标调用。

原目标成功计数仍为 2 compile、2×48 VM、2×48 native、0 warmup、repetitions=1。同一个实际 ELF 作 baseline/candidate；目标 unchanged 不是性能提升。计数缺失时仅保留明确的 attempts、accepted/planned、observed return、reported calls 和 fsynced snapshots，不用一项代替另一项。原 runner 的物理执行范围由原 journal、返回和外层终态共同约束；unknown 不自动重试。

## 5. unsupported 与独立算术预期

16 个 unsupported 病例没有独立完整 scratch 预期。它们从 baseline VM 得到的 expected 使原 SDK 可以正常完成 VM/native 有限差分检查，并不让该 expected 成为独立算术 oracle。原 check_observation 仍核返回值 2、输入完整哈希、输出长度；VM/native 完整 buffer 哈希必须一致；这些输出始终丢弃。不宣称它们 scratch 未写、不宣称已有独立完整 scratch 原字、更不宣称全输入域 refinement。

26 个 supported 算术例和 6 个格式哨兵例继续使用原 Fraction/字节独立预期；没有因修复 v1而删除、换例或放宽任何边界。实际输出 buffers 是哈希观测，不能把保存的 expected 原字当实际 native 原字。

## 6. 生命周期、权限和成本

原直接继承 audit、selector 拒绝、compiler/source/runtime closure、两个唯一 artifact leaf 和借用/独占 buffer ABI 全保留。新模块不会主动调用编译器或 runner，不创建 lease、不 adopt、不读取模型/真实字段、不运行 RNG/score/梯度。profile callback 仅观察原调用、写本任务新证据，未修改原 service 或调用参数。

原 240/244/245 秒、1 CPU、1 GiB 物理内存和 worker 虚拟 AS 4 GiB 上限不变。新保存/核对成本在这些原上限内，若不足则失败，不延长。单证据 8 MiB、总 64 MiB/4096 文件以及日志 65536 B 上限仍由原 owner终态检查。outer 权威 exit0与完整持久终态是成功必要条件。

字节运输采用另封的 compact wrapper：先在最多 5 秒内读取固定压缩 leaf、限定单 zlib frame 和精确原字/SHA，再执行同一新 namespace 的原 materializer（最多 20 秒，CPU15/16、AS256 MiB）。外部仍 25 秒。wrapper不生成作者/Core、不导入 SDK；失败保留现有目录，不覆盖或重新发起。

R1 的已发生成本单列保留，R2 计划成本是额外部分。没有完整端到端测量的项目保持 null；CPU、墙钟前缀和不同阶段成本不擅自相加。所有配置仍需真实新 metadata、独审和 Root admission；本包只有 source eligibility，不预签实际资格。
