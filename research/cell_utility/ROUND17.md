# 第十七轮　代理评分、实际使用与跨端组织的条件

[19:54 增量审计](recheck/DEC26_1954.md) · [4,410 项固定回归](recheck/COVERAGE19.md) · [五台真实设备上的合成消费](budget159/service/collect/paired/devices/README.md) · [独立抽查](budget159/service/collect/sampled/README.md)

**本轮最重要的失败是四教师合训收益依赖分组。** [固定布局的局部头融合](neuro_joint/student_teacher_headfusion/README.md)在四组时六条已有分布都胜过集中岭头，二十四组都落后。把旧数据留作开发，冻结程序再抽 64 条[新分组和换教师顺序](neuro_joint/student_teacher_headorder/README.md)。保留原分组只换序，56 条在六项上同时获胜。只重分组是 13 条，两者都改仅 11 条。未满足预先规定的过半下界。这个单侧检验用于确认改善，未把没有通过当作逆命题的显著性检验。新随机到达轨迹仍复用已暴露的任务分布。

## 接上另一个 Agent 后，究竟学到了什么

1. [SDK 中断](host/native_cell/journal/weights/cross/active/delivery/feedback/interrupt/README.md)中，五个伪成功条件下有七次工具输出，仅一次实际执行。请求文本相同也无法证明是同一次调用。[恢复试验](host/native_cell/journal/weights/cross/active/delivery/feedback/restore/README.md)中的 60 次序列化都改变了请求对象身份，必须按当前作用域重新确认。七组共 21 个控制进程没有二次消费。
2. [独立回执模拟器](host/native_cell/journal/weights/cross/active/delivery/feedback/reconcile/README.md)能补证已发生的操作。只有学习写入时也留下了可认领记录，才能补记一次学习归属。失去查询许可时，未执行与执行后丢回执两种历史的外部状态相同，应保留未定。撤回使用许可会停止消费，撤回原生来源还会清除相应学习证据。
3. [只看首项成功的世界](host/native_cell/journal/weights/cross/active/delivery/feedback/utility/README.md)中，7,200 笔离线服务里原生与同信息手写规则各比冷模型少读 20 次，若付教学成本则反多 40 次。[全 120 个世界](host/native_cell/journal/weights/cross/active/delivery/feedback/unfiltered/README.md)中，冷路径 7,380 读，自发 6,664，先验教学 6,320 加 180。先验教学相对自发少 164 读，但只有 20 个世界受益、60 个受损、40 个持平。耗时分别 17.917、23.732、23.520 秒。9,720 次撤回后重询全部拒绝，240 个在途提议没有执行。合成操作和授权由实验脚本给出，不证明有外部付费使用。

## 用有用功判定限制错误奖励

五台设备在 636,190 对合成训练记录后，分别撤去不同一端，复算并应用于 204,800 个未来请求。反向组实际执行 40,960 次，比原向多对 31,736 次。对照严重失准使所有版本同时误开，仅因预设条件才没投入服务。HIA 逐项验证 84 次状态转移和 216 个边界输入，未用于生成动作。

[只投送当轮](budget159/service/collect/paired/devices/stream/README.md)节省 63,475 个应用字节，却新增 77,074 字节本地读写。利用[固定宽度下界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/09c8660e25e6e230fe9209a70510790b61757b57)改写[检查点](budget159/service/collect/paired/devices/stream/CHECKPOINT.md)后，应用 3,890、测量 330、本地读写 8,020 字节。一比一合计比原始方案少 81.83%。不同试验调度不可控，不能认定时间收益。

[随机终态抽查证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/a9110e569957e0a411a99233a025182ffeb48082)将代理准确度从误启上界的前提中去掉。仍需真实、预先固定、随机可查的终态和诚实计数。在固定二元模型下，五端及撤一同时保证误启不超过 0.001，强信号选对至少 95%。实测强正向 15,523 次核验，直接检查 81,920 次，但还要 996,245 个代理判断，每次代理价格需低于直接标签的 6.6647% 才节约。公平位、多数严重偏差场景反而更贵。若审核照抄代理，仍可全部误开。没有满足该条件的真实终态来源时，不开放结算。

## 更新与组织的实际代价

[八块在线基底](neuro_joint/student_teacher_subspace/README.md)未稳定收回建基成本。[只用当期统计](neuro_joint/student_teacher_gramspace/README.md)复核 5,313,690 个 Q24 系数。首次全局去零节省 0.16 毫秒，合并成比例的列多 0.27 毫秒。24 组局部同目标的比例合并首次省 3.01 毫秒。局部头与全局目标有别。可直接替换的仍是冻结特征上的岭头求解，没有证明深层表示训练可以跳过 BP。

[48 条精确数据流](neuro_joint/student_teacher_headcodec/README.md)由 408 个发送进程重建，四组原型从 141,179 降到 81,883 字节，统计从 178,089 降到 119,848 字节。每省一字节分别多花 5.67 与 12.58 微秒 CPU。[八进程许可](neuro_joint/relay/direct_flight_permit_live/README.md)在额外开户后从净省 109 变为净亏 179。[复用首次握手](neuro_joint/relay/direct_flight_duplex/README.md)在交换组转为净省 77，原组仍亏 32。[相关丢失](neuro_joint/relay/direct_flight_coupled/README.md)中，相同 75% 可用率下的独立与整部署持续情形收益不同。连接本身的计费、失败关联性和分组方式都能改变结论。

下一步需把可观察的路由条件和授权时机先固定，再做独立重排。研究基于固定公开任务、隔离服务和合成反馈。未证明开放网络中的身份独立、自动涌现可复用组织、跨任务基础模型收益或去中心化结算资格。没有更改 main、生产共识和支付开关。第二十轮扩大回归启动后云端工作区断连，主清单和 SDK 结果未完整收回。第十九轮覆盖数字不含后续提交。
