# HIA 工作量准备器 v2：manifest 载荷数与物理文件总数的修复

## 结论

原准备源码 f49c8c24a3a071b875a1c5a437d3c8052e984663 将“125 个完整物理文件”误当成 manifest.files 的长度。固定 producer manifest 2be88623376e58fc8d0260402ff728e26cc74b46 实际列出 124 个载荷；顶层 ARTIFACT_MANIFEST.json 自身是第 125 个物理文件，不在自己的 files 数组内。这是准备器的计数语义错误，不是原 producer 缺失文件，也不是 HIA/native 数值失败。

ROOT 报告原实际任务 1a298cb0d66-d253-3af0 确定 exit 1，停在 `original complete file count`，15 个固定参考已完成、saved_local_records=0，Core/native/model 调用为零。本修订保留这一历史；作者没有重跑、重放或读取/修改旧运行目录。本报告中的失败状态来自 ROOT 的原始回报，作者尚未收到其单独失败原件 Git 针，不能冒称已独立收取那份终态。

唯一源码逻辑变化是把守卫改成：

```python
need(len(manifest["files"]) + 1 == received["producer"]["observed_file_count"] == 125,
     "original complete payload count plus manifest")
```

这同时固定了载荷数与已接收的总文件数。原完成标记、完整 SHA/bytes/Git 身份、名称唯一性、assessment 行和 checkpoint 行检查全部原样保留。新完整源码为 7d5e0b2e2a16b7ed9b4eebad76d77743d9539dbb，21863 B；反向还原这一处守卫后与旧源码逐字一致。没有改变数学菜单、参数、费用、域、舍入、资源限制或后续托管调用次数。

这是修订作者的静态自查和元数据检查；ROOT 负责独立全文审核与唯一实际调用。没有把作者自查标为独立执行通过。

## 1. 原始计数证据

| 项目 | 固定原件的实际字段 |
|---|---|
| producer manifest.files | 124 行 |
| producer manifest.payload_bytes | 209090011 B |
| 顶层 producer manifest 自身 | 15887 B |
| RECEIVER_INPUT.producer.observed_file_count | 125 |
| RECEIVER_INPUT.producer.observed_total_bytes | 209105898 B |
| 顶层 ARTIFACT_MANIFEST.json 是否在自己的 files 内 | 否 |
| lp_child/ARTIFACT_MANIFEST.json | 是另一个正常载荷，不得与顶层 manifest 混淆 |

上述文件数、字节数、集合与身份是本次允许的普通元数据核对。没有为核计数运行任何参考函数、求根、模型、解释器或 native 程序。

ROOT_RECEPTION 42e44bf0795ce7676421c8d5e733faa2bffb031a 明确绑定 RECEIVER_INPUT d990dd7e294ff6f1254d36f19fc1417e7d0f3b10。后者 producer.manifest 正是固定的 2be886…；原 producer_job 为 1a297365ad5-d253-2838，正常独立 receiver_job 为 1a29752be77-d253-29ad。这条身份链没有被新准备器另造替代。

## 2. 顺序检查失败点之后的字段

本次重新完整读取 8 个固定依赖并核 bytes、SHA256 和 Git blob 身份。对准备器之后真正访问的字段按源顺序作静态核对：

