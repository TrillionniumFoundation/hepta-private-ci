# Robust96 最终端点装配：独立源码审计 v1

## 结论

**当前候选存在确定阻断 F1，不应执行科学阶段。** 父端仍复用只接受旧计划 schema 的 `e96_saved_outputs.py`，而新冻结计划使用另一 schema。正常 child 完成后也会在父复核入口拒绝。这是静态确定的调度合同错误，不是一次已发生的科学运行失败。

Root 已收到 F1，并确认本版 assembly、metadata、state qualification、prelaunch、science 均未派发。本审阅不把任何旧资格、实际 word H0 或 24 个 word 合格结果写成新物理端点通过。

除 F1 外，在下述实际阅读范围内未发现第二处确定阻断。此结论不能替代修订源审阅、同一最终冻结源上的 10 项资格、真实父子执行和实际 H 收尾。

## 1. 读取身份与方法

候选根：

`/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_endpoint_assembly_review_v1`

SOURCE_MANIFEST.json：2953 B，SHA256 `346501e3a320e77feae06aea21b250cb35b7e321fc89949d8d27c9f484fc8202`。

完整读取候选 24 件、177596 B，并按清单核全部 payload。另完整读取父源与相关依赖 21 件、147793 B；45 个不同路径合计 325389 B 均再次全文读取，首末内容、长度、SHA256 相同。独立来源身份在 READ_IDENTITIES.json。

五个变更 Python 的 13 个 patch hunk 已从实际父源按行精确重构，合计 +122/−62；所得新字节与候选整文件相同。原 helper、bootstrap、prelaunch、run_once、collect_once 五件逐字未变。检查只处理文本与整数清单，不执行或导入任何候选，不作 AST、模型、AD、LP、word 形成、NPZ、exp/log 或 H/Git 调用。

另复用本代理此前对 core、state、admission、state qualification 的完整独审；映射中的 17 个相关目标与当时全文读取的固定字节一致。没有再次读取 934735 B word RESULT 或旧 115/20 资格的大结果，也没有把这些原件的本次独立数值重核声称为已完成。

## 2. F1：父端路由仍只接受旧 schema

精确来源：

`/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/endpoint_parent_review_v1/e96_saved_outputs.py`

585 B，SHA256 `e8ed857ab1c0bdd574ffb3f6aa3d276e903bd7e7da3f0a26364933583b9a3d6e`。

MATERIALIZATION_MAP.json 将它原样映到新树的 `execution/e96_saved_outputs.py`。其入口：

```python
def check(boot,output,plan,phase,root):
    boot.need(phase=="science" and plan["schema"]=="hepta.e96.finite-backtrack-work.v1",
              "only_fixed_mixed96_actual_science")
```

新 WORK_PLAN.proposed.json 与 contract.plans 要求的是：

`hepta.e96.robust-vertex-finite-backtrack-work.v1`

正常调用路径是 `collect_once.main → gate.select 得到 science plan → load(e96_saved_outputs) → closed.check(boot, output, plan, phase, root)`。collect_once 的 125、134 行实际加载该文件并传入当前 plan；没有转换回旧 schema 的步骤。因此这个 guard 的两个 schema 字符串不相等，必定在加载实际独立父检查器之前抛出 `only_fixed_mixed96_actual_science`。

后果不是放过错误结果，而是在已花费 child 科学工作之后阻断父复核和成功收尾。修复应在独立新修订精确更新此分派模块的 schema 与用途说明，绑定新整文件 SHA/映射/清单；保持 science-only、原独立 interval 原语和 e96_backtrack_saved.check 的调用参数。不能同时放行两种 schema、删除入口门或直接信任 child 的 passed。

## 3. 相邻映射与旧门检查

相对原 assembly map，新 external 共有 95 件：78 件不变、13 件变更、4 件新增，并移除旧 MIXED_INPUTS。13 变更及 4 新增均与已独审 core/state/admission/qualification 的实际 pin 一致。local 映射仍 11 件；再加 ACTUAL_PREREQUISITES 与 E96_REVIEW_SOURCE，共 108 个唯一目标。

原 24 项机械映射和 8 项严格机械映射均与本次目标字节 pin 对齐，且不覆盖这 13 个实际变更目标。原 115 资格只绑定明确列出的 64 个未变目标；原 mixed20 只绑定 9 个未变 helper。两项旧资格没有被扩成新 Search/cache/父检查器的资格。

相邻已审 Python 的旧 work-schema、旧 MIXED_INPUTS、固定三 origin 等入口检查未发现另一处同类必拒。旧科学 schema 文本出现在旧资格证据消费处时仍有其原来源意义；未将所有旧字符串机械替换。F1 的旧路由 guard 是实际新调用链上的例外。

新装配只读 70 件外部已保存 word/checkpoint/role 文档的索引，既不复制旧 104 件候选数据，也不在装配阶段重做 word 数值核验。实际 child 和 parent 各自由 e96_endpoint_inputs 完整两遍读取并验证 70 件、63 个 word 原件与全部 54 API 配对；正常各 144 读、29070898 B，仍受 256 调用/32 MiB 门约束。

## 4. 同源资格与发布合同

