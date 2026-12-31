# Trillionnium / Hepta 最新主线增量审计 V32

本报告固定比较 hepta-private-ci 的 `ce74c9f0c8a7d09748f91271f39b8fe4f5457853` 与 `305348a50f1679a5c3e1c618a7143ae3824d9773`。用户侧工作日期为 2026-12-29；仓内文件和运行回执中的 2026-12-30/31 日期按原件保留，不能据这些日期推断本会话持续时间。

## 当前结论

最新主线已有可核对的固定金融场参数编辑、两 Cell 静态耦合和物理时钟编辑结果。这使“产生一个有严格局部误差界的参数候选”更具体，但尚未形成 Trillionnium-Chain 上的去中心化训练、独立评价、确认、普通运行时采用和下一请求的完整闭环。R9、R10 的原结果明确保留 adopted_by_runtime=false。

本次完整树差分覆盖 70 个提交、555 个文件，其中 548 新增、7 修改、0 删除；research 348、tools 207。56 个根对象中 54 个相同，生产 codex-rs 与 .github 均未改变。GitHub compare 只返回 300 个文件，因此补做分层树差分，不能把300当作完整总数。大量新增是原始运行/收取证据，提交数与文件数不等于新功能数。

本次全文读取9份说明和7份原始结果/回执/XML，并核对全部16个文件的 Git blob、长度和SHA256。555是路径和对象身份覆盖数，不是555份源码的语义审查数。独立标准库读取器执行一次，54项保存字节与标量算术核对通过，程序内0.012098923001758521秒，调用回执0.135043061秒；新增金融求值、ODE、训练、模型前向和原生执行均为0。

## 新增证据及其适用范围

| 部件 | 原始证据确认的事实 | 对原目标仍缺的部分 |
| --- | --- | --- |
| R8 稳态率直接编辑 | 原RESULTS的8门全真；真实7次solve、10次query。F64/F32实际字节与精确有理c一致，保存的rate区间到1/2的最大误差分别通过1e-10/1e-7原门 | 固定单Cell、固定金融FIELD；未给跨来源任务收益、独立评价和链上采用 |
| R9 两Cell静态耦合 | 两种格式均accepted；从实际字段读回，保存q<1且e=残差/(1-q)，均通过冻结门；新网络前向迭代0 | 这里的收缩是固定稳态映射性质，不能替代实际脉冲网络运行、持续在线更新或共识性质 |
| R10 活动时钟 | 保持原漂移字节，实际s在[1,3/2]；从保存均值区间独立重算1/(s m+h)，两个格式均通过原门 | 活动段时钟改变动力学，物理不应期h保持1/5；并非把全周期任意缩放即可，运行时采用仍false |
| R5 金融首达/reset | 原SUMMARY的10门全真；1次solve、2次query、1次reset、1次exp | 固定q=1的贴现首达与状态导数，不能作为有限时间计数、通用模型或金融参数梯度资格 |
| R11 Q58/HIA消费者 | 有26,456字节表示方案与消费者源码；README明确尚无本模块表、ELF和数值通过结果 | 真实表构建、HIA编译和数值消费尚待执行 |
| 正重心状态投影 | 原说明保留12例36点，21点通过、15点失败，全部12例至少1失败 | 本次只全文核其结果说明，未重取18MB原归档或重跑；不能用进程exit0覆盖科学失败 |
| NDU时间一致界 | 原JUnit有同一UUID的8个测试、0失败/错误，SHA与说明相同 | 原收取TERMINAL仍passed=false/scientific_tests=null；测试成功与原整体收取失败并存，不覆盖生产模块 |
| NDU F64 residual32 | 原RUN_RECEIPT仍passed_before_final_exit=false；完整资格未通过 | README记录P08原期限失败、后续案例未尝试；本次不重试或调整原门 |

## 这次独立核验实际做了什么

R8用原RESULTS内hex重建实际F64/F32字段，并与保存SHA及二进制精确有理数比较；从两个rate端点独立计算最大目标误差。R9从两格式六字段的hex重建字节并核对保存有理值，检查保存残差、收缩因子与误差界的精确关系。R10独立重算正分母的区间映射及到2/5目标的最大误差，确认原漂移字节保持。

这些是保存材料的身份和标量关系检查。R8的完整ODE残差、R9全域Lipschitz常数和R5所有误差证明没有在本次重新导出。54项检查也不是54个独立任务或54次模型实验。原上游计算成本不能从R9/R10的边际编辑成本中扣除。

## 对链架构与实施的直接影响

可以保留已经具有明确输入、字段、误差门和原始回执的候选生成部件。链上应记录候选身份、评价协议版本、有效费用、保管位置和采用状态；这些有限结果不能直接转成共识权重或奖励资格。只有普通Hepta消费者实际载入相同字段并完成下一次请求，持久化/授权/撤销/重开等验收才能前移。

目前原31项blocker的闭合条件保持不变。B08仍要求预冻结heldout、retention和实际用途门；B18/B28/B31仍要求普通Owner和模型请求的持久接线。555文件增量中生产树不变，支持“研究部件在进步，生产闭环尚未接通”的判断。吞吐实验还必须计入候选产生、数据获取、验证、持久提交和采用的全链费用；单次标量编辑耗时不能报告成网络TPS。

## 原件导航

- [固定主线提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/305348a50f1679a5c3e1c618a7143ae3824d9773)
- [R8原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/305348a50f1679a5c3e1c618a7143ae3824d9773/tools/hcsn/stationary_rate_edit_20261230_r8/run_v1/RESULTS.json)
- [R9原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/305348a50f1679a5c3e1c618a7143ae3824d9773/tools/hcsn/coupled_stationary_field_20261230_r9/run_v1/output/RESULTS.json)
- [R10原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/305348a50f1679a5c3e1c618a7143ae3824d9773/tools/hcsn/physical_clock_edit_20261230_r10/run_v1/output/RESULTS.json)

本包的 COMPLETE_FILE_DIFF.json、COMPLETE_DIFF_SUMMARY.json、SAVED_BYTES_AND_SCALAR_REVIEW_V32.json、review_saved_delta_v32.py 和逐件原始GitHub返回可独立复核。selected目录严格保存远端全文字节，不覆盖上游仓库。