1. manifest 的 publication_complete 和 fixed_menu_completed 都为 true；所有 124 个载荷名称唯一，不能以改数值守卫放松完成状态。
2. assessments/lambda_1_2-train.json 的 bytes/SHA 与 ACTUAL_LOCAL_MENU.assessment 相同。checkpoints/lambda_1_2.f32le 的 3308492 B 与 d0827d… SHA 相同。
3. 历史 ROOT 接收的选中标签仍是 lambda_1_2，79/96、剩余 17 门、thetaF=null。它只是本次固定局部逆值来源，不能取代当前更晚研究状态。
4. 三个 law 均实际存在且 available=true；profile 都是 implicit_cubic_q8over9，terminal_source 精确为原 Q32 净收益说明。alpha=1/4、linear=9/8、cubic=1/64 的菜单保持原字。
5. 固定 root class 0 的 public SHA 与 contexts=[0] 相等；child group 0 的 public SHA、18 个 (context,leaf) 成员和 zero_reach=false 与菜单一致。没有以拆分 alias、删成员或重建新局部例子绕过准入。
6. 每个 local 真正拥有 values、weights 各 18 项，normalizer、mean、variance、rhs、value_interval，以及 inverse.grid_bits=80、inverse.comparisons=80、lower_polynomial、upper_polynomial。所有本轮读取的有理对字符串结构正确；没有缺字段的下一处 schema 冲突。
7. 此处只检查这些数值字段的存在、身份、完整列表及字符串形状。它们的精确约分、Q32 格点、均值/方差/CE、Q80 多项式端点、Q16 RNE 与 16 次参考比较仍由 ROOT 批准后的新准备调用实际检查。作者没有提前填 expected k 或宣称这部分已重新算过。
8. 当前 workload retained schema 支持 18 cases、warmup=0、repetitions=1；源码构造的 returned/values 形状与原 schema 一致。Core 依然是已固定的单 unsigned 导出 ndu_q16_cubic64；本修订不调用 Core verifier 或 compiler。

原 source 的 admission、两次全文件校验、output ownership、失败 prefix、publication gate 和所有 helper 绑定都保持相同。局部 manifest 变量与发布函数不存在本次新增重绑定；这一补丁只改变一个 need 的布尔表达式及其错误说明。

## 3. 新身份与资源

新 INPUT 3c12102c073c0b2f3af439d63ebce4e12a580d05 与旧 INPUT 唯一差异是 source 的 bytes/SHA/Git 三针；8 个依赖、18 项数学菜单、288 次参考比较、3 组既有局部记录、0 个新 Q80 搜索全部不变。

新 PROCESS 9cb8bdd4aee41d6933e2e4ecc1a065240806a8a6 使用独立根：

`/home/qian-qi/HeptaRuntimeTasks/ndu-hia-local-cubic64-managed-v2`

相对路径 source/prepare_workload.py、INPUT.json、inputs/八个固定文件、work/reference_v1 沿用原布局；reference_v1 是新根内的原输出格式名，不指向旧根。ROOT 可按原 relocation 条款另行冻结新根，禁止指回已发生失败的旧输出目录。

10 个 stage 文件合计 1363903 B，正常两遍全读为 2727806 B；相对原源码只增加 77 B。PROCESS 本身不是科学输入文件，不加入该 10 件计数。解释器还是已经绑定的 8014048 B / SHA665275…，仅用于标准库数据准备，不因此证明 HIA 安装身份。

工作 6 CPU / 10 wall、总发布 8 CPU / 15 wall、RLIMIT_CPU 9/10、AS512MiB、FSIZE4MiB、CORE0、ITIMER15、outer20，以及现有更严格限制保持，全都未放宽。HIA Core/VM/native/model 调用仍为零。未来 managed evaluate 的 36 VM + 36 native 次数只是原准备结果中的后继计划，不能算作本次已执行。

## 4. 静态验算与剩余实际门

STATIC_SCHEMA_CHECK.json 记录 125 项普通文本/身份/字段/文件元数据检查，normal=true。这不包含 Python import、AST、compile、准备器运行、有理参考计算、模型、H 或 ref 修改。

ROOT 的下一实际门仍是：新身份单次执行；保存真实终态；完整读取新五件成功原件或失败 prefix；核 18 个参考、288 比较、3 局部记录、两遍输入后像；随后才可把真实新 WORKLOAD 的 bytes/SHA 绑定 managed context。源码静态修复不意味着这些门已经通过。旧失败与所有旧 failed127/UNKNOWN 保持各自原件，不重解释为成功。
