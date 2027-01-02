# HCSN 当前增量审计（2027-01-02）

本次入口以固定 main 33222377a647a4617432b6755c421788bf1a5ab9 为依据。[此前 db55fb91 审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55fb912fe1f300531ed2af961c67f3a486325d/research/hcsn/CURRENT_AUDIT_20270102_ZH.md)保留当时状态。当前能力集中在 [README](README_ZH.md)，剩余差距在 [机器台账](BLOCKER_REGISTRY_20270101.json) 与 [摘要](BLOCKER_REGISTRY_20270101_ZH.md)。

## 已有原件支持的最新结果

| 范围 | 实际证据 | 有效范围 |
| --- | --- | --- |
| 有界风险 | pocket4 单次 1,514 检查，22 风险、40 QP、11 原语、15 拒绝 | 独立扩散、固定 reset、正确定不应期、非负资源下 +U 最小风险；实际跨 Cell 动作可适应 |
| 固定网格保持 | 本地 V2 302 检查；保存原件独立核验另 430 项，新科学 0 | 全状态解析梯度积分和不可补充余额；实际 binary64 扣款 |
| 有限事件保持 | Colab 单次 3,380 检查；保存原件独立回读 3,658 项，54 准备/54 关闭/78 拒绝 | 固定已知参数、最大终点预付不退款；实际事件/动作/owner 尚未观测 |
| 完整原 J | pocket4 单次 1,213 检查；11 费用案含 128 Cell、4 对照、200 位密度积分参考 | 保留真实活动时钟、signed count/pair 费用及历史 |
| 常值原 J 优化 | pocket4 单次 22,674 检查、28 optimizer 调用、15 独立密度参考；另 4,959 保存原件核验 | 完整原常值动作盒，五个预定 gap 全达成；四个严格改善、一个保留 +U |
| 联合计数后验 | pocket4 单次 295,265 检查，189 短帧、24 长帧、61,422 独立隐路径核验、378 原 State.step | 精确 Beta 联合后验研究消费者；新业务 owner 写入 0 |
| PRED 结构合同 | ai395 原 Rust 默认特性：baseline 1 过/7 败，patched 整个相关 crate 28 过/0 败/0 跳过；实际执行器非法 7 拒绝 | 16,473 固定工程输入核对，原执行器沿用；native HIA、持久 owner、业务结果未在此资格内 |
| PRED HIA 后继 | 真正 pinned compiler 3,546 文件核源，当前 193 模块/2 平台构建，HIA feature 28/28、实际执行器七非法拒绝 | 四源与 R1 一致；440 原件/2,368 产物身份保管，不等于全部模块功能测试 |
| B6 后继原件 | 原 18 失败/54 必需项逐身份在 Current134 R1 通过；294 payload、134 受测源、14 相关当前源核对 | 保存证据审阅，新 Rust 命令 0；后继 R1 2,383/12 与 R2 原 12 项通过保持分开 |
| 森林原 GitHub | V4/V5 原归档各 52 回读检查；原科学 1,977/2,110 通过 | 原 queued 状态、V4 下溢反例及 V5 修复分开留档 |

[风险/保持/费用入口](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/README_ZH.md)、[优化完整原件](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/optimizer_pocket4_v1/RUN_RESULT_ZH.md)、[PRED 修复](../../tools/hcsn/predictor_contract_20270102/REPORT.md)、[联合后验及 B6](../cell_system_review_20261231/count_posterior_consumer_20270102/REVIEW_ZH.md)保存详细来源。断言、保存原件核验、执行器调用与独立任务样本分别计数。

## 完整原费用：保留反例并直接改进目标

原四组保持投影相对 +U 的 J 差仍为 moderate −0.0133168624884913、high-fee +0.4647692385225543、pair −0.0043143595126310、multireset −0.146154299265286。[原对照](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/constant_cost_pocket4_v1/results/HOLD_COMPARISONS.json)不改写。

后继常值优化器使用解析动作盒下界、严格风险排除、全分割覆盖和未决叶保留。候选按实际 binary64 重算，只有新风险上界满足且新 J 上界不超过旧 J 下界才接纳。独立检查器核完整叶覆盖、精确扣款/界、来源和最优性误差；不调用候选的盒下界来验证自身。

| 案例 | 原/声明 ε | +U 的 J | 选取动作的 J | 实际 gap（约） | 预定门 |
| --- | ---: | ---: | ---: | ---: | ---: |
| moderate | .35 | .3402412297 | .1777622234 | .00005351754 | .0001 |
| high-fee | .35 | 27.7502810683 | 27.7502810683 | .00008226399 | .0001 |
| pair | .1 | .6955387626 | .4982239448 | .00477431019 | .005 |
| multireset | .8 | 1.1609841175 | .3245139744 | .00499150436 | .005 |
| active-age | .8，首次协议声明 | .5814721817 | −.0716491568 | .00942124667 | .01 |

表内十进制用于展示，实际门由原件精确区间判断。前四案沿用原 ε；第五案此前只有费用合同，其风险上限在新协议首次声明。signed 原 J 的负值保留，不能当金融利润。266 个最终 frontier 叶继续保存，达到误差目标不等于把每个叶删为 closed。

高费组另有 [解析严格单调证明](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/SINGLE_EVENT_COST_MONOTONICITY_ZH.md)：整个原动作域的 J′≤−1805303/7436000<0，故 +U 是该配置唯一常值最优动作。证明与六项有理算术核验没有重新调用优化器或密度求积。一般适应策略及真实任务成本不因此闭合。

