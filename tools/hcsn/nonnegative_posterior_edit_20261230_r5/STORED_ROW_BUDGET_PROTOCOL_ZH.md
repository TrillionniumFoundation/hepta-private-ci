# 原存储行的单行预算必要界：一次固定解析检查

此任务由单行无预算 Farkas 未命中后的明确授权启动。它不是原未知 Colab LP 的重试。该请求 hcsn-nonnegative-posterior-a0f26b0d-20261231-colab-v1 的实际 LP 次数继续记 null；这次新增分析的 LP/数值优化器/核心/过滤/新 seed/留出解码次数均为 0。

## 固定来源与范围

新脚本 stored_row_budget.py 与本协议先发布后执行一次。唯一数据仍是此前已发布的 TASK_EDIT_RESULTS.zip 和 POSTERIOR_REACHABILITY_V1.zip，SHA 分别为 7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9、19307dbe9abad7dfecdfb759d32b4a977bc0682eba7f4ef6c414d0bab682309d。只解码已指定的 TRAIN、原 parent、原约束计划、已保存 q；不解码 calibration/heldout，不打开 R4 验证 ZIP。

NPY 解码复用已冻结 stored_row_obstruction.py，SHA256 763a68935b532edbb9b60203dcdfed06de4a4101f96c1d47c8c74fb4aecd20c2；导入前核摘要，不运行其 analyze。所有关键输入成员继续核固定 SHA。每表示仍按原顺序检查 354 条，合计 708 次公式求值，除此不做配对、组合或候选搜索。

原24列两输出 parent F32 字节与最初 R2 字段核对；原48个RMS只读取，不重算。A_ij=s_i(q_i,j,+−q_i,j,−)，r_i=μ_i−s_i s0_i，使用原未缓冲的 μ_i。所有 F32/F64 各自先转精确 Fraction，q 两列再相减，parent 两输出再相减。

成本 c_j = S_j,+ + S_j,− 也由两项原存储 F64 RMS 分别转 Fraction 再相加，不能先做浮点加法。它对应有效非负两输出差系数 a_j 的精确成本 cᵀa，没有额外因子2。原预算仍为4，不加入1.1缓冲或修改目标。

## 单行解析界与 t=0

固定 t_i=max(0,max_j A_ij/c_j)。因为 c_j>0，对任意 a≥0，有 A_i a≤t_i cᵀa。所以预算4下必要条件是 r_i≤4t_i。

当 t_i>0，取 λ=e_i/t_i，则 Aᵀλ≤c，λ≥0。r_i/t_i 是精确对偶下界。单行最小成本实际上为 max(0,r_i/t_i)：若 r_i≤0，a=0可行；若r_i>0，任意达到最大效率的正分量 j 给出 a_j=r_i/A_ij，其余0，精确成本就是 r_i/t_i。此处仅记录解析恒等式，不生成可部署字段。平局固定选原索引最小的 j。

当 t_i=0 且r_i>0，A_i全部非正，λ=e_i为无预算 Farkas，单行最小成本为无穷；不得除以0。t_i=0且r_i≤0时单行最小成本0，选零对偶。只有单行成本严格>4或无穷才构成预算不可达见证。等于4不拒绝；找不到见证只能称这类必要界未证，不能称联合问题可行。

若存在见证，它仅证明锁旧权重/非负残差/原存储 q/原弱margin/原RMS预算4的受限问题不可达；原F32认证字段是其子集。它不推翻较宽48维的旧TRAIN可达结果，不推出理想q问题或未见任务结论。

## 全量保存与执行约束

ROW_BOUNDS.jsonl.gz 包含两表示每条约束的身份、角色、弱μ、原parent分数、r、12项A、12项效率、t、λ、原对偶下界、单行最小成本、预算必要条件和选定最大效率索引。SUMMARY.json 保存原48 RMS、全部12成本系数和全量计数。全部精确值用有理数字符串保存；摘要小数仅为向下舍入展示值。

新身份，一次受控ROG普通CPU纯算术；1 CPU、256MiB，分析30秒、外监督60秒。输入已在上一单位的固定目录缓存，先核SHA；缺失则保留失败，不改数据重试。最终ZIP保存来源、全部新行结果和身份、stdout/stderr及输入引用清单。原输入完整字节已在 b21e39711d7a6949e72c68b879881b00be634c53 的 STORED_ROW_OBSTRUCTION_V1.zip 内，新的ZIP不重复嵌入两份旧大文件。

完成即归档，不追加组合搜索、不重解LP、不改变原未知请求。存储行精确算术自检不称为另一实现独立核验。

```sh
python -B stored_row_budget.py \
  --training-archive INPUT_TRAINING.zip \
  --fit-archive INPUT_FIT.zip \
  --output-directory NEW_ROW_BUDGET_RESULTS \
  --source-commit FROZEN_ROW_BUDGET_COMMIT
```
