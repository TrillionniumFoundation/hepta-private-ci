# 相关仓库的增量进度复核

2026-12-20（America/New_York）；本轮后段重新读取六个相关仓库main，以免早期固定版本审计被误解为最新安装状态。下面是读取到的源版本，不是全部分支逐行覆盖或安装端身份声明。

| 仓库 | 重新读取的main |
|---|---|
| hepta-private-ci | `dd25ea192c1be82044066706d38d894f74865ee6` |
| hepta-papers | `4ba80cae8f831747a7df2a07fedfd315ed1aeb5c` |
| Hepta | `a2bc7dd6d479ca667098b83bc4c9fcce87e92580` |
| hepta-runtime | `7c9ed8d93ea3e5b976375315abef3526135ece5b` |
| HeptaTorch | `30e8d649009b0b5a82dffc2c973a417fe3b89ae4` |
| Trillionnium-Chain | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` |

## Hepta：增加有界执行与观测证明

相对早期审计e3ff51605c1bb3cdfce11f734d9b73096b1fa20b，main前进23个commit；比较返回108个文件项。新增内容主要包括调用/返回借用、观察到的heap与内存轨迹、Lean模块核对及跨host候选preflight。读取[跨host协议](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/docs/HIA_CROSS_HOST_CANDIDATE_PREFLIGHT.md)与[native counted准入](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/docs/hia_native_counted_admission.md)，两者都明确有限输入和原执行所有者的成立范围，不能由源码或离线fixtures直接宣布安装资格或通用语义细化成立。

完整读取新旧HIA_SELFHOST_CORE_SUPPORT.json并作递归JSON比较，只有四项source_identity摘要变化，能力字段相同。该事实支持继续沿用早期报告针对该支持表的容量解释；它不等于23个提交无实质价值，也不替代对新增formal/transport流程的执行。

## Runtime：修复显式源码配对

相对818d86257d05f859e81ceff25f2f86e8f78e9d4c前进1个commit，三个变更文件为common native workflow、源码配对说明和对应测试。新的[源码配对说明](https://github.com/TrillionniumFoundation/hepta-runtime/blob/7c9ed8d93ea3e5b976375315abef3526135ece5b/docs/HIA_SOURCE_PAIR_INTEGRATION.md)统一选择Hepta 2d69147fba56a459417a461ac4fb9e2bdcd40bf3。文件解释了旧common路径与当前catalog不同导致的前置拒绝，并要求新pair独立完成原cold、Typed和MCP/SSH门。

这不是当前Hepta main的自动配对，也不是本轮已观察到的安装版本。三个变更文件未触及weight_ridge/cohort/forward数值实现，之前的128×28特征/输出容量差距及完整head安装要求仍适用。本轮没有借配对变更修改已安装服务。

## HeptaTorch：新的有限IEEE结果，完整门仍HOLD

相对详细读取的b865ba773ff84999e10c45f67ba4379729d0d0af前进13个commit。compare接口只返回300个文件项，不能将该清单当成所有变更；此补充定向读取当前README、完整验收账本及相关新增算术说明。

[complex IEEE操作次序修复](https://github.com/TrillionniumFoundation/HeptaTorch/blob/30e8d649009b0b5a82dffc2c973a417fe3b89ae4/tools/current_runtime/complex_ieee640_operation_order_v1/README.md)报告新镜像640/640固定用例通过，原526/640和114个失败身份保留；接受策略含4-ULP和指定符号/非有限分类，1280个component words中852个bit-identical，不能写成全部位相等。文档限定no-AD实Tensor与complex scalar及列出的回归域，完整complex AD、任意IEEE输入和默认提升仍需各自资格。本轮读了公开记录，没有重新执行其native矩阵。

当前[full-acceptance.json](https://github.com/TrillionniumFoundation/HeptaTorch/blob/30e8d649009b0b5a82dffc2c973a417fe3b89ae4/compatibility/full-acceptance.json)仍为status=HOLD、whole_pytorch_rewrite_complete=false、closes_any_full_gate=false，17个完整gate均OPEN或IN_PROGRESS。部分当前镜像完整有限gate已有执行，不能被错误抹为没有任何测试；同样也不能推成accelerators/distributed等完整子系统闭合。故HIA对本PFT方案的作用仍是承载明确数值内核和可核验状态流程，尚未有本轮HIA Transformer逆更新实测。

## PFT主线与证据位置

hepta-private-ci main仍为早期读取的dd25ea…，本轮推导、27次强基线、V2失败和fresh V3在独立research分支连续发布，不能将它们写成已并入main产品。Trillionnium-Chain main也仍为59bd6ae…，原训练只读材料结论不变。hepta-papers main记录为4ba80ca…；原PFT最新修订论文的详细结论继续绑定已审的revision分支069256a6…，本次main读取不能替代该论文分支审阅。

本补充没有新增云分配、HIA模型训练或部署；此前Colab/Kaggle阻塞与CPU回退继续分别记账。
