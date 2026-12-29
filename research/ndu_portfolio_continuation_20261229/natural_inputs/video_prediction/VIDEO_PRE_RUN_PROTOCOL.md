# DAVIS 四帧条件、四帧自由运行：运行前协议 v1

## 目标与执行状态

验证真实连续 RGB 帧经 encoder 形成实际 HCSN 状态，再由同一实际 HCSN 与 learned decoder 自由运行产生未来四帧。此候选包含实际实现；截止此协议，已取得固定 192 张原 JPEG，但像素 subset、模型训练与独立资格尚未执行。Pillow 在现有只读 Torch 环境中确实缺失，须先建立独立 overlay、固定版本并实做数据准备，再绑定实际 subset SHA 才能运行。不得把源码存在、完整 JPEG 或 AST 检查当成成功训练。

## 原始来源、选择和数据资格

源为 DAVIS 官方 2016 页面链接的 data-only ZIP：`https://cgl.ethz.ch/Downloads/Data/Davis/DAVIS-data.zip`，对象大小 1,958,016,855 bytes，ETag `"74b4f757-585a1da143ce4"`。源码仅发严格 If-Range/206 请求，不拉完整 ZIP，不取音频、预览视频或 segmentation annotation。原始 README SHA256 `a99c97a7c801aae2722f18d503baaffaa073c4161138bccbc8d76429f9c0f0a7` 与 [ATTRIBUTION.md](ATTRIBUTION.md) 明示 publisher Terms of Use 的 CC-BY-NC 4.0、Credits 中 Attribution 4.0 的文字差异和八段第三方来源例外；这些例外在任何像素获取前全部排除。

官方 train/val 清单及完整中央目录先校验、再按 SHA256 ASCII `hepta-davis-capture-v1:2971:{capture}` 排名。官方 train 中前四段用于本阶段 train、第五六段用于 validation；官方 val 中前两段用于本阶段 test。它不是 publisher 的 segmentation benchmark 划分或指标，不能称为标准 DAVIS 预测成绩。

| split | capture | 原始 frame index | 帧数 | 4→4 连续窗口数 |
|---|---|---|---:|---:|
| train | dance-jump / mallard-water / stroller / horsejump-low | 每段 00000–00023 | 96 | 68 |
| validation | boat / hockey | 每段 00000–00023 | 48 | 34 |
| test | camel / goat | 每段 00000–00023 | 48 | 34 |

冻结 source plan SHA256 `53bfcd9fa15af2696905c6919f16558337929edc73250df78a078c813327892f`。固定 192 个 JPEG 成员的 compressed bytes 合计 24,042,489；实际有界来源任务 4 worker、32 MiB／240 秒，215.849746 秒取完 24,068,193 bytes，全部 local/central header、名称、CRC、完整 JPEG 标志通过，无替换样本、无缺帧。实际 fetch receipt SHA256 `40c8f28432828556eea9e23a9959caea978266aaf9f0f1eb7f104b2761139403`。档案内 member 顺序乱序，必须按 frame index 重排；TUM 的六张稀疏帧不进入本实验。

准备器在实际固定 Pillow 版本下完整解码每张 JPEG，确认单帧、height=480、width≤2048，记录原尺寸和 SHA，再转 RGB、bilinear resize 到 32×32，保持 frame index。没有增强、跨帧插值、合成补帧、orientation rewrite 或质量挑选；缩放会改变纵横比，作用明确记录。保存真实 RGB uint8，训练只除以 255，不再依赖 Pillow。每个 decoded frame 的 hash、split/capture/frame ID、payload hash 和实际 ZIP SHA 全部绑定，readback 再逐帧核对。原 JPEG、RGB、weights 和 raw predictions 私有；公开仅来源元数据、代码、聚合和失败证据。

每个 capture 产生 start=0…16 的 17 个窗口；输入 [start,start+3]，目标 [start+4,start+7]。同 capture 的窗口重叠，不能当作独立样本进行泛化置信推断。三个 split 没有共享 capture 或 frame。没有物理 FPS 假设，也没有同一 context 的四模态配对。

## 真实初始状态与自由运行生成过程