## 已落代码的 PRED 缺陷

原生产者合同要求 synthetic 标记、outcome 在原 Q32 域、正计数、唯一 next-state 和精确总概率。原 adapter/执行器接受了七类违反合同的输入。两生产文件修复后，相关 crate 28 项全部通过；原实际执行器接纳合法输出、拒绝七类非法输出和已消费重放。状态后继样例明确为 fixture，持久业务写入与业务结果均为零。

R0 因两个测试导入遗漏编译失败、测试数 0；R1 增加显式导入后复现原缺陷。被发现的旧 JUnit 在材料门被拒绝并保存，未当新运行。86 个源/日志原件和完整控制回执已保存 Library；公开派生结果省去主机命令路径，但保留测试名称、退出码及原件身份。二进制仅保留 hash，未声称保管二进制字节。

逐分支 count/probability 一致性、训练数据及 estimate 来源还需进一步处理。[当前 193 模块 HIA 后继](../../tools/hcsn/predictor_contract_20270102/HIA193_REPORT.md)已经以真实固定编译器完成构建及独立 28/28、实际执行器资格，源码前后相等。三代 bootstrap 输出均匹配原 lock；原 Git 对象恢复、源码身份、构建与回归各有原件。旧 R1 默认后端报告不重写。

## 后继推导与执行合同

[停止时刻预付保持](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/EVENT_HOLD_STOPPING_TIME_ZH.md)在段首支付到最大终点；实际观察事件可提前结束，零时长或早结束均不退款，段外 +U、有限非重叠段保证原根风险。原 Colab 单次 3,380 检查已完成，另 3,658 保存原件回读不调用候选或数值原语。9 次 API 零时长关闭中 7 次保留正预付，有限名额也不归还。[Colab 原结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/event_colab_v1/RESULT_ZH.md)同时保留数值原语信任边界及外部停止时刻/执行语义前提。

[共享静态漂移](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/STATIC_DRIFT_OBSERVATION_ZH.md)推导完整首达/reset 观察后验、包含交叉项的分离生成元、共同 +U 的混合最小风险。后验加权收费是条件期望界；共享环境应混合完整联合律，不能相乘混合边际。段首后验乘相关随机实际长度的退款有严格反例。独立参考使用 killed image density/首达密度，17源过滤完成918检查，另有21源后验保持组合4383检查；原件、资源终态和独立回读已闭合，0 owner。

## 资源、覆盖与整合

本轮优先核查 Colab/Kaggle。ROG 的 errno122 已查明：/tmp 为启用 usrquota 的 tmpfs，当前用户硬/软字节配额和实际占用均为 52,695,576,576B，剩余 0；整个 tmpfs 仍有约 13.17GB 空闲。/home ext4 约 271GB 可用。这是当前 UID /tmp 配额实证，不等同云上传恢复；未改配额、未删除共享文件、未重放旧 UNKNOWN。四次只读诊断和旧错误原件已保存 Library。Kaggle 刷新 401 未冒称修复。此前风险/费用/优化数值资格在 pocket4 CPU，Rust 在 ai395；本次停止保持已通过 HeptaRuntime 当前允许的主目录绝对源码路径，在新建独占 Colab CPU 执行并完整回取。科学墙钟 2.309932837 秒，CPU 2.264338187 秒；每进程 CPU/AS/FSIZE 限额前后读回一致。原 runtime/kernel 已释放，源准备目录仅两个自有文件精确清理并独立确认不存在。原 /tmp 配额和历史 UNKNOWN 均不改写。

旧上传退休栅栏只限制未来执行，历史业务结果仍 UNKNOWN。原 evaluate、旧 allocate、PRED512 和完整物理核 11/15 原件及未确认释放继续保留。只有本任务归属且原件已保全的临时目录才清理。

此前 41 可见仓索引、固定 207 模块进度、后续 217 模块分区和 1,308 目录身份保留各自时点，不等于所有仓/分支/证明的语义验收。db55fb91 的 44 个闭合包对象不变，本次增加两个限定包，原优化器待运行快照保存在后继记录内。234 组同 blob 的 12,034,659 逻辑额外字节不计物理回收。

最新优化提交 899bc2d6 的 27 文件、PRED 提交 1fe68251 的 9 文件、两新理论 0eadedc4 的 4 文件、HIA 后继 56d7be57 的 7 文件和事件保持 5e6f052a 的 21 路径已固定提交读回一致。事件保持提交保留并发 ACT/artifact 的 d1a7deae 父提交。总入口维护与理论静审不另计科学。全部 blocker、全部证明、20 小时和设备/foundation 采用均未提前声明完成；并发工作继续按真实差距推进。

## 50范围后继更新

在33222377的共享漂移与后验保持结果之后，27d671a8发布QVI固定路径成本资格：734原生、1090独立参考、3873保存核验，24路径回读一致。此前49个闭合对象不改，原链接失败和准备快照保留。Pair的909上下文已有77次正例执行、34个去重用例；当前主线新增37个neuron源码变化，新依赖上下文仍待资格。完整范围见[统一入口](README_ZH.md#共享观察耦合伴随与分支整合后继)，实际owner、反馈最优控制及全仓语义继续按原退出条件推进。
