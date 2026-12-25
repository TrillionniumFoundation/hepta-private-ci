# CV n1/n2 固定两组训练入口：独立限定源码审阅

## 结论与范围

在已完整读取的三份新增 Python、两份精确补丁、必要父源及入口元数据范围内，未发现确定的数学或执行接线阻断。本结论只涉及冻结源码，不是两组训练的实际通过，也不保证在给定时间内完成或改善训练指标。

候选 DELIVERY_INDEX：a2800285381279de35a56ff2216bbe376a138c83，10575 B，SHA256 9c4e53c27a79270d15c5fc7d6152a8fcdd9969207ebb8a9f0fda3c7e65dd547a。候选 SOURCE_MANIFEST：8735e23e3f495d4b1e48c368df5486bd09702cc3，6910 B，SHA256 779c560793f1e809f9e49bfd715bc6203a51084e739b5188b585b8d416deae57。

审阅者未执行 Python、import、AST、模型、训练、反向传播、SMT 或 H；未读取活动作业输出，未写宿主、Git tree/commit/ref。只做完整文本读取、确定性 JS 身份/计数/补丁检查及不可变报告 blob 写入。

本轮 21 份正文完整读取；另复用此前 CV10 审阅已完整读取的 model.py、shape 修订 selected_leaf.py 和 selected_context_baseline.py 原文。24 份不同 blob 共 222329 B 均再次完整读取，与各自首次保存原文逐字及 SHA256 相同。完整身份见 READ_IDENTITIES.json。

## 固定基线与目标

cv_baseline.py:48–58 从本组已经支付的 initial full score 取得 1078 个 root_moment_eta5 值，逐项身份条件包括 <f8、形状、原 ID 顺序。随后复制为 C 顺序并 detach；未增加初始化模型评估、exp 或 AD。

cv_baseline.py:24–46、60–74 对全表/ID 做首末身份和有限范围门，对每个 64 行批次取固定值并保留 payload 哈希。每组恰 604 次哈希，预约及返回字节均为 4×8624+600×512=341696；每批值在已冻结表上选取，不从当前梯度或当前抽样结果估计。

cv_train.py:92–143 将固定 b(x)、五路同一 b、原整数 proposal 与显式采样字传给已审 CV wrapper。修正项为 b(x)(1−估计概率质量)，因此在理想归一有限分布下其条件期望为零；分母及 b 停梯度，分子原图保留。F64 归一残差不是由此消失的，候选没有宣称位级无偏。

cv_train.py:247–274 对有符号估计直接 mean 后 backward；没有要求样本估计为正、取 log、裁剪或把有符号值当作真实全树 CE。初始和最终报告仍由原 train.score_training 完整评分，原函数保留 @torch.no_grad()。

历史 b=M_initial 是固定启发式，不是已证明的梯度方差最优基线。n 从 1 到 2 的方差减半命题仅适用于同一参数、context、q、b 和独立叶抽样的条件比较；两个更新轨迹不能用该命题直接比较。本协议明确相同 RNG seed 不使 n1 的叶字成为 n2 的逐项子集。

## 初始化、批次、形状和原始行为

两组固定顺序为 cv_n1、cv_n2，均 seed1103/joint、1078 原训练行、600×64 批次。批次 SHA256 a2e6554ac42e14a717424757aa9cdae593bdb6251eb8a1beca990f10a25dab32，与原固定流程相接；不是新 holdout。

cv_train.py:180–224 保留 18 参数原始身份、原 Adam 分组与超参数，leaf generator 使用独立显式 CPU seed1401103，batch generator 仍为原1201103。没有更新 proposal、动态选择 seed、择优保存 checkpoint 或改变原模型/default mean_utility 分支。

每组保留原 602 次完整训练形状门：首次 forward 前、每次 Adam 后、最终全树评分前。新增调用仍经过公共 selected_leaf 形状预算修订；固定源模型及 ParameterDict/Parameter/buffer 类型与形状前提没有被仅用类名检查替代。

