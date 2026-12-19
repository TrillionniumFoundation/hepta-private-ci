# 独立槽批处理 Hildreth V2：冻结方法与计量
状态：prepared_not_executed。此稿只规定新候选；V1 全部真实失败原因与成功出版原件保留。
1. V1 的 16 个 repair 全部在原 4 CPU 秒子窗返回 solver_cpu_budget，未到重构；这不是实际 F32 margin 拒绝或 R8 不可行证据。V2 只改变独立槽的执行布局和相应诊断验证。
2. 固定训练 targets、8 根 × [0,-1,+1]、25 槽、369 组与 66027 合法竞争者不变。完整 UTF-8 合法菜单、target 前缀与 token 破同分规则不变；不读 eval targets 选参。
3. 以每槽 p 的参数改变量 x_p、持久 λ_p 与盒残差 v_p 为块。精确实数下，x_p=A_p^T λ_p−v_p；原 NNQP2 与盒更新只修改该槽，所以不同槽更新可交换。
4. 此交换论证要求块互不重叠、每槽顺序相同、没有跨槽球投影或共享候选选择插入。它不证明不同执行次序的有限预算前缀相同，也不证明 Torch bmm 与旧 mv/dot 的 F64 结果同字。
5. 原 position-major 分组继续用于身份和最终重构；新执行顺序为 24 个 view wavefront，每波按 position 升序，最多 25 个独立槽。每个槽仍按原 packet 与 [0,-1,+1] 的 view 顺序更新。
6. 每波先批量计算完整 257-token 分数，然后完整合法 rival 分离：active λ 用绝对 deficit，inactive 用正部。非法 token 排除，优先级相同选最小 token ID。非 pair 的 active λ 仍可下降。
7. 各位置的实际 target-token 类用于构造 partner 索引；相反 target、双向合法、最近 feature 距离和 group index 破同分与 V1 相同。Gram 缓存使用 24 个 norm 和 276 个非对角 dot，距离仍用原 math.fsum。
8. 共享 λ 改为 369×257 的 F64 dense tensor，不合法条目保持零。每波同一槽最多一组，first 和 partner 坐标不冲突；每槽 λ 与盒 residual 不跨槽共享。
9. 已审 nonnegative_two_block 原函数逐字不变；近奇异、非有限等保原单坐标 fallback。有限 helper 拒绝不构成不可行、唯一最优或奇异 face 已求解的证明。
10. 一个波的标量 helper 结果收齐后批量更新对应 head 行和盒残差。没有径向 rescale；原合并 R8 仅在实际 F32 全 109225 个改动词终检，原 [-4,4] 盒不变。
11. 每波评分后的 groups、legal scans、slot visits 计整个波；标量 helper 异常可发生在尚无张量写入时，此时沿原外层失败出版。不能把已评分数量解释为已应用修改数量。
12. slot_batch_calls 在评分操作前递增，slot_batches_scored 在全部评分有限后递增，正常返回允许两者差 0 或 1。batched_score_words 计已调用的完整 257 分数，不称合法比较数。
13. 完整一轮 sizes=[11,11,11,15,15,15,14,14,14,10,10,10,25,25,25,22,22,22,14,14,14,12,12,12]，合 369 组。64 轮最多 1536 波、23616 组、4225728 合法比较、6069312 完整 score words。
14. V1 同轮合法分数加 own 为 4249344；V2 多算 1819968 个分数。优化目标是减少跨语言/native 调用与重复 setup，而非减少原约束。没有实际加速或完成时限保证。
15. 若 scored=24w+t，则 groups=369w+sum(sizes[:t])，scans=179*groups−scored；每个 view 恰有一个 position0 菜单少一个 rival。父门逐槽以完整 view 前缀独立核 visits。
16. calls 的同式组数再乘 257 得 score words。父门不沿用 V1 的 position-major 部分前缀；setup/sweeps/reconstruction/completed_reconstruction 四状态分别核对。
17. active_multiplier_peak 按每个逻辑 update 的 first/paired 顺序累计，不是 dense tensor 先整批 first 后整批 paired 写入之间的瞬时非零峰值；最终 support 计数与规范重构同。固定 dense 存储 94833 个词不受该峰值影响。
18. geometry_dot_calls 仅是 setup Gram 缓存调用数，上限 300，不包含 reconstruction 及 dual point 的 dot。setup 两 F64 耗时属于 solver 子窗；repair 与 solver CPU 都是 worker CPU 子集，不重复加总。
19. setup、每波与重构沿原共同 4 CPU/8 wall cooperative 子窗，最多 64 扫；同一 native 调用/check 间隔可越过观察阈值。不改 600 外层、576 共享绝对截止、480/481 CPU、1GiB/1CPU。
20. stop 条件仍是原显式有限停止。CPU/wall/nonfinite/drift 返回整个 unchanged soft candidate，无已写入部分槽泄漏；未知 Torch、shared deadline 与出版异常按原失败处理，不能统称 fallback。
21. 完整 sweep 无变动且该轮最大 separation deficit≤0 才可 stationary；固定轮数结束不表示收敛。最终同原顺序重建 A^T λ，检 F64 drift 后再盒投影；点 dual/容差不是严格有理下界。
22. 未保存完整 λ/v、soft checkpoint、全 logits 或 private features；摘要不能支持外部独立 dual/半径/margin 重放。原实际 F32 整数门、24 targets 的实际 bytes 与完整树仍独立验收。
23. γ=1/256、generation margin=1/128、合并 R8、原 soft step1/8 完全不变。所有 64×257 F32 head finite、UTF-8 完整语言、25 槽一次 trial、其余参数原字不变和 fresh initial 重核保持。
24. 三 gated 仍实际 CE 严格改善与四模态固定 μ 严格正增益交集；ungated 仍原对照。完整 8×73 路径分母、失败正概率原子、eval 划分和 4 臂×4 轮不变。
25. 三根目标证书至多给 57/73 保留路径的结构事实，不覆盖剩余 16 个反馈末 text 路径；不证明其他模态、全局最优或自然总体改善。
26. 每 proposal 同时最多保留四个 F64 基础矩阵 3495200B、λ 758664B、两层 bool mask 189666B、feature matrix 3264B；这是具名 tensor 子集，不含其它索引、Python 对象、临时复制或 native 缓冲，不是 RSS 上界。
27. 一次最大 indexed head 为 873800B、单 score tensor51400B。所有循环与 native 工作受原 supervisor；实际内存/时间仍 unknown，资源失败须保原件。
28. canonical 17024 次 emit/decode 不变，额外实际 proposal heads/decode384..768、initial128..256 单列；没有额外树、encoder、RNG、backoff、训练 round 或新测试科学运行。
29. 保原 485 child+3 logs/phase+parent receipt+root manifest=490 件，失败 inventory≤514；96MiB、原每件门、parent524288reserve 和34676静态余量不增。
30. 新诊断全互斥字段联合 shape 含 LF 为29165B，低于原 proposal32768B，余3603B；它不是实测大小或失败出版保证。完整 gradient blocks 和原两 checkpoint SHA 保留。
31. 本包仅 desktop 固定 CPython3.12.3、Torch2.14.1+cpu 与原39包/runtime安装来源。Colab 静态可移植合同不使本候选自动兼容其它 Python/BLAS/Torch 或硬资源。
32. 新 TASK 与请求独立命名 slot-batch-v2；旧 V1 的原请求/输出不修改、不重放。本次 actual start/result/RSS/throughput/accept 均 null。
