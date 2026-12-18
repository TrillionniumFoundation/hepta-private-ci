# Root 复核：真实媒体解码准入

本复核依据不可变 agent commit ae8b3c941b6bb35d57a09a7c29e656ba9b1fcb2b 的40个映射文件及 PUBLICATION_MANIFEST.json。root完整读取 ADMISSION_AUDIT_ZH.md、REQUIREMENTS.json、SOURCE_MANIFEST.json、UPSTREAM_IDENTITY_CHECK.json，并独立读取快照中的 models.py、decoding.py、requirements.txt 及 base.yaml 的模型/路由定义。其余原始回执作为完整证据保全；本复核不宣称在主环境掉线后重新运行了那些任务。

## 源级结论

固定 MUNI commit 581bcab7921f2046342c294dc4559c806d5e301c 的真实图像链还包含 Stable UnCLIP renderer。已有 FINISH 的2次 MUNI forward 只产出768维 feature，不能当成 PNG 生成的完整成本。复用既存 terminal[0] 与 mean/std 可以避免新增 encoder/MUNI 调用，但 renderer 资产、环境、每次实际模块调用和终端预算仍须独立冻结和验收。

audio 是独立 bridge 与 AudioLDM 波形链；实际 text adapter 使用训练后的 projector/LoRA，独立 GemmaE feature codec不能替代它；固定源码仅注册 text/image/audio，当前没有 video 路由。三种向量维数都为768不构成可交换语义基底的证明。

## 观察与授权边界

报告的“无需新大下载”是该轮只读审计所问的可执行条件，不是用户禁止取得必要权重。用户已要求持续实现并优先使用 Colab/Kaggle；正常接口支持且资源可用时，可准备和执行必要模型资产下载，无须因这句话额外等待确认。必须遵守实际资源限制、模型访问条件及已有安全规则，不能拆分权重或改限制来规避约束。

ROG有界扫描成功和 desktop 精确目录读取各自提供其范围内的证据。desktop metadata 的 launch_unknown 保持未知，不按成功空清单处理；AudioLDM直接路径的SSH255也不按不存在处理。Colab T4的15:06资格ready不是CPU资格、实际分配或大模型资产已挂载的证明。

本合入为审计与实现准备，没有新增生成、训练、模型下载、内容质量计算或科学通过数。下一步准备最小一张PNG的正规资产取得/环境路径，复用固定已有feature；完整计量renderer费用后，才可扩展终端owner与HIA合同。
