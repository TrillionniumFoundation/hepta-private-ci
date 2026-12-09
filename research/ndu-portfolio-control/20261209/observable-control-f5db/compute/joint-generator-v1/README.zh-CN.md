# 真实四媒体生成器：单一 primal 接线资格完成

独立 source-only request `ndu-f5db-joint-generator-common-primal-v1` 已在私有 Kaggle CPU notebook `150805512`、version `1` 完成首次科学执行。官方 HeptaRuntime 最终为 COLLECTED；原科学子进程 exit0，15 个预登记 case 全部完成，优化器更新数为 0。没有私有 checkpoint，notebook 网络关闭。

执行环境是 Python 3.13.18、Torch 2.11.0+cpu、NumPy 2.1.3、Pillow 13.0.0，CPU float64、单线程。模型为固定 seed、width32、depth1 的原 JointGenerator；输入是预登记的固定文字/音频/图像/视频张量。原生成器、原无损 codec、原预算规则都实际运行。

## 源和预登记

原 PLAN SHA-256 为 `b963f8c0181942c0668d9c4dc4f12ef0e3d9ce9fb6e94d2910bb770a39cd12fe`。本目录的 `FROZEN_SOURCE.tar.xz` 包含六个新执行文件、两个冻结 common-primal v2 helper、十二个原 numerical-v5/generator/codec backend 文件，加原 PLAN 与 source manifest，共 22 个成员；没有依赖旧 scratch 路径才能找回的源码。

source manifest SHA-256 为 `5e1940751468132238546144c545670aee7262fe3250b6b66f00a6ff72c2cc44`，源码归档为 `fa04c6128e2cc199c2b46f2c36d576c939bfb9f3a597e08df602c18f13d3b2e7`。`ENTRY.py` 为自包含入口，SHA-256 为 `d843f786954b8d20bc523a63e401ea612a0e1175dea7a0c50240bd4dea365039`。`PACKAGE.json` 与 `SOURCE_PROVIDER_BINDING.json` 将入口、原计划、源码、平台 request/kernel/version 和原结果连接起来。

## 已实际核验的行为

四种 ambient grad / explicit gradient request 组合都走同一个原 primal 生成 law。固定 encode → shared → shared → STOP → emit 路径的完整原 payload、辅助量和四种真实媒体逐字节相同，并与原直接生成器入口对齐。逻辑预算为初始190、消耗145、剩余45；梯度回放和保全证据的额外物理成本另行记录，不能说它们免费。

完整 model 共67个参数块，其中55块、589968个参数标量实际连接到本次固定平滑 probe。原 direct、owner 与最终 gate 的完整梯度都以原 NPZ 保存，dtype、shape、每个数值字节完全一致。另12块 actor、critic 和 delivery_critic 在静态动作程序下实际未连接，其 None 原样保存，没有伪造零梯度。

固定 tail 反例仍保留真实正常四媒体交付；原 grad 路径不能表示导数时，owner 拒绝整次更新，没有重抽或替换输出。预算替换、输入突变、动作绑定突变、跨 owner 状态、最终参数突变、已表示辅助量突变、非有限目标和已交付媒体篡改等负控制均按原计划拒绝。原模型字节、`.grad` 和全局 RNG 状态保持绑定。

## 完整原件与独立读回

原 `original-output/RESULT.json` 为96636字节，SHA-256 `07b671ed5036aabf597a5045c9e2393f2359c51064eef6f950f7ab4be566b17f`。全部278个原产物共16688330字节，保存在 `original-output/` 与原 `RAW_OUTPUT.tar.xz`；后者为4290728字节，SHA-256 `1c043f405225b0714118e14a4849e9da5c3ef597af7bba7cd1712662bf7f412b`。

独立读回器不导入 Torch 或科学实现，从原 schema 和90个 NPZ 重建1747个原数组，检查全部原文件哈希、四组合完整 payload/梯度表示、direct/owner/gated 全梯度、真实 None 和媒体字节。结果保存在 `INDEPENDENT_READBACK.json`。还实际读取了原 PNG 的16×16 RGB像素格式、4帧16×16 RGB APNG，以及单声道16-bit PCM WAV（1024帧、2048Hz）与 literal ontology text。该文本样本为 `action=9;sound=15`，不是开放词汇自然语言生成的能力证据。

独立读回器初版错误假设了 evidence 目录名；原 runner 使用 generator-evidence。只修正本地路径映射与枚举位置后复核通过，原错误与修正保留在 `INDEPENDENT_READER_INITIAL_FAILURE.json`。科学源、原产物、固定种子与阈值都未改，科学执行没有重复。

## 平台运输与重现

第一次 plan 资格观察遇临时 TRANSPORT_ERROR，尚无科学 effect；再次观察同一 request/source 后正式提交。提交后的状态查询与首次 collection 也曾遇运输错误，均留有原回执；随后对同一原 kernel/version 继续只读核验与收集。没有新建科学身份重放 unknown 执行。

wrapper 将冻结子程序放到独立临时目录执行，完成后把所有原产物整体归档到工作目录，以减少逐个小文件下载；失败或超时也保留完整前缀。官方 manifest 因而只需覆盖原执行回执和完整 archive。原 source-only tar 在仓库内完整保留，临时执行目录不是源码的唯一副本。

在具有兼容 Torch/NumPy/Pillow 的新空目录运行本目录 `ENTRY.py`，可重新执行同一源与固定 fixture；这是新的复现实验，应保留为新的输出，不覆盖本目录原云结果。父目录 `verify_generator_readback.py` 可独立校验已下载原件，指定尚不存在的新报告路径即可。

本次闭合的是原四模态生成 API、grad 模式与真实交付/梯度之间的接线资格。没有训练更新、NDU 效能试验、随机动作最优性或语义质量评测，也没有证明全域数值 totality、数值拒绝下梯度无偏、自然数据泛化或大模型规模能力。
