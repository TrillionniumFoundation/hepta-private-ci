# 固定工单与退出条件

本目录是独立源候选，未执行资格、fit包络、模型或梯度。现有训练/selection/evaluation原件不改。工作不是延长原32步，也不使用已经见过的selection/evaluation决定新的参数、费用或阈值。

1. 静态完成：全部源与协议先读审、AST/compile-without-import、codespell、逐文件SHA；完整发布后才允许科学Python启动。实际执行器自身也是SOURCE_MANIFEST成员。它在import任何新科学模块前验证expected manifest及每个成员，复制并读回源。科学入口内部再次核manifest只作二次检查，不冒称能替代pre-import门。
2. 唯一首次纯资格：按PROTOCOL的78个命名案例一次运行，120秒进程组wait预算、110秒协作观察期限、单进程、0重试。资格不打开原fit ZIP，也不读取任何原数组。保留所有oracle返回、区间、LP/停止端点、拒绝、stdout/stderr和首次失败前缀。固定反例、界限和精度不能按结果调整。
3. 首份原件：完整ZIP逐成员CRC/SHA读回；超过128MiB运输门也保留原ZIP，并将运输失败单列。每阶段先保存Library原件和元数据，再作公开摘要。初次失败不得删除或称作已通过；必要源修复必须另版本发布。
4. 唯一fit16包络：仅在同源、同实际host/Python/executable的成功原资格档准入后启动。先核原segment01完整不透明ZIP SHA，再只提取原phase manifest及两个固定NPZ。原NPZ字节先保存，完整16行合同通过后才开始区间运算。按context0..15、depth0/1/2顺序执行，600秒进程组wait预算、560秒协作观察期限。无RNG，无模型、QVI step、梯度、训练或codec；不打开selection/evaluation或旧517输入。
5. 固定结论：合法区间严格超过实数Emit3门输出excluded_real_profile；没有严格间隔输出not_excluded，绝不是找到可行模型；输入、算术、资源、未完成或超时输出invalid_or_incomplete。全部结果machine_enclosure都为not_established。失败后不增加时间/位数或换预算再同版运行。

## 实际执行方式

用root发布后提供的完整commit与manifest SHA替换下列占位值。执行器不请求新云资源；使用当时已授权且实际可用的本地标准库CPU，并准确记录该环境。它不是Colab运行。科学Python的Popen调用至有界wait采用120/600秒预算；终止观察、文件保全和归档耗时另报，不将整个入口IO时间误写为同一硬实时保证。

```text
python supervise.py --source <frozen-directory> --expected-manifest-sha <complete-sha256> --published-commit <complete-git-commit> --mode qualification --output <new-qualification-attempt>
python supervise.py --source <same-frozen-directory> --expected-manifest-sha <same-sha256> --published-commit <same-git-commit> --mode evaluate_fit --qualification <successful-original-attempt> --input-archive <fixed-segment01-original.zip> --output <new-fit-envelope-attempt>
```

完整结果应保留每层boundary/readout盒、token/pixel盒、原联合目标权重及其精确归一化和、每个目标MSE下界、同组B/A、simplex最优概率/排序/值、两层停止概率端点、4/22/40累计费因子、cohort指数矩下界、Emit3上界与最终严格gap。显示CE可以辅助解释，但决策直接使用有理数比较，不靠格式化浮点小数。

## 尚未解决的事项

本片没有真实libm/BLAS/FMA/FTZ/归约路径的统一误差证明，不能排除原机器实现。实数包络也可能太宽；not_excluded后不得直接把失败归因优化器或宣称冻结类必不可行。新模型修订、真实观测/Bayes接口、公平可训练direct基线及自然媒体性能都属于另有源/协议的研究片，不由这次有限判定替代。
