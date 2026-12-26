# 固定 keep_at / omit_at 实际入口

这是已冻结 core 250272b8034c477b5e1f1092836dc4b10841b15c 的单次薄外层。原14件不改；新运行只用固定 mean600、原两训练 context1059/205、同一 Q52 表。所有实际动作、普通宿主写入与 ref 仍由 Root 完成。

## 精确来源与运行次序

运行目录为 /home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/at_fixed_profile_source_v1，共37 payload 与两独立元数据。freeze.files 和 manifest.files 都恰为37 payload；SOURCE_FREEZE.json 与 SOURCE_MANIFEST.json 只在完整物化 map 中另列，不能混作 payload。新输出 at_fixed_profile_run_v1 只能由 runner create-only 创建。

入口完整读取15输入：原8 NPZ、两原 mean law、原 REWARD_RESULT 及原 canonical/reward 各 RESULT/MANIFEST。原两种历史准入函数逐字复用，只接受完整实际成功的固定输入。奖励原件中 groups 的 policy/index/identity 位于 result 子对象；新入口显式核六组实际 name/status/work 后，只取第2/3组的 result，不能假定 group 顶层有 policy。

全部30本地模块、Torch/NumPy、cp437 都在 Epoch.before 前导入。原14 critical、当前 libc/libm、两 Torch 虚拟单例源、完整加载文件/maps、共享 ReaderBook 首末门均原字保留。preflight 在这次 H 内执行；AUTH 不得预填为已发生。

只调用原 path_comparison_study.prepare 和 identity_pass，不调用其旧 run，也不运行旧 shared cases、reference tree、LP、训练或旧资格。原3模型都按固定18参数/3buffer加载、首末核查，但 root 固定选择 mean600。旧准备记录中的 reference/groups 仍为 not_run，不冒称额外模型调用。

新 study 一次执行27边界/拒例，再固定1080正叶。内嵌27 gate 未通过不进入完整 law；全部字级 gate 未通过不进入奖励。正常完成后先做原模型 identity_pass(after)，再 create-only 写 STUDY.json 并全字节读回。只有其真实 SHA 才能传给奖励核；该核另付一次认证 exp(-1440fee)，做300旧叶外包乘积，分别对 keep/omit 与原 mean 作两顶点同 μ 比较。无新逐叶 exp/log，物理未知费用不补0。

REWARD 成功写回后才做 Epoch.after 与所有 source/input 首末读回。若前面失败，已准备模型仍尝试一次 after 身份；已尝试过的 after 不重复，避免把合法六次身份账扩成第三遍。成功/失败的第一错误、指定拒绝、每调用 work、数值不符及有理工作都保留。

## 输出与失败

正常输出恰为 STUDY.json、REWARD.json、RESULT.json、MANIFEST.json。STUDY 保存1107条调用及四份320-slot law；每份仅270正叶真实执行，50零TI槽明确未执行。REWARD 保存新因子收据、完整四列叶奖励与同 μ 比较。RESULT 保存准备/历史/Epoch/source/input/全部IO及两科学阶段摘要；不重复巨大的 STUDY。

对已经尝试写入的 STUDY/REWARD 不换名、不覆盖、不再重放。未写过的 partial 在收尾时按原 writer 保存。最后写 RESULT/MANIFEST 失败时，原 FINALIZATION_FAILED 分支保留已验证文件、输出尝试和首错；晚于读回 deadline 的失败文件可能仅写出但未验证，不能被称为成功原件。H/完整标准输出仍是独立终态证据。

程序成功只表示固定执行与证据闭合，不要求有利的四门结果。比较负面或 unresolved 仍原样输出。两已知训练 context、已条件指定的票与固定线性 MAC profile 不证明部署均匀抽样、全P1078/C512、未暴露外域、总物理费、decoder 或原目录全局最优。

## 原外层差量

唯一新的执行代码为 run_at_profile.py：原 run_shared_ti.py 的11 hunks +108/-37，checked/closed_prior/admit_history 三函数逐字不变。其余29旧文件、5 core Py/数字 helper及 INPUT_PLAN均原字复用。没有新 Owner/调度器/子进程。

时间按 Root 已授权600/480/540秒；内存2GiB、CPU100。named read 保留原192次/32MiB，正常110次，AUTH取65536极值时总预约30738864B。Epoch 保留原2GiB全局账及各reader局部门。新输出单件 STUDY14MiB/REWARD8MiB/RESULT6MiB，仍在总32MiB内；紧急预留由原64KiB明确变为1MiB，attempt/readback各16不变。此处仅分配既定输出容量，没有扩大总帽。

## Root 固化步骤

先按 MATERIALIZATION_MAP 建39固定普通单链接源并完整SHA/内容回读；对 INPUT_MATERIALIZATION 的14已有路径只读核pin，对唯一新 reward 输入路径按已接受9原分片 create-only 恢复。不得采样、训练、改原数据或重取新模型。

正常分支发表/源审核和两历史实际材料审核完成后，仅填写 AUTH.template 的两个 review 标志与 source_publication，并计算实际 AUTH SHA，替换 REQUESTS 中唯一 SHA 占位。模板的 false/null 是刻意不可派状态；实际 preflight 必须由入口自己完成。单一稳定 idempotency key、无自动重试。

本交付的 Python/资格/模型/exp/H 均未执行；只做 source 字符串差分、已有 JSON 字段投影、整数预算和 immutable 全文回读。运行用时间和内存实际值仍未知。

## FIX01 元数据后继

原请求把预算对象插值为 `[object Object]`；原 EXECUTION_PLAN.output、AUTH.output、map.output_root 与交付索引 output_root 同样误用了预算对象。本后继仅将这些路径字段设为固定 at_fixed_profile_run_v1，连同派生 pin/总字节重算。预算仍由 BUDGET 与原代码固定，不放宽任何帽。36 个非 plan payload（包括全部 Python）逐字不变；39 个物化成员中仅 plan 和两份元数据变化。旧全部 immutable 原件保留且未执行。
