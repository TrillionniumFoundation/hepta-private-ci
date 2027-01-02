# 固定 dual 条件反馈：实际资格与复现

当前科学源码提交：[5b068d1927e00699835ff7c5f02a4642e3a96445](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5b068d1927e00699835ff7c5f02a4642e3a96445)。本页登记当前有限数值面板；完整物理传播的后续资格使用自己的协议和原件。

## 结果

同一份六文件冻结源码、同一组输入，分别在本地和 HeptaRuntime 管理的 Colab 私有 CPU 子进程通过 **2,129 项检查**。没有把两个平台的重放相加为独立任务。

| 项目 | 单次当前运行 |
| --- | ---: |
| 正向固定状态案例 | 25 |
| 正向根预算拟合 | 3 |
| 预期拒绝案例 | 18，分 13 组 |
| 75 位独立参考调用 | 28 |
| 反馈求值入口 | 335，含 320 成功及 15 预期异常 |
| 根拟合入口 | 6，含 3 成功及 3 预期异常 |
| Tower 内反馈调用 | 288，已包含在 335 中 |
| 实际面板最大联合计数表 | 81 行 |
| API 联合计数表上限 | 4,096 行 |

检查数混合数值、精确合同和源身份断言，既非任务数也非科学独立样本。候选实际计量为 root_cost_rows 828、joint_rows 677、cavity_terms 1229、tail_derivative_rows 198；它们是不同内部工作量，不能相加当成独立问题。

本地科学段约 2.162 秒，Colab 约 1.500 秒；这些是各自驱动内部 wall time，不包含源码准备、依赖 import、云配置、结果回取和审阅，也不是公平性能基准。没有 GPU/NPU 使用需求。

| 环境 | Python | NumPy | SciPy | mpmath |
| --- | --- | --- | --- | --- |
| 本地 | 3.12.16 | 2.3.5 | 1.17.0 | 1.3.0 |
| Colab | 3.13.18 | 2.4.6 | 1.16.3 | 1.3.0 |

## 冻结源码

| 文件 | SHA-256 |
| --- | --- |
| ../fixed_budget_feedback.py | e75cd4c0891d7c54b4720b02388dc25b0941f1e89bab33e17bc96311d9a6bbbe |
| ../count_potential.py | 42c5a7ad242649a1b4cc212bdef1f7585820af180d078e17cdb73e4631165546 |
| ../entropy_control.py | 241a63496ae962724be3568aacfdb91ad10b4e9782b610c2f9ea3157e13b7abb |
| ../transient_reference.py | 8cb1147c18e9562ee0926792226d8d9431e9d97091b32af4bdda6809f5544888 |
| independent_reference.py | efaa57354c39ea68e7645b136fc41948a65b4838818afc93a95db3e23583d40e |
| qualify_feedback.py | f813ae5b225d43677a88448574a6e692d862d0dffc7a1dba16e02f683bece75c |

本地与云端 SOURCE_FREEZE.json 逐字节相同，SHA-256 为 ad8f683004653108891def5e9506b752c1a901c6637ebd65e122b07a6561ba3d。原始来源无需另复制一套冻结源码到仓库；上述固定 commit、源清单和逐文件回读构成复现身份。

## 覆盖与独立性

25 正案包括 1／2／4 cell、链／环／完全费用图、零资源权重、不同物理相位、安全／越界／终点、根 64 后的 65／66 历史、大起点分离时钟，以及四个已发现浮点问题。根风险目标为 0.08、10⁻⁸ 和 0.9；后者无需附加 dual。拒绝范围包括字段、标量、负 dual、温度、elapsed、精确余时、根状态不一致、非法历史和相位、工作量／费用跨度，以及拟合概率端点和初始不可避免超额。

独立参考在 75 位精度下重新实现 Brownian 首达 CDF、联合枚举和直接求导；不调用候选 CDF、解析导数或费用 helper。候选线性、HJB 与风险鞅残差属于附加有限点检查，没有替代该独立参考。

单事件 tower 以独立被杀 Gaussian 和首达年龄密度为一步核，在 split=0.25 积分到位置 5。48／96 阶结果：

| 阶数 | 质量绝对误差 | 条件风险期望绝对误差 |
| --- | ---: | ---: |
| 48 | 2.992×10⁻¹³ | 3.023×10⁻¹³ |
| 96 | 3.903×10⁻¹⁵ | 4.269×10⁻¹⁶ |

活动尾的解析 Gaussian 包络数值约 4.9823×10⁻¹⁹。未使用区间包围；求积误差、浮点误差和尾包络没有合成全可达域严格界。风险数值门 5×10⁻¹² 是数值合同，不是严格向外机会可行性证明。

## 原件和云生命周期

- [本地结果](qualification/local/RESULT.json)、[本地案例](qualification/local/CASES.json)、[本地源清单](qualification/local/SOURCE_FREEZE.json)。
- [Colab 结果](qualification/colab/RESULT.json)、[Colab 案例](qualification/colab/CASES.json)、[Colab 源清单](qualification/colab/SOURCE_FREEZE.json)。
- [去标识云回执](qualification/colab/COLAB_RECEIPT_REDACTED.json)、[完整 stdout](qualification/colab/stdout.log)、[完整 stderr](qualification/colab/stderr.log)。

云结果 RESULT.json SHA-256 为 61133c7e56ae5bfd7e640a575d7f413c93e05aa11705aedd055249df767f5a23；CASES.json 为 959038d4c24dbab00ab8c97d88c926b1be3c1995a94f9052cf4cc075f39695ac。六份私有输入总 68,551 字节，前后身份核验一致。任务使用已认证空闲 CPU 账号并新建自有 runtime；申请、科学 kernel 启动和释放分别 1 次。状态 COLLECTED，科学执行已停止，自有 runtime/kernel 释放均确认。账号、端点、kernel 与 provisioning 身份仅在私有操作原件中保留，去标识回执保存其摘要。

此新任务的成功与释放不关闭历史 B9 的 UNKNOWN 云副作用。

## 历史计数更正

本地早期 v1 仅在 fit 次数上手工记录三项成功，漏计三项预期拒绝。v2 给 fit 入口加真实调用计数；候选、独立参考、案例与数值结果不变。[history/HISTORY.json](qualification/history/HISTORY.json)保存说明，原 RESULT／SOURCE_FREEZE 和 driver 差量一并保留。该记录用于审计修正，不是另一活动方案。

## 复现与范围

在固定源码 commit 下、安装上述科学依赖后，用新的 Python 进程运行：

~~~bash
python tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/qualify_feedback.py --output /tmp/hcsn-feedback-run
~~~

输出目录必须尚不存在。驱动先冻结六源，再从冻结副本导入和运行，结束后核对源身份。每次运行的环境、计数和原件由其实际输出负责；其他依赖版本不继承此结果。

本入口完成给定状态的有限条件数值和单事件确定性 tower。路径采样、native/HIA、设备执行、owner 写入均为 0。控制幅度、参数校准、任意多步误差、大图资源树、真实 NDU／任务收益继续单独验收。新增理论见 [THEORY_EXTENSION_ZH.md](THEORY_EXTENSION_ZH.md)，原 V2 THEORY／README 与 SOURCE_MANIFEST 的冻结字节保持。

