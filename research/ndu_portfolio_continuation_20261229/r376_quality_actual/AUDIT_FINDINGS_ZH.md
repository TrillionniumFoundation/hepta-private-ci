# R376 已保存质量双臂：独立数值审计实际结果

## 结果与执行证据

唯一一次保存数据审计已完成：H/ROG job `1a2cb1424a3-13a23-264c`，request digest `fc34cc3dae323c71929525524ae1bdd35b9619f2b79ce2f55d172d7af7f16641`，idempotency `ndu-r376-quality-saved-audit-282018-v1`。H authoritative terminal 为 succeeded / exit 0；stdout 1315 B、stderr 0 B，均完整 EOF，无截断、无超时或自动重试。

执行前42件完整源码包为 Git blob `6f510c7efe5bd35b53173d166ca6137f2a72de1b`，351005 B / SHA256 `014e0a57a375e276f3c55f99315bae1be265478da74a7307d1165825596c24c1`，已全文回读一致。独立审计源码58620 B / `361ea2ea09fe5e51a9cce7bd5aa2966273a936b5a7c3e787dea0003007536e00`，执行前范围25348 B / `30e9346dee8c40a8cfa3c3d8fd795523940a0eeec75ae14cd0c1bbbf4e52e193`；两件ROG原字节全文回读后才启动。

实际44,099项检查、0 mismatch、0 primary/integrity/retention error。原121件保存文件前后完整读取并核pin一致。审计覆盖72候选、12个训练incumbent、8个heldout前向和6个baseline的98份完整叶分布，另核1份原声明target-copy常量上界，共99份分布、25,344个标量（其中256项是声明常量展开）。72候选的18,432个原机器标量全部保留在CANDIDATES.jsonl，未取子样本。

本次新增99次整数平方根用于保存算术；0模型导入/前向/反向、0训练、0迁移、0隐式NDU根、0pickle加载。H请求CPUQuota100、MemoryMax512MiB、timeout120秒；实际内部CPU90/95秒、AS512MiB、单核[0]、nice15、FD64、FSIZE4MiB。程序报告wall 0.44823492399882525秒、user CPU 0.37326699999999996秒、system CPU 0.039557999999999996秒、maxRSS60768KiB。没有用这些审计工作替代或增加原训练计数。

## 所有候选的门与选择

两个臂各36个候选、每轮完整评6个eta。每臂每轮选择trial 1（从0编号），即eta=1/128；共12次严格接受更新。每轮trial 0（eta=1/64）未过G且image相对门失败；trial 1至5均通过两个接受规则。两个接受规则对全部72条已执行候选的结果逐条相同，不只是最终结果相同。

| 检查项 | 全部72候选通过 | 失败 | 额外排除G已通过的候选 |
|---|---:|---:|---:|
| 全局F严格改善门G | 60 | 12 | 不适用 |
| image相对不退步门 | 60 | 12 | 0 |
| speech相对不退步门 | 72 | 0 | 0 |
| image训练baseline门 | 72 | 0 | 0 |
| speech训练baseline门 | 72 | 0 | 0 |

全部候选的baseline比较均严格低于阈值，没有候选恰等于阈值；相对门通过的候选也没有恰等于incumbent均值。初始speech零head在baseline边界上，64个损失逐项等于silence，不能笼统说质量约束在整个问题中都不active。正确结论是：**在本次已执行菜单中，质量约束没有额外排除任何G合格候选，因此没有识别出质量接受层的增量效果。** 12个image相对门失败候选本来已被G拒绝。

严格门独立用Fraction核全部机器叶均值、方差与P128整数平方根包络；阈值逐候选精确核为lift(1e-4)×eta×lift(saved slope)+lift(8e-12)。相对与baseline门没有容差。每轮完整六候选在完成记录前出现，first-eligible与实际chosen_trial一致，所选候选完整内容与下一轮incumbent连续，12个严格U方向检查均通过。

## 两臂是否相同：保存证据的层次

两臂初始44项记录参数身份、最终44项记录参数身份相同。全部6对incumbent、36对完整候选叶向量、每轮方向slope/group摘要、所选标量及初始/最终validation/test全部保存数字相同。

