# HCSN 首达 / reset 权重编译器：环境恢复版

本目录由本次对话中已执行的源码写入记录恢复。此前 /tmp 工作目录在环境重建时丢失；这里不声称原磁盘文件仍在，也没有把历史结果伪造回原文件。artifacts/recovery_run02 是修正默认路径后重新执行产生的新证据；recovery_run01 保留上一轮恢复验证。两轮使用同一组六个固定案例，不能累计为十二个独立样本。

这是一组可解析 Brownian 首达行为的直接参数编译器：没有 BP、数据拟合、预训练权重或 GPU；它不是通用 foundation model、完整模型训练或 RSI 完成证明。

## 入口与依赖

进入包含 tools 目录的源码根目录运行；本次为持久 recovery 目录，ZIP 解压后则为解压根目录：

~~~bash
PYTHONDONTWRITEBYTECODE=1 python3 -m tools.hcsn.semantic_weight_compiler_20261231 \
  --output /tmp/hcsn-new-qualification \
  --run-label environment_recovery_portability_validation

PYTHONDONTWRITEBYTECODE=1 python3 -m tools.hcsn.semantic_weight_compiler_20261231.integration_check
~~~

完整资格运行拒绝覆盖既有输出目录。默认 repo_root 为 Path(__file__).resolve().parents[3]，因此恢复目录、正式 clone 与解压目录均从各自 tools/hcsn 依赖树加载相同 SHA 的算子，不依赖原临时路径；仍可显式指定 --repo-root。依赖 Python 3、NumPy、mpmath。没有使用 __future__。

六个源码文件为 compiler.py、verify.py、integration_check.py、__init__.py、__main__.py、README.md。依赖源码从 GitHub 的 TrillionniumFoundation/hepta-private-ci、commit 589c5815f21d8612d0dcc931cd27a98addd58649 精确获取；逐字节 SHA-256 核对通过：

| 仓库内路径 | SHA-256 |
|---|---|
| tools/hcsn/first_passage_reset_20261230_r2/model.py | 1790ab7b763d6b97ac48148719cec9d4676778426faf08633a7da7a736f93715 |
| tools/hcsn/first_passage_refractory_20261230_r2/model.py | 5a7d3854c794e1d3b4ddfd019d57afd00213c09e14475ece782276a49bd904b8 |

实际执行仍调用这两个冻结文件的 RenewalOperator.evaluate 和 RefractoryOperator.evaluate；不是重新实现生产首达求解器。

## 数学合同

固定空间单位 state_unit、时间单位秒和起始距离 x>0。令 dX=mu dt+sigma dW，sigma>0，tau 为向下首次击中零的时间，并约定 exp(-q infinity)=0。对 q>0、0<p=E[exp(-q tau)]<1，令 kappa=-log(p)/x：

\[
q=\tfrac12\sigma^2\kappa^2-\mu\kappa.
\]

三个入口：

- fixed_sigma_laplace：固定 sigma，直接写 mu=sigma²*kappa/2-q/kappa。
- pair_laplace：由两个独立目标写 sigma²=2*(q1/kappa1-q2/kappa2)/(kappa1-kappa2)，再写 mu。
- reset_moments：仅用于 mu<0；命中后确定性等待 delay，再从同一 x 独立 reset。给 mean>delay、variance>0，写 mu=-x/(mean-delay)、sigma²=variance*x²/(mean-delay)³。

同时缩放 x、mu、sigma 不改变首达时间分布，因此 x 不参与拟合。固定 x、固定 sigma、固定 delay 都必须精确可表示为 F32；如果选择十进制 .8 的 F32 对应值，必须显式传 float(np.float32(.8))，不能继续声称它精确等于十进制 .8。

两目标的 q 必须不同，kappa 相对间隔须大于 1e-8，扩散方差须正。正漂移存在永不命中的可能；零漂移无条件首达均值无穷。随机等待、移动边界、状态相关系数或耦合单元不在这些逆公式的合同内。

保留原算子范围：abs(mu)<=.6，sigma 在 [.6,1]；无等待 x 在 [.75,1.25]，评价时间为 0 或 [.2,3] 秒；正等待下初始距离与 reset 距离相同，x 在 [.5,1.25]，等待在 [.1,.5]，时间在 [0,3] 秒。

## 准入、不可变性和状态

四个实际 F32 参数按 x、mu、sigma、delay 顺序写入 NPZ，读回后再做区间准入：

\[
\sup|actual-target|\le\inf(absolute\_budget+relative\_budget\,|target|).
\]

默认预算为 1e-7 + 2e-6*abs(target)。编译与导入共用 assess，验证完整 schema、模式专属字段、目标数量、q/p 域、固定 sigma、pair 独立性、周期矩域、unit/gauge、源文件 pins、预算有效性及与安装槽政策的一致性。导入不信任 manifest 中已有的检查数字。清空目标、设置 q=0,p=1 或放宽容差，即使重算普通 artifact ID 也不能通过。

Compiled 使用不可变 bytes 保存实际权重及规范 JSON 快照；返回的 F32 视图不能重新打开 writeability。spec、checks、Compiler.budget 返回防御副本；Compiler、InstalledCell、CellSlot 的普通属性赋值被冻结。Python 反射及模块 monkey patch 不属于这里的隔离边界。摘要用于完整性，不提供来源认证。

失败候选保持当前参数。成功安装或回滚均建立新状态代际，拒绝旧状态或带 elapsed/event count 的状态；previous 参数不能在回滚前通过普通操作篡改。本接口提供 fresh-origin renewal 期望 / 通量，不是样本路径模拟器，也尚未接入生产调度器。

**F32 只指参数存储。实际求值仍是冻结区间算法及 binary64 输出；没有测试纯 F32 GPU 算术。** 验证按单进程串行执行，不声明原算子全局 mpmath 上下文的线程安全性。

## 恢复后的证据

artifacts/recovery_run02/results.json 是默认路径修正后的恢复资格结果：六组 F32 NPZ 往返、独立 90 位密度积分 / Laplace 导数核验，以及十八个目标拒绝案例。积分比较容差为 1e-65；这属于独立数值交叉检查，不是积分程序的形式化证明。

artifacts/recovery_manifest.json 固定这次新运行的十三个文件摘要；artifacts/recovery_integration_check.json 保存新的准入 / 不可变性复验，覆盖十二个重算 ID 的篡改或损坏候选、十种普通写操作、previous 篡改与 generation rollback。

恢复源码 payload 与 hash 另外保存在 semantic_source_payload.json、source_hashes.json，并备份到函数存储。历史报告的 6/18 和 8.42 秒只能作为对话中的历史对照，不被当作此次新文件的原始证据。当前报告明确标记同一资格面板重复运行，不新增独立样本；上一轮恢复 metadata 保留于 artifacts/history。
