# 审计期间主干更新的增量核对

初始盘点和49个Hepta crate审计固定在 `26eb2d635916be55600fdd1c47cc4d07d24e2805`。执行期间重新读取主干得到 [8308c4311be34fd59997d52ecc6ed3e7db662fb5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8308c4311be34fd59997d52ecc6ed3e7db662fb5)。

两个快照之间恰好新增40个文件，全部位于 `research/wsp_continuation_20261226_29b5/`；Rust、Cargo、HIA、模块地图及现有生产调用链没有变化。最新快照有20,626个leaf路径，仍有6,970个Rust文件、239个Cargo.toml和30个HIA文件。

核心代码审计及本轮原生测试基线仍适用；最新WSP研究另外纳入。研究分支通过双父提交 [6355749ec7fbbd5a0024de48a3740d4a67b55cce](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6355749ec7fbbd5a0024de48a3740d4a67b55cce) 合入该主干更新，保留双方历史及并行工作。

## 对全局 NDU 方案的关联

最新 [Direct/Adam报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8308c4311be34fd59997d52ecc6ed3e7db662fb5/research/wsp_continuation_20261226_29b5/comparison/E6_Direct_Adam_Comparison_20261226_ZH.md) 比较固定E6研究模型上的同一49维共同头部修改族。两种候选在TRAIN上改变相同两个安全停止动作；新世界中两个候选的pooled mean均下降，18组总体统计验收门全部未通过。Direct的经验J提高主要来自更低尾部风险与较少调用。

完整任务定义需要同时声明质量、风险、成本及验收约束；标量J提高不能解释成每个质量指标都提高。TRAIN行为等价和小权重距离也不足以保证新状态行为等价。本轮NDU设计固定外部任务目标，并分别报告真实质量与完整成本。

上述WSP实验由并行研究工作完成。本轮读取报告及公开回执，没有将它计为本轮新运行或重新验证的私有模型结果。主干再次变化时，应按新快照继续增量核对。