还对原私有Torch-save ZIP用标准库完整读取storage并验CRC，不执行data.pkl。最后一次CURRENT的44项、GRADIENT_POINT的44项、GRADIENT的39项，以及image/speech × validation/test四组最终输出的全部storage，按存储索引逐项长度/SHA256一致。最终44参数身份哈希多重集与CURRENT原storage接合。最终JSON MSE和continuation直接与保存storage字节匹配，speech有效长度与冻结normalized输入身份接合。容器hash因label/generation元数据不同而不同，未把这种差异当成模型分离。

**不能补成不存在的完整历史：** 原Evidence.tensors会覆盖同名CURRENT/GRADIENT_POINT/GRADIENT。保存的完整梯度仅最后一轮；前5轮完整梯度数组没有留下。第1至第4次更新后的完整参数文件也已覆盖；第5次更新后的状态有最后GRADIENT_POINT，第6次更新后的状态有CURRENT。早期方向和逐块记录是摘要，不能从相同摘要证明每个未保存梯度元素相等。本审计没有恢复或重跑这些缺失值。

generation在原Fence构造中含label。跨臂与下一轮generation字符串通常不同。审计核的是各自generation的来源接合和实际叶内容连续，未使用generation字符串作为跨臂参数等价证明。

## train、validation、test结果

下表两臂相同，展示精确机器叶均值转成普通十进制后的数字；全部原展示均值和精确分数仍在原件与DISTRIBUTIONS.jsonl中。Torch reduction展示值与精确叶均值可能相差末位1 ulp，没有改写原数。

| 数据 | 模态 | 初始MSE | 最终MSE | 相对变化 | 最终低于本split mean-image/silence基线 |
|---|---|---:|---:|---:|---|
| train | image | 0.06759919142374103 | 0.06453786529725072 | 改善 | 是 |
| train | speech | 0.004929705529560645 | 0.004858132551530392 | 改善 | 是 |
| validation | image | 0.06570287178602266 | 0.06503118360010170 | −1.0223117615% | 是 |
| validation | speech | 0.00030650454992974256 | 0.00036035934347344563 | +17.5706342878% | 否 |
| test | image | 0.06533002390810382 | 0.06368678204312600 | −2.5152935307% | 是 |
| test | speech | 0.00016265650779913750 | 0.00021703996416132227 | +33.4345407374% | 否 |

训练image的mean-image阈值约0.08860913371399239；训练speech的silence阈值为0.004929705529560645。门保持的是train固定64+64机器损失平均。validation/test语音退步且劣于各自silence基线，与train门通过并不矛盾，不能将此run写成heldout语音被保护或全模态质量提升。开发heldout此前已暴露，不是pristine confirmation。

完整平均、最大值、p50/p90/p95以及F/U均作来源接合。显示摘要的舍入一致性边界执行前已冻结；它们不参与精确门。对既有U只代入H检查残差与分母，没有重求隐式根，也未把浮点残差诊断升级成严格根区间。

## 原科学工作与边界

原4013事件完整接合1664F/192B，dense MAC 8,243,642,368、block events1,224,704、logical output bytes259,850,240，两臂各半。独立保留迁移2F/2B、MAC9,908,224、block1,472、output312,320。原implicit103F/16B、8240 bisection iterations、原144isqrt均单独接合。本次99isqrt属于保存数值审计。

审计没有从所有原target和候选完整输出独立重算未舍入Tensor MSE，也没有证明底层Torch reduction的真实误差桥。已资格的是完整保存机器叶的三门及记录一致性。最终原重建Tensor存在，但没有加载模型或用其补训练、重新选择样本。完整物理成本仍未进入当前目标；本run也不支持全网络全局最优、未来分布质量或质量臂优于control的结论。

## 交付

完整包包含审计代码/冻结范围、36件原源码及合同、静态AST记录、7件实际审计输出、H原launch/status/双流、逐质量约束汇总与collection元信息。CANDIDATES.jsonl为540487 B / `9119df75654851af49546a937b843efcaf58d6b174613d2ecf55406bcb3b98d5`；RESULT.json为58729 B / `502c73af47a8a08aa87c9dfa92f8cb42e9e22b79cd6f1bcfdfe651f06327cce7`。完整私有原archive仍由根单独运输，本任务不重复打包它，不改普通Git refs。
