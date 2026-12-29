# 初态 HCSN 到原四媒体头：实际接合结果

本目录保存一次真实 HeptaRuntime 运行的原件。源码位于 [initial_state_media_v1](../../../experiments/multimodal_output_portfolio/initial_state_media_v1/)。SOURCE_FREEZE、CONTRACT 和 VALIDATION_PLAN 保留运行前原字；实际状态以本报告及 EVIDENCE.json 为准。

## 结果

- 原 H：rog / 1a2c03fa032-49c7-11e03；正常 exit 0，完整、持久日志与两次 EOF 已收齐。
- 9 个固定案例、122 项检查通过；Root 对保存原件另完成 92 项身份、字节和计数检查。
- 原模型初始化 1 次、原媒体模型构造及其 seed 初始化各 1 次、新投影初始化 1 次。
- 2 次 composite forward：encode 2、refine 4、projection 2、head 8；第一次图 backward 1 次，成功 1 次。参数更新 0 次。
- 47 个参数块、841573 个参数词；15237 词冻结。19 个块有梯度，其中 11 个 body/projection 的完整梯度数组共 65408 B 已保留；另外 8 个 head 梯度只保存完整字节哈希、形状及非零数。
- 前后全部参数哈希相同；10 件源码及 freeze 共 11 件身份前后一致。
- codec emit 尝试/完成 14/14；decode 尝试/完成 18/15。3 个损坏容器按预期抛错并保留 wire。

| 模态 | 实际状态 | wire 字节 | canonical raw 字节 |
| --- | --- | ---: | ---: |
| text | REJECTED_EMPTY_UTF8 | 0 | 0 |
| image | READY | 3172 | 3072 |
| audio | READY | 32044 | 32000 |
| video | READY | 12616 | 12288 |

原 seed 的文本头立即输出 EOS；空文本没有替换、重采样或隐藏，且正确阻止 owner_payloads。另三种容器可按原有界 decoder 转换。这里的 READY 是 Python 转换结果，没有 native Episode 支付、授权或 ACK。

## 目标与梯度范围

固定路径为 audio、image 两次 refine。原 InitialStatePortfolio 的 encode/refine 和原 NeuralMedia 的四个 head 均保持原字；新层仅是 FP64 的 96→16 affine+tanh 投影，再显式转换 FP32。

四个原 soft_quality 的实际值依 canonical text/image/audio/video 顺序为 0.15359541773796082、0.914879560470581、0.9996662735939026、0.915501594543457。固定终值 m=(mean(q)+min(q))/2−1−19/64 为 −0.8471219539642334，Phi_2(m) 为 −1.3981441259384155。这些是明确合成 fixture 的机制数值，不是自然质量分数。

Phi_2 的导数在该域为正；本固定共同 flow 只把联合质量梯度作共同正数缩放。本次实际验证连续图的接线、未观察输入不变性和输出拒绝行为，不产生动态 portfolio 优势、真实 serialized-byte 导数或自然媒体训练收益的结论。

每 forward 的结构 dense-weight MAC 为 772884。该数不包含激活、affine flow、反向、复制、hash 和 codec，不能代替 Episode 完整报价。原 MP1 和 200M 限额没有改变。

## 原件与边界

完整 RESULT.json 为 1176864 B，SHA256 5a230ca5add42e3762693effb731ea8018f4754fa736d989a85bf9e23ff1792d。EVIDENCE.json 保存原 UTF-8、18 个固定版本 binary-read 原响应、H 开始/终态/全日志、物理 RUN/child 流、前后 file_info 和 Root 接合检查；51 个内嵌字节产物逐件回核。

失败保留范围是已经提交的 Evidence、调用计数和已返回 wire 前缀。第三槽序列化失败保留前两个 wire 的检查已实际通过。任意 head/反向中途异常的局部 tensor 或部分 .grad 没有完整快照保证。

源码候选 025c106bb0741e6ee06cb2e9cc3d97daa279ef4c；独立源码审阅 cfcb45a9956bd6cead5b93863977b894b176d0ae；Root 审阅 614fbada066b762dbabf704d288d5442d2eb282c。
原 intent 38537e4fab417086e725c0e2c23f2befd3793e21；START 9f44aaca0fa1c1936adfc18e5ddd3860813dfdd2；actual 0d5fed21120d0b8f6bffcd37ca5bd1b01514cda1。

原 InitialStatePortfolio 来自固定 main 6bb85878eed3cacb0e1f11a18efcae0d610e734e；原媒体头/codec 来自历史 0da0c244afc878464e9e68d2667eeb763213cf32。研究分支原先缺少这三件源，本次按其完整原字恢复；已存在的 affine model/config 未改。

递归 Jπ/S 训练、真实自然配对 bank、自然媒体 decoder 训练、physical law/clock、同账户 Port 和 HIA 原生数值执行仍须各自的真实接合与验证。
