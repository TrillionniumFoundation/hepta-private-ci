# 执行前设计修订记录

首个未执行源码提案 manifest SHA256 为 `d0873a630b430ea8a11f39de6e0a54051c908f2d6eeab9822828f6c33b07b4bf`，共 19 个被列举文件。它仅通过 AST/compile 与 scoped codespell；模型执行、合成资格、私有媒体解码均为 0。原 19 文件及原 manifest 已逐字节另存于本任务的 `natural_memory_preparation_20261225/pre_freeze_v1`，没有覆盖任何原科学结果。

owner 在审阅时批准去掉“只能使用 +cpu wheel”的不必要限制。新的执行合同允许已锁定版本的 CUDA-built Torch wheel，只使用 CPU 张量与 CPU 算子，并保留原 stateful owner 的 exact-device 检查。入口要求默认 device=CPU、默认 dtype=F32、CUDA 尚未初始化；不探测可用 CUDA device。收据记录实际 imported 包版本、`torch.version.cuda` 与前后 CUDA initialization 状态。旧版 `memory_bootstrap.py` SHA256 为 `e72d340939a2d6693edae27c4c56d9a0d6484327a9076e6ef69e807e0173fc6a`。

这是任何新运行之前的环境可移植性修订，不更改 data、model words、mask、actual/soft law、费用、objective、候选、接受规则或科学容差。Python 与四包 exact lock 仍须另行发布并绑定 SHA。不得安装替换既有两个公共训练环境；环境恢复由独立授权任务负责。

本记录不表示合成资格通过，也不表示自然四模态质量改善。修订后的源码将再次静态检查并生成新的完整 manifest，然后由 owner 发布。

第二项执行前修订来自原件容量计算：全量原件超过一个 96 MiB request，不能靠未测压缩率保证保存。owner 批准固定 prepare/train/eval 三阶段，阶段②③只从阶段①完整 22-block words 恢复，不重算梯度；eval 必须绑定阶段②全候选完成 seal。新代码另加入无压缩增量 USTAR journal，使已经完成的 record 在强制截止时仍可保全，而不是只等全部计算结束再打包。详见 PHASE_EXECUTION_ZH.md。其时间门用同 source/environment 合成资格的真实分步测量作固定调度估计，仍保留 native 600 秒边界。

独立审阅指出的数学精度已写明：zero-projection anchor 的 head→feedback→未来 state 导数本身为零，projection 参数的导数可以非零；非零 projection 的合成例验证该连接，不把它冒充 anchor 上已非零的导数。这不改变源码的梯度图或候选。

三阶段代码的独立复核另发现一个执行边界问题：旧 `elapsed_before_stage` 在 journal/store 创建前测量，而 `Store.started` 在创建后测量，两者相减会把创建耗时加到声称的入口 570 秒截止点。修订前 27 文件及 manifest `293bae431dcf068bdc0fe0348b8d8ddc05f8eee0dad666b1250922cbfa5a65e6` 已逐字节保留于 `natural_memory_preparation_20261225/pre_deadline_review_v2`，仍未执行。修订将剩余窗口在 Store 建立后设为 `max(0, 570-(store.started-PROCESS_STARTED))`，保留原环境加载≥60秒的前置拒绝。资格、科学目标、梯度、候选和全部费用没有变化。
