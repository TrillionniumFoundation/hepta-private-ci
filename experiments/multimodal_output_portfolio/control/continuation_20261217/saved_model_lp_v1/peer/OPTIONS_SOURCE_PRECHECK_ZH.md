# SciPy 1.17.0 / bundled HiGHS 选项静态预审

## 范围

这是 ROOT 授权的新 data-only LP 源审前置，不是 LP 执行或科学结果。新 LP 源码及最终合同尚未到达；本件只核官方固定版本的接口、选项和返回分支。本地 exec-server 不可用，保存以正常 immutable Git create/fullfetch 为准。

## 固定原始来源

- scipy/scipy v1.17.0，scipy/optimize/_linprog_highs.py：Git 98a70ef8b1d42ca7d23e57a2a608ac336443e25f。此前全文已读，本轮重取原字并复核291–376的选项及对偶映射。
- 同版本 scipy/optimize/_highspy/_highs_wrapper.py：Git c88f0fb14c627b10584995fbde17f3a0e445b0cf。此前全文已读，本轮复核130–202和226–269；不是本项目私有库内的同名对象。
- scipy/scipy v1.17.0 的 subprojects/highs 是 submodule，固定 scipy/HiGHs commit 222cce79a2bca866dbfbcd91b55da11336ae88f4。
- 该 submodule 的 Version.txt：Git baa9e163b16f7c71775962c9876ebb1501131003，原文 HIGHS_MAJOR=1、HIGHS_MINOR=8、HIGHS_PATCH=0。
- 该 submodule 的 src/lp_data/HighsOptions.h：Git cfb395a3fcb42721a13f0e3695edbb87ae59f08f。阅读类定义1–265、记录初始化610–654及本件列出的精确选项块；不声称全部约56KB已语义审阅。

上述为版本源码身份；实际 wheel/二进制是否相符仍由 ROOT 正常环境观察绑定，不能只凭版本名代替实际环境回执。

## 选项核对

HighsOptions.h 第96–105行确认 OptionRecordDouble 构造参数依次为 lower_bound、default_value、upper_bound；第68–87行为对应整数定义。

| 请求项 | 固定实现定义 | 结论 |
|---|---|---|
| small_matrix_value=1e-12 | 678–684：double，下界1e-12、默认1e-9；绝对值小于等于阈值的矩阵项按0处理 | 值合法，但不是保留全部非零项的保证 |
| primal_feasibility_tolerance=1e-10 | 693–696：double，下界1e-10、默认1e-7 | 合法下界；不等于精确可行 |
| dual_feasibility_tolerance=1e-10 | 698–701：同上 | 合法下界；不等于精确对偶可行 |
| threads=1 | 726–729：整数，下界0，0表示自动 | 1合法；仍须绑定完整进程资源合同 |
| parallel=False | HiGHS641–644为off/choose/on字符串；SciPy wrapper153–164只接受Python bool并转换False为off | 须传False，不能传字符串off后假称已经应用 |
| time_limit=4.0 | 651–654：double，下界0 | 合法；仅此配置不替代外部整个工作的CPU/wall预算 |
| maxiter=10000 | SciPy323–342映射到simplex_iteration_limit；HiGHS796–801整数下界0 | 合法有限上限 |
| simplex_dual_edge_weight_strategy='steepest-devex' | SciPy291–303映射到kSimplexEdgeWeightStrategyChoose；HiGHS776–784范围包含Choose | 是已实现的SciPy选项，不可另称固定精确算术pivot轨迹 |

## 警告与失败出口

SciPy _linprog_highs.py 对 unknown_options 会先发出透传提示，再在323–342把它们传入底层。threads、parallel、small_matrix_value 经该入口出现外层提示并不自动表示失效。必须保留完整 warnings，不得把所有 OptimizeWarning 都吞掉或都误判成输入非法。

底层 _highs_wrapper.py 145–181 对未知名字、非法类型或非法值会警告并继续使用默认。这样的内层警告与外层正常透传提示应分开记录；若实际固定关键选项未生效，应按合同保留未获该配置保证的状态，不能宣称原配置执行成功。

此版本 wrapper245–259 对连续 LP 的非Optimal状态返回前不会提取 solution。time/iteration limit 可留下 x=None、marginals=None。后续不得假定存在中间可行解；若预先规定fallback c=0，应明确是解析anchor，不是求解器交付的候选。

## 精确验收必须保留的对象

small_matrix_value 作用于实际提交给HiGHS的195×97缩放矩阵，不能只统计原96×48的A。零化可能涉及系数列，也可能涉及tau列；报告阈值内非零数量和矩阵的原F64字，不把算法内部忽略写成原问题删行。所有96个signed kappa位置均保留。

数值求解后的独立有理证书必须用未删小项的原represented A、原exact signed d，以及单独标明的upward-F64 dbar。任意cleanup候选c须精确核||c||1<=1，并由原行重算 t_req(c)=max(0,max_i(d_i-A_i c))。任意非负w且sum(w)<=1均给原问题下界 max(0,w·d-||A^T w||infinity)，不依赖数值solver宣称optimal或它使用的容差。

正行尺度与gamma的还原、两个RHS版本的上下界、candidate与anchor上界的区分，待新源码逐行核对。即使模型gap很小或为0，也只认证保存的线性模型；后续实际checkpoint、三law、96原kappa、文本/参数/域门仍需独立实际验收。

## 原始链接

https://github.com/scipy/scipy/blob/v1.17.0/scipy/optimize/_linprog_highs.py

https://github.com/scipy/scipy/blob/v1.17.0/scipy/optimize/_highspy/_highs_wrapper.py

https://api.github.com/repos/scipy/scipy/contents/subprojects/highs?ref=v1.17.0

https://github.com/scipy/HiGHs/blob/222cce79a2bca866dbfbcd91b55da11336ae88f4/src/lp_data/HighsOptions.h

https://github.com/scipy/HiGHs/blob/222cce79a2bca866dbfbcd91b55da11336ae88f4/Version.txt

作者执行计数：LP、模型、Torch、H、项目测试、旧Python接收器、Git refs均为0。本件仅静态源读、文字/身份元数据核验和不可变Git保存。