新 10 项状态资格在 metadata 生成最终 SOURCE_FREEZE 后执行。外部正常 publication receipt 才加入真实 qualification H 与 RESULT，gate.state_check 要求：

- H 为实际退出 0 且 complete/durable/terminal_confirmed/stdout_eof/stderr_eof 均真；
- RESULT 的 SOURCE_FREEZE SHA 与当前自身 SHA 相同；
- RESULT.source_files 等于 freeze.files；这里是 109 个成员，SOURCE_FREEZE 自身另外绑定，实际树共 110 件；
- 完整 10 名称顺序与全部 passed、固定 runtime 身份相同；
- 模型、AD、LP、NPZ、原输入、真实 endpoint、exp/log 调用全部明确为 0；
- 合成统计不冒称实际模型/数组/Dense 工作，physical_acceptance_proved 必须为 false。

这避免把未来 H 写进被冻结源而形成循环绑定。原 12 项 word 资格、实际 54 API、旧 115/20 的身份和适用范围分别消费。实际 word 合格只准许进入物理候选，不证明其五门通过。

新 ASSEMBLY_ZH 对 `reserved_then_failure` 作了明确范围纠正：该例只调用真实 Search；相关数组/工作量为合成夹具。没有将它表述为真实模型、NPZ 或父 row 逐叶执行。

## 5. 五门、选择与缓存费用

核心、状态、来源模块沿已独审字节装配：固定 3 seeds × 8 个 k，k-major 顺序；word rejected、unresolved 与实际 trial rejection 区分。每 seed 首个实际五门通过才停止，之后明确 not_run_after_first_accept；资源失败保持 incomplete，已产生的选择在全局未闭合时仍是 provisional。

五门仍是实际 root CE 严格改善、mean quality 非减、mean pixel 非增、实际 full96 预测的四分之一 Armijo、mean selected-path MAC 非增。完整 512 行 cheap 门先算；被 cheap 拒绝时未运行的 CE/Armijo 保持 None/not_evaluated。没有增删或放宽这些门，也未使用 USPS 选择候选。

origin 集合按实际 started seeds 为 0–3。origin 只有完整 512 行、16 卷、必要文件关闭及角色/observer 恢复后才能 ready；hit 仍完整核原物理字节来源并重新计算当前 law/cheap/CE。父端独立 refold origins/hits、参数复制、cache IO 和真实物理工作。0 trial 不意味着所有准入/模型载入费用都是 0。

新 epsilon=1/512 robust 诊断未在这次 endpoint 内运行，也未成为第六项选点门；保存完整逐行依据供独立后处理。当前 word 的一阶严格参考结论不能替代非线性 q+ 的五项实测门。

## 6. runtime、owner 与收尾

恢复 runtime 使用显式 recovered_runtime，不改旧 legacy_gate 的 nlink=3 常量。新 profile 要求 libc10 原科学字节 SHA、已保存恢复 H0/RESULT、实际新 inode/uid/gid/mode/mtime/ctime 与 nlink=1，并拒绝假装恢复原三硬链拓扑；其余 runtime 字节和链接规则保持。

Owner 原字节未变：PID 来自 Popen，未回收 leader 的 group/session/namespace 核验，固定一次组信号，实际 wait，最终 ECHILD 且无 observed 子代。它不以猜测 PID 或缺失目录宣称收尾。此处只审实现，未观察任何新进程。

collect_once 仍要求 child 真实退出 0、来源/输入/runtime 首末同、独立 saved refold、动态完整 expected 输出集合、最终大小/期限等门。最终库存用显式 expected 集合长度，未复用历史固定 +10 计数。主错误、cleanup 与 IO 错误分别保留；若写出的 RESULT 早于末尾门，实际 H 非 0 仍不能被该 RESULT 的 passed 覆盖。F1 恰阻断进入正常父 refold，应在任何科学 dispatch 前修好。

## 7. 预算与发布分组

只做清单算术复核，未执行这些工作：

| 项目 | 静态上界 |
|---|---:|
| 外部源 | 95 件 / 709840 B |
| local payload | 11 件 / 73923 B |
| 两个生成小件含预留后冻结 payload | 108 件 / 914835 B |
| 装配读取 | 396 调用 / 14253752 B 预留 |
| 装配总写入 | 1570195 B |
| metadata 后冻结树 | 110 件 / 1242515 B 上界 |

原装配 768 读/32 MiB 读预留/8 MiB 写上限仍在；不是把静态上界当实际 IO。child/owner/final/H 时限仍 2400/2640/2990/3000 秒，H 2 GiB/CPU200；科学输出 4 GiB，start free 6 GiB、keep free 256 MiB。装配、metadata、资格和科学分别使用新 owned 输出/cache，不覆盖旧失败。

五个源发布组的真实文件行数为 463、410、345、493、441，均小于 500；F1 修订后需要重新算实际清单和分组，不沿用旧数字冒充新版本。

## 8. 可采纳范围

本文件保存的是源码层阻断及限定审阅证据。旧候选、F1、旧负结果、旧 missing TRACE、各项实际资格的原身份均应保留。新版本必须先固定新路由字节，再由 Root 完成正常发布、装配/metadata、同源 10 项资格及剩余真实门；此报告不授权任何执行或改变原科学验收。
