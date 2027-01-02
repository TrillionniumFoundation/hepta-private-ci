# PRED 计数到 Q32 概率分配：生产边界修复

日期：2027-01-02。修复对象为 `codex-rs/hepta-cell-roles/src/predictor.rs` 的实际 PredictorAdapterV1 入口。旧生产者与原 HIA193 资格保持各自身份；本次在接纳预测前补齐计数—概率对应关系。

## 问题及行为

旧适配器已经检查 synthetic、outcome 范围、正计数、唯一 next-state 和总概率 2^32。但保持总质量的概率替换、错误的余数分配或正计数变更，仍可能违背同一生产者的概率生成规则。总质量合法不能推出逐项分配合法。

新入口遵守原生产者上限：最多1024个分支，总正计数N不超过65536。除原检查外，逐项验证 p_i 是 2^32 c_i/N 的 floor 或 ceil，再验证所有获余数tick的分支优先级都严格高于未获tick者。相同余数按 StableId 升序分配，与原生产者一致；合法行重排仍接纳。失败沿原 runtime bridge 返回 InvalidPrediction，不能生成 Accepted 步骤。

实现只增加线性扫描，不除法、不排序、不产生替代概率。原 next-state 去重仍使用 BTreeSet，所以整个适配器仍含原 O(n log n) 去重，不把整体复杂度称作纯线性。所有交叉乘积使用u128；在合法计数/概率边界内最大为2^48，远小于u128上限。

## 分配规则的充分性

令T=2^32、N=Σc_i>0，n_i=T c_i、q_i=⌊n_i/N⌋、r_i=n_i−Nq_i∈[0,N)。

若Np_i>n_i，代码检查0<Np_i−n_i<N，故p_i=q_i+1且r_i=N−(Np_i−n_i)>0。否则检查0≤n_i−Np_i<N，故p_i=q_i且r_i=n_i−Np_i。已有总质量Σp_i=T强制获tick的个数恰为T−Σq_i。

键(r_i, Reverse(StableId_i))使较大余数、较小StableId拥有较高优先级。唯一StableId保证键不重复。最差已分配键大于最好未分配键，等价于所有获tick者恰为前述确定数量的最高优先级分支。这给出原最大余数分配的精确验证；没有重新估计模型。无获tick分支时，总质量条件强制所有余数为0，仍正确。

## 实际验证

```text
just fmt
just test -p codex-hepta-cell-roles --lib --locked --offline --test-threads 2 --retries 0
just test -p codex-hepta-cell-roles --lib --locked --offline --test-threads 2 --retries 0 --features codex-hepta-cell-roles/hia-native
```

唯一实际crate回归在ai395完成。默认与HIA-native各35/35通过，0失败、0跳过、0自动重试；七个新增测试在两配置各出现一次。新增覆盖质量保持替换、错误余数优先级、正计数变更、合法行重排、StableId平局、总样本上限和分支上限。新断言同时检查确切拒绝原因及runtime桥传播。

格式化后受测源码：
- predictor.rs：Git 18bbb4ef00afeeddc2a5a8e03095c1e6d609d039；8847字节。
- predictor_tests.rs：Git c8d509b6e75d2d58b24c11974af9a900a20ef510；9172字节。

16474件固定工程源测试前后聚合身份相同：ee65f3bd5ca1e8b39442674aeadee319078741e1bf12f6be5e24995b0477cef6。原六目录95746文件、2253525430字节前后聚合4e0bd96f586232403796b44054b732a112c736a3d4069aea0684ae6f680e73b9不变；新工作区使用独立inode，不修改原任务。

受测工程源对应5a7c2c67425dd30b5f916b57b8cec56b7e1325c8。发布前完整169项codex目录比较显示02c3后继只改变hepta-intelligence-eval；保存的两份实际test-lib fingerprint、190包全特性Cargo.lock保守闭包和15个所有种类path依赖manifest均排除该crate。全部Cargo/脚本/HIA/受测依赖树仍相同。02c3到发布父提交ee2c133daf0668054d397a9e63dccde74848df9d另有18个研究路径，均保留且不进入本补丁。依赖审阅不重跑Cargo或Rust测试。

## 成本与失败

格式化命令wall2.601047865秒，默认编译/回归wall17.889264281秒、CPU32.853577秒；HIA-native编译/回归wall17.188113854秒、CPU23.315184秒。命令CPU来自各自直接PID的wait4，包含操作系统归入该PID的后代使用。控制器自身CPU6.145101044秒、wall43.906115036秒，后者包含上述阶段，不能相加成互不重叠的总墙钟。

最初准备在tmpfs复制时触发1GiB进程组OOM，未进入格式化或Rust测试。保留原失败后，使用新的自有ext4目录、同一1GiB准备上限完成完整冻结依赖复制；准备CPU17.604718494秒、wall26.290776551秒。后续回归按原本独立声明的2CPU/8GiB外层与6GiB子地址空间执行，不能把两类任务限额混写。依赖读取首次遗漏default特性预期而拒绝；仅修正读取断言，保留失败、诊断和成功原件，科学/回归执行次数不变。

同目录保存结果、两JUnit、源快照、once与依赖审阅原文；完整172原件加manifest归档在原主机已封存与核验，传输另行记录，不把尚未上传的包说成已在远端。完整NDU审计及后续保存入口为[本次NDU目录](https://github.com/TrillionniumFoundation/NDU/tree/main/research/ndu_rl_continuation_20270101/incremental_control_20270102_e789/pred_q32_boundary_regression)。

## 本次闭合范围

已闭合公开预测字段在适配边界的count→Q32最大余数合同缺口，以及默认/HIA-native相关crate回归。该修复不会证明训练数据或estimate真实、环境模型准确、持久业务写入成功或NDU净收益提高；这些仍由各自数据来源、模型验证和实际消费者负责。本次新增环境观察、模型训练和业务采用均为0。
