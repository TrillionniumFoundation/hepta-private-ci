# Stage A 实际捕获：独立只读结果审查

## 结论与原件

四个固定臂均满足本阶段的捕获值域准入：原 TRAIN 的 Yi/MSE 位相同、全部有效捕获 z 通过精确 A64、完整模型/输入身份检查完成。该结论允许绑定原工件后研究预声明的捕获 z 标量族，尚不提供最优 k、实际参数编辑、改进或泛化结论。

本审查只读取公开 RESULT、PROGRESS、SUMMARY、执行投影及私有工件的身份记录，未读取 raw binary、原权重或目标，没有导入被审源、模型前向或重新逐坐标计算 z。

| 原件 | 字节 | SHA-256 |
|---|---:|---|
| RESULT.public.json | 121833 | `a495b127486447294b396d9652980a505ec16accf114ad92c727a58a9cd69eeb` |
| PROGRESS.public.ndjson | 25558 | `9f6ac90470d10c900088fbaa74d879a1227867e077fc9b65cdc853f829396e12` |
| EXECUTION.public.json | 5064 | `325aeea2c12177d512be339f370166b00d0c0ffd9de7b5344b18f89f8b0fde5a` |
| PRIVATE_ARTIFACT_IDENTITIES.public.json | 2742 | `47ebde8252726b5dae6279a3d3d0e99526cdd8d3fb635159cf129fce6400aa42` |

协议仍为 `c6055b79fff56cf5afbe214bb8620dff2baab5e1a91ae09197cd04445119dd1e`，五个执行源当前字节与协议及运行前后记录相同。独立公开重聚合为 `INDEPENDENT_PUBLIC_READBACK.json`，3,933 字节，SHA `e07a42a8474b705b2f053ced8e0a0b84e0fccafe78b6d0709e3373fb11e884b9`。

## 四臂、256 行与精确域

| 臂 | 完整参数张量 | 原 TRAIN Yi/MSE | 有效 z | 最大绝对 z（原精确 hex） |
|---|---:|---|---:|---|
| original_mean | 44 | 位相同，最大误差 0 | 219723 | `0x1.846c1a38ee54ep-4` |
| original_ndu | 44 | 位相同，最大误差 0 | 219723 | `0x1.846c7cbd3185bp-4` |
| context_mean | 48 | 位相同，最大误差 0 | 219723 | `0x1.9fe013f5b18f0p-3` |
| context_ndu | 48 | 位相同，最大误差 0 | 219723 | `0x1.9fd5103447506p-3` |

逐项核对每臂 64 行：索引为 0..63、长度为正且≤4096，inside_A64 等于有效长度，两个拒绝分区计数都为零。256 个公开最大值按 hex 解成精确二进制有理数，均≤原 A64；各臂行最大值之最大值精确等于其公开有理数/hex 汇总。A64 和尾上界与声明的 64 项有理式一致。

总计 878,892 个有效坐标，排除 padding 169,684；四臂行长度完全一致。256 是配置样本记录数，只有 64 个已见 TRAIN 输入，不能当作 256 个独立样本或未见测试。公开行极值核对不等于重读原 878,892 个私有 z；逐坐标门来自已审源码的原执行。

## 前向、状态与工件绑定

四次 CURRENT load、四次 speech 模型构造、32 次原 batch8 Predictor 完成；36 条进度与 RESULT 的 32 个 batch 和四个 arm-complete 记录逐项相等，generation、h/z/重建摘要、原 Tanh 引用链接均对应。原 image Yi、speech Yi/MSE 的 SHA 与固定输入声明一致；normalized TRAIN source/target/lengths 身份相同。

50 个原文件身份前后完全一致，五个自写源前后及本地字节一致。完整 CURRENT 的 44/48 个张量、运行中参数引用/version/value、输入及 RNG 检查由冻结源码中的必经断言执行；本次只读审没有另保存或重算原 RNG/tensor 字节。阶段 A 没有编辑参数，因此这里是未修改检查与构造时 RNG 恢复，不是一次候选回滚实验。

八个私有工件的 H 文件身份记录与 RESULT 一致，mode 均为 0600；每个 binary 为 2,655,360 字节、六字段，四包加四个小 manifest 共 10,633,168 字节。完整 raw binary 未传输。下游仍须绑定完整成功 RESULT、source/generation、各字段及整包 SHA，不能只看早期 private manifest 的 postcheck-pending 状态。

## 实际执行与资源

原科学 job `1a2c6484cba-49c7-2003c` 是唯一 dispatch，原 H 终态为 succeeded、exit 0、output_complete/durable/terminal publication confirmed；没有自动 retry、timeout 或取消。stdout 所报 RESULT 长度/SHA 和完成计数相符，stderr 为零字节。

实际 wall 3.263588737 秒、CPU 2.553733364 秒；单 CPU、nice 15、2 GiB cgroup，peak 320,028,672 字节，原前后 oom/oom_kill/oom_group_kill 均为 0。原环境 Python 3.12.3、Torch 2.9.1+cpu、单线程、eval/no_grad、非 inference_mode。

初次源码暂存超时、两次路径不存在观察及同配置主机 alias 修正保留为独立传输历史，不被计作额外模型实验。原 request/protocol/source 未因此改变。

## 解释边界

新求解、训练、参数编辑、候选、额外 Tanh、image forward、VAL/TEST 使用均为零。本结果只闭合四臂的原 TRAIN 捕获及捕获 z 实函数资格。阶段 B 的实函数误差界、阶段 C 的 round(kW)/round(kb) 实际前向、TRAIN 不退化与精确恢复仍是独立工作，不能由本阶段成功替代。
