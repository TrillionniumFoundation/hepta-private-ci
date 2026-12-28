# H2 真正父状态生成与完整反向：V3R1 supervisor 修订

本包是尚未执行的 V3R1 固定资格源码。原 V3 manifest `e788b9c846ae69808a8b42668d1eaa2cd98842ad2e25a81e20903c2e760daeab` 因 H2-PIPE-01 保留为 HOLD；新版本只修 owned process group 超时清理、有限管道排空和真实 EOF 门，并换独立执行 key/目的路径。数学 profile、九核、187 依赖、五前向一反向及原资源上限不变。详情见 `SUPERVISOR_REVISION_ZH.md`。入口是 `source/run_h2.py`。它安排五次完整 N2 前向和一次中心完整反向，随后由独立进程逐图、逐字读回。不会根据结果改方向、改费用或再跑；不会把诊断终端、有限方向差分或已曝光两行称为硬质量改进或泛化。

两个输入固定为原 development ordinal 2/3、P18_08/P31_06。原观察、原 F32 对和原 23 块及 kernel 从既有原件加载；B2 58 数组检查点恢复全部三个 owner 后预先选择原 shared owner。并非把后来的 paired 训练权重或七视频权重作为起点。没有新目标、目标描述正文、encoder 调用或新样本选择。

## 真实恢复与版本边界

原 core snapshot 的 manifest 是 `c75ca03ac41af7af9c455ad718d65abb1d7f66410142fb6ef0af641dd58175f7`。文件系统替换后，九核均从真实工具原文或缓存恢复并逐字核同。仅 `h2_reverse.py` 使用已确认的 B01 修复：`terminal.get('output_gradient')` 支持已由前向准入的 `retained_hard_constant` 无梯度分支。旧九核和旧审阅不被改写。精确旧新 pin 在 `metadata/CORE_EXACT_RECOVERY_AND_B01.json`；本外层是新作者恢复版本，不冒称丢失外层的同字副本。

187 件 paired V2 依赖完整原字继承，manifest 为 `aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe`。`h2_contract.QVI_SOURCE_SHA256=437cfd…` 是未被运行路径消费的历史概念合同 marker；真正准入的 `qvi_batch.py` 为 `40bb9a0d…`、`ndu_weighted_driver.py` 为 `12ac94ca…`，不得混用。

## 实现闭包

每个非根节点消费自己的 parent400 和 current raw。每条边运行原 16 ticks，重新 readout/head 一次，只对选中的模态 raw 做 1/2 carry 更新，未选模态原样沿边传播。旧替换算子中把 selected previous 清零的反向语义没有被复用。终端 output bar 经 tanh 一次转为 raw bar；来自未来节点的 raw bar 不再乘 tanh。状态、readout、事件概率、驱动、当前系数 psi 和 critic/value 的两条链共同累加。

原 kernel 仍明确使用原 depth/2 与旧 remaining(depth)/CAP 特征；新路径实际剩余预算另账。此保留不等于证明这些可见特征对未知目标充分。旧 23 块及偏好头权重固定，但 rho/kappa/A 随当前状态按原函数变化，其导数不被冻结。

固定每行 73 状态、72 条实际边、9 决策节点、36 两原子 C0。五次 N2 共 730 状态、720 边、11,520 ticks、360 LINEARIZE；中心一次 N2 反向 72 VJP。中心全部 146 节点真实输出 584 payload；四个差分端点不额外调用 hard codec。每个输出完整原件均保全，不使用硬质量评分。

## 启动前门

1. 根发布并给定新 manifest、commit、`ROOT_SOURCE_REVIEW` 与一次 `ROOT_RUN_BINDING`；模板中的 null/占位符必须被真实原件填入。本源码不能给自己授予执行权限。
2. `executor/prepare_install.py` 对完整源码 ZIP create-only 安装、逐成员全 SHA/CRC/EOF 回读及 AST/compile-only；不导入候选。
3. `executor/preflight_inputs.py` 逐字只读 24 个既有文件，共 37,878,607 字节；不把 NPZ/embedding 解码成数值。要求原 ROG Python/NumPy/native，且现场至少 28 GiB 空闲。
4. 根唯一派发 normal。实际数学、资源耗用、完整归档及独立 reader 成功与否均未知；任何真实失败保留，不降低上限或更换方向追求通过。

资源、费用与证明范围见 `PROTOCOL_ZH.md` 和 `RESOURCE_AND_RETENTION_ZH.md`。机器协议 `PROTOCOL.json`，执行模板在 `templates/`，依赖及精确行数在 `metadata/SOURCE_LAYOUT.json`。整个资格不是训练步，也不自动接纳新权重。