HCSN 使用固定 model SHA256 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`、config SHA256 `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`。四个 RGB context frames 按每行 32×3=96 个值展开为 128 events，经 96→32 输入投影和两层原始 blocks，取四个实际 b/ready final state，每个 [B,32]。body 核、dt=0.05…1 和默认 initial b/ready=0.5 不改。

唯一 decoder 输入是拼接的实际 128 维 state：128→64 tanh→3072 sigmoid，得到第一张未来 RGB。随后将**自己刚生成的一帧**转换为 32 个 row events，带着当前实际两层 state 调用同一 pinned HCSNStem，得到下一 state 再解码，持续四帧；第 4 帧后不再执行无消费者的推进。训练／验证／测试全都 free-running，没有 teacher forcing、未来真实帧、原始 context buffer、last-frame 像素或 encoder hidden 旁路到 decoder。状态、生成帧和后续推进之间不 detach，源代码同时提供 encode / decode / advance / rollout 接口。

末层 gate/out 的 2,112 个参数没有 state-only 消费者，明确冻结并排除 optimizer，但原 forward 仍执行，其 MAC 不删。HCSN 分配 219,488／活动 217,376 参数；context 128 rows＋三次 predicted-frame advance 96 rows，共 224 rows，加四个 decoder head，dense forward MAC 3,342,336，其中 inactive terminal gate/out 458,752。scan、非线性、反传和运行开销另由 wall 记录。

MLP 对照编码整个四帧 context：12288→14 tanh→14 tanh 得到实际 latent；14→3072 sigmoid 只消费 latent。相同 tanh body 在未来输出之间推进 latent，不保留外部原始 context。共 218,336 活动参数，context encoder＋四次 body＋四次 decoder 共 344,848 dense MAC。它与 HCSN 参数接近，但 state 维度和计算不同，不称同 FLOP 或同 wall 预算优势。

## 固定训练、基线与全部质量输出

两臂顺序 `hcsn_state, mlp`，seed 2973，各 100 steps、batch 8、Adam lr=0.001、clip norm=1、CPU 两线程、interop 一线程。同独立 generator seed=12973 抽相同 train window indices；报告完全相同的 index SHA。每臂 800 次 window presentation、3,200 个真实目标帧、9,830,400 个 RGB target 值。候选完整训练＋两次独立资格的科学上限 240 秒，总云合同 600 秒；超时保留失败，不缩样本或改 budget 冒充原运行。

只按 step 0/50/100 的 validation free-running RGB MSE 选择 checkpoint，严格变小才替换，平手保留更早；如果 selected=0，仍报告，并令“训练权重资格”失败。没有按 test 调参或选择指标。每臂训练后计算持出 capture 的 normal、全零初始 state、全部 34 test window 初始 state 循环 shift 1 后自由运行的完整结果，保存 donor 等价误差和前 8 窗口私有输入／目标／生成张量。

强 baseline 始终保留：最后一个真实 context frame 重复四次；按 train target windows 求得的四个 horizon 平均帧。两者不使用 test 的真实未来信息。报告 global MSE、MAE、PSNR、每 horizon MSE/PSNR、每 capture window 数/MSE、每窗口 MSE p90，另报相邻预测帧差与目标帧差的 MSE、预测和目标的平均绝对帧差。所有指标、负优势与成本保留，不只汇报 learned model 之间的胜项。低像素误差和帧差都不等于运动语义、自然度或长视频质量。

## 两次独立进程资格

每臂按完整 config、subset／checkpoint／reference SHA、weights_only strict load 独立重建并加载；固定使用前 8 个 training windows，不再选择。target detach 后对真实 input、context encoder cache embedding、四个被消费 HCSN 初始 state 求梯度；报告每一张 context frame 的梯度范数，早帧实际为零或极小也完整保留。检查三组参数实际更新和 inactive 不变，独立重载、state-only rollout、首帧手动 decode 与 reference 最大误差≤1e−6。

从交换／全零初始 state 运行完整四帧过程：交换应匹配 donor trajectory，zero 令不同 context 的输出相同但不同于正常输出。完整 context 时间反转必须实际改变 state/output；**保持最后一帧固定、只循环前三帧的影响，以及前三帧全部替换为最后一帧的影响单独报告，不设置成通过才保留的质量门。** 它区分对最后一帧的响应和对更早时序的利用，任何零影响都不能隐去。

未来 target 的替换必须不改 prediction，target 对输入图的梯度必须为零。HCSN 另检查同一 context 分成 2+2 帧、传入实际 state 与一次 4 帧得到的 state 误差≤2e−6，并检查后 3 帧 loss 对第 1 个生成 frame 的梯度非零有限，证明自由运行反馈路径实际存在；MLP 没有生成 frame 反馈这一结构，明确记录其对应值而不冒充同构。所有这些是函数和因果路径资格；只有 held-out capture 对强 baseline 的实际质量能支持“有用预测”，不能用 zero-state 差异替代。

## 本阶段仍未解决的原目标

本分支可形成实际 video output process 的初态、生成输出和递推 state 接口。它尚未把该接口接入跨模态动态预算、全局 NDU/Bellman allocator、共有 context 和共享生成主干，也没有验证大规模训练、长程视觉记忆或可交付视频质量。这些 blocker 保持开放；不能将四个分别的自然数据分支称为同一个全模态大模型。
