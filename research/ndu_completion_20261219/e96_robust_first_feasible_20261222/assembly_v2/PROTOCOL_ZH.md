# Robust first-feasible：请求解释器与新输出目录最小修订 v2

## 结论与范围

本修订只修正请求接线。原科学算法、五门与新增四门、512 输入、96 字、原八槽、10 个历史槽、最多14 个新槽、32 例资格及全部科学资源上限不变。新目录是独立输出命名空间，不是新的物理运行 epoch。

- 新源码根：`/home/qian-qi/.cache/ndu-e96-robust-first-feasible-source-282018167c22-v1/assembly_review_v2`。
- 新输出根：`/home/qian-qi/.cache/ndu-e96-robust-first-feasible-runtime-282018167c22-v2`。
- 旧源码、旧装配133件、旧 SOURCE_PLAN、旧 metadata 失败原件全部保留；本交付没有运行任何候选、AST、H、资格、模型、Native、SMT 或 Git。

## 原实际失败与确定根因

Root 报告 byte assembly H `1a2aae231a3-d253-221b7` 退出0，133件、407次 Book 读。完整实际 SOURCE_PLAN 为25973 B，SHA `2405b6be4da9599c9a6a9e9aed021216ad0eb23211e806467f811e0f733db9c1`。其133成员逐项与原 map 相等，locations 与原 LOCATIONS、科学计划与原 WORK_PLAN 均完整相等。

随后 metadata H `1a2aae36bf2-d253-221ea` 退出1，Root 已取得完整1618/0字节双EOF。已全文读取的 RESULT 为1687 B / `e7136c743104b952bd71f3d739f580d80dddb0cb37353f353098c801950c6df9`；MANIFEST 为107 B / `f7f0aca9149d1eeb30ffee68efac53b8dc9383cc0de5a794e1a2a684fb937036`。首错是 `same_explicit_physical_epoch`；原记录的 arrays_decoded、scientific_imports、model_calls 都为0。异常已保留7次打开、24次读取、11705751预留字节、11705737已返回字节及空 cleanup_errors，不能将这次失败改成通过。

原请求选择了 `/usr/bin/python3.14`。固定 `execution/RUNTIME.json` 却声明下列物理解释器；`recovered_runtime.py:186–191` 同时核其与 `sys.executable` 相等，以及 `sys.prefix == sys.exec_prefix == VENV`、完整版本、14个原实际文件记录。即使两个可执行文件具有相同程序字节，也不能替代路径、前缀及完整 epoch 合同。

## 五请求的实际解释器与消费者

物理解释器 P 的完整路径：`/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1/venv/bin/python`。
标准库解释器 S 的完整路径：`/usr/bin/python3.14`。
五个请求的 cwd 均为 `/home/qian-qi/.cache`。精确、完整 argv 与所有 limits 位于 `REQUESTS.proposed.json`；这里只解释其消费关系。

| 请求 | executable | 实际入口 | 完整 argv 的关键约束 |
|---|---|---|---|
| byte_assembly | S | 新源码根 `assemble_successor.py` | `-I -S -B`；只固定新 map SHA；创建新根中的 frozen_v1、assembly_v1、SOURCE_PLAN |
| metadata | P | 新 frozen_v1 的 `execution/prepare_identity.py` | `-I -S -B -X pycache_prefix=...`；root/plan/output/cache 与新 LOCATIONS 一致；plan SHA 必须来自本次实际装配 |
| new32_finite_qualification | S | 同新树 `qualification/robust_boundaries.py` | 同隔离标志；manifest SHA 必须是本次完整 SOURCE_FREEZE；固定原 RUNTIME_BINDINGS SHA |
| prelaunch | P | 同新树 `execution/prelaunch.py` | 同隔离标志；固定本次 freeze、正常发布 commit、PUBLICATION 原文 SHA、science phase 与新的预检输出/cache |
| science | P | 同新树 `execution/collect_once.py` | 同隔离标志；同次发布与 freeze；新的 outer output/cache；原 owner/child 预算不变 |

已完整读取五入口及其实际下游代码，具体整文件 pin 在 SOURCE_BINDINGS。
metadata 在 prepare_identity.py:55 首次调用原 runtime_check；不更改它的门。
prelaunch 的两次 gate.snapshot 均经过同一原物理检查。
collect_once 在 child 启动前先作 gate.snapshot，随后以 `sys.executable` 构造 `run_once.py` 的真实子请求；修正外层 P 后子进程继承 P，无额外解释器选择。
run_once 在科学导入前及收尾仍经过 gate.snapshot；它只加入原固定 runtime_extra.SITE。来源、完整703成员检查及原14关键文件检查继续由原代码执行。
32例的 robust_boundaries.py:46 则核 `RUNTIME_BINDINGS.interpreter == Path(sys.executable).resolve()`；该27507 B / `990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e` 原 profile 固定 S，不能随三个物理请求一起替换。

## 最小源码与元数据变化

133个 canonical payload 中，132件的来源路径、长度及 SHA 完整相同。唯一 payload 差异是 LOCATIONS.proposed.json 的10个输出路径把 runtime-v1 改成 runtime-v2；其1159 B长度不变。完整 WORK_PLAN、contract、gate、recovered_runtime、科学 child/parent、资格源码和原运行 profile 均保持原字节。

装配入口只有 SOURCE 与 RUNTIME 两个字面路径变动。REVISION_02.patch 给出入口和 LOCATIONS 的完整行差分。MECHANICAL_REPLACEMENTS.json 给出另外 map、五请求、发布模板、预算的精确有序替换及原/新完整 SHA；每一项均已用原全文机械重构，未作隐式格式化或算法改写。

原 full_contract 的 LOCATIONS 仍保留为历史提案；新 MATERIALIZATION_MAP 显式仅将该成员绑定本修订副本。原实际 SOURCE_PLAN 仅用作来源与132不变项比对，不能将其 SHA 填入新的 metadata 请求。

必须使用新输出根：原 metadata 已创建输出与 cache，原 prepare_identity 还要求 args.output/cache 与 plan.locations 完全相同。修订不复用失败输出、不绕过 create-only，也不更改旧 plan。

## 预算与后续实际证据

五请求 limits 与原版本逐字段、完整字节表示相同。装配仍为133输入、135个 metadata 后文件、407次 Book 读、768次/32MiB读帽、8MiB总写帽、45/55/60秒、256MiB与CPU100。仅 map 增加2 B，因此两遍 map 的预留上界从4332793变为4332797 B，原帽不变。总写上界6291371 B不变。

metadata 保持90秒/256MiB；32例保持120秒H与100秒内部/256MiB；prelaunch 保持90秒H与30秒内部/256MiB。
science 保持 child2400、owner2640、final2990、H3000秒，2GiB内存、CPU200、4GiB输出、起始6GiB空闲及256MiB保留；原leader/adopted收尾各5秒。没有延长旧H或给失败续时。

Root 先审核并正常发表本修订，再独占派发五个新的固定 key。每步失败即停止；没有自动重试/换key逻辑。后续值仍为空：新 SOURCE_PLAN SHA、新 SOURCE_FREEZE、完整正常ref commit/字节回读、真实32例 RESULT/H、PUBLICATION SHA。不能提前填通过。
本次 metadata 必须按原代码真实读取当前同一 epoch，产生新的自然 stat RUNTIME_EXTRA 并首末核等；这不是重新抽样或替换原物理 profile。若原门因真实环境变化拒绝，应保留失败，不得补造新 profile。
任何未来文件里的 passed=true 仍不能代替 Root 实际整数H退出0、complete/durable/terminal_confirmed、完整两流及双EOF。