两组 baseline 首次观测须完全相同；初始化及最终全局 Torch RNG 身份门保留。未将该门扩大成任意第三方模块或未冻结设备的 RNG 纯性证明。

## 失败和实际费用

cv_train.py:145–178 由 caller 持有 work；baseline/API 最终观测分别尝试，原 primary 保留，清理错误另列。初始或最终全树评分、sampler、selected forward、backward、Adam 均保留尝试/返回及部分费用；不能从最终 completed 数字抹掉中断工作。

入口 run_cv_training.py:161–193 在第一组失败后停止，不自动运行第二组。closed fit 的 completed_updates 只汇总已闭合 fits；未闭合组仍保留 fit_work、原 journal 和 FAILED_STEP 来源。最终源/运行时观测或保存失败会使整体非零，而不是把已经更新过参数的 fit 伪记为完成。

成功工作量由独立整数手算核对如下；这些是固定实验计划，不是实测。

| 每组 | selected linear MAC | selected exp | CV 标量操作 | 初始+最终全树 linear MAC | 全树 exp |
| --- | ---: | ---: | ---: | ---: | ---: |
| n1 | 1258291200 | 192000 | 1075200 | 1393707392 | 689920 |
| n2 | 2294169600 | 384000 | 1843200 | 1393707392 | 689920 |

selected MAC 为 600×64×(5792+26976n)；完整评分为两遍1078行、每遍17次分批，合计2156 contexts×646432。反向传播/优化器/IO/哈希不由上述 linear MAC 数代替，仍消费各自记录及外层 H 资源。

## 运行时、来源与限额接合

实际入口固定 physical venv/bin/python -I -S -B；显式 source/site 路径，原 common.runtime() 不调用。Python/NumPy/Torch 路径、CPU、线程2/interop1、确定性和 FE_TONEAREST 门保留。

入口消费同一原14 critical profile 的完整首末身份；这不是重做703成员或 installed-tree 全资格。本轮源码审阅也没有重新读取实际主机上的14个文件。

CV_PROFILE 的 qualification 未来字段保持 null。实际派发须以新 AUTH 给真实十例 RESULT/H；入口对成功/完整/来源及七个未变依赖逐字段相接。QUALIFICATION_ACTUAL_BINDING 的 Root 已核闭陈述是来源附件，本独审没有重新读取其全部实际原件，更未把十例资格当成新600步训练已通过。

named checked ledger 正常64次，原32MiB帽不变；计划预约25090090 B。两组 API 共12次实读116612 B，计入该 ledger。原数组 helper 的解析/读取和 critical 库读取仍按明确独立范围记录，不能将64称作整个进程所有系统调用。

单次共同 work/final/H 时限仍为7200/7260/7320秒、2GiB、CPU200；不按组重新计时，不自动延长或重试。Python 阶段门不声称中断每个 native 张量内部操作，运行中的 native 调用仍由原 H 外部限额约束。

SOURCE_FREEZE 16 payload 与 MATERIALIZATION_MAP 16+freeze=17文件、168550 B 完整相接；MF 26 payload、233476 B 与索引逐项一致。所有 profile 本地固定项均加入该 freeze。入口按 AUTH→entry/profile→固定源读门消费实际来源，SOURCE_FREEZE 自身是物化/发表清单，不宣称入口逐字读取了未读取的清单文件。

## 精确差分

FIT_DELTA.patch 对 c1153d17427741326a894efe837ead66b7bb805e 原 checked fit：11 hunks，+65/−26；ENTRY_DELTA.patch 对 a42908a37b36ca06aa3625b42484e4cb6bf6d534 原 selected entry：6 hunks，+68/−27。本轮 JS 正向及反向重构均与两个完整目标逐字相等。

没有修改候选或旧源。报告范围不包含原数据实际重新解析、完整资格结果重新核收、两组实际600步结果、总体泛化或硬资源预算已满足；这些仍须 Root 按冻结合同实际派发并核收。
