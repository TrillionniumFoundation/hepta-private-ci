# 视频公共 COPY 锚点与零初始化残差

原视频全像素预测在固定 DAVIS RGB32 子集上落后 COPY。本轮保留原8捕获split和全部负结果，以同一HCSN/MLP编码器和状态转移学习最后观测帧之外的残差。输出为 clamp(anchor+residual,0,1)，第0步严格等于COPY，COPY操作直接绕过神经计算。

实际任务 rog/1a2c2b49f9b-49c7-18279 完成254次完整forward、204次反向、28次独立rollout、2次额外decode、2次额外HCSN Stem。H返回0、完整两流、无首错；三阶段共用240秒科学期限，H600/CPU200%/2GiB。源包历史SOURCE_ONLY状态按原字保留，实际状态以独立运行原件为准。

两个arm均完成100步训练，但固定validation 0/50/100的最佳checkpoint都为step0：COPY验证MSE=0.0003829452809911789；HCSN step50/100=0.000454828324703828/0.0005939383753381954；MLP step50/100=0.0005591703794790504/0.0005136159452894396。两个功能检查通过，学习路径检查失败，mse_profile_choice=copy_last，ndu_choice=null。已观察camel/goat test仅作诊断，不参与选择；所选模型test MSE与COPY同为0.0031474688191347367。训练末步梯度非零不改变以上质量结论。

ORIGINAL_SOURCE_PACKAGE.json / ORIGINAL_OWNER_PACKAGE.json 的 text 字段保留完整原包、历史失败、原字依赖、全部差分、冻结菜单、精确请求和身份。source/展示核心源码；完整依赖可从原包的DEPLOYMENT映射恢复。私有subset、selected/final权重和预测体保存在完整私有归档与Library交付中。逐文件pin和整包SHA保留，不公开复制数据体。

本轮是外部像素MSE的固定功能/质量试验。神经零残差仍耗完整计算；COPY仍有I/O和输出费用。未绑定完整clock/成本/条件law之前，不能把本结果写成NDU生成收益。
