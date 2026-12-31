# 固定15 gate law 资格 v2

完整运行源码、固定输入、owner、原14到15差异与冻结身份均在 SOURCE_PACKET.json 中，每个成员保留原文及独立 SHA-256。

本目录发布时为 SOURCE_ONLY；实际结果由后续 actual/ 原始流及完整回读记录给出，不能由源码状态推断已经通过。

原 allocation_control.py 与 gate_vertex_law.py 不改；本次增加独立符号 latent 交换 helper。完整14前身保持未运行；15版只追加固定权重下四不动点和六双轨道的 G9。

重建运行目录时仅取 packet.files 中 runtime=true 的10件，逐件验证 bytes 和 sha256，保持 LF；运行目录不得混入历史 owner 或审阅附件。唯一实际运行由 root 保存的冻结 owner 身份管理，不自动重放已有身份。

目标范围是精确有理 gate law 分解和符号类映射。未计算 NDU 风险、H逆、模型、训练、provider 或机器准入。
