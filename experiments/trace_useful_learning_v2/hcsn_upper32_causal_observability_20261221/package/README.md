# P15：真实首步混叠与因果目标合同

入口：[完整推导与源码审计](P15_ALIAS_CAUSAL_OBSERVABILITY_20261221_ZH.md)。

本包完成的是原字节与源码的只读审计：四个 Cell 的全部正 alias 组确实均为32样本的t0；原当前输入已取得，但旧upper不直接读取；进一步读取原fixture确认当前五维输入仍有两个重复元组，四个Cell都存在不同目标。因此只补当前五维消息不能零残差实现这些保存目标。

原真实输入字段为x、y、delta_x、delta_y、position。输入来源与原normalize blob、encoder receipt、比较archive、源码manifest全部绑定。本次没有重新运行原数据编码、native模型、law、回归或目标生成。只读提取exit0，wall1.4141271649932605秒、CPU1.408749392秒；完整stdout与实际输入读取记录保留。

下一步是对同一合法历史/上下文等价类作精确均值投影，区分不可约监督冲突与合法参数函数的拟合误差。[下一协议](PROTOCOL_CAUSAL_TARGET_PROJECTION_V1.md)已经固定范围，但实现和科学执行尚未发生。未把drive界当作最终任务CE不可能性，也未将offline全序列上下文混作streaming可见信息。

## 证据索引

- [全部正组、成员映射、原目标字节](evidence/POSITIVE_ALIAS_MEMBERS.json)
- [32个真实t0输入与两个重复元组](evidence/CURRENT_INPUT_T0.json)
- [原输入编码与同执行source绑定](evidence/ENCODER_PROVENANCE.json)
- [所有实际读入文件身份](evidence/READ_INPUT_MANIFEST.json)
- [只读工作真实终态](evidence/READ_ONLY_RESULT.json)
- [只读提取预定范围](READONLY_EVIDENCE_EXTRACTION_PROTOCOL.md)、[原脚本](extract_alias_evidence_v1.py)、[执行前freeze](READONLY_EXTRACTION_FREEZE.json)
- [独立源码/数学审阅原字](P15_ALIAS_OBSERVABILITY_INDEPENDENT_REVIEW_20261221_ZH.md)
- [P15完整恢复包镜像原始回执](P15_RECOVERY_MIRROR_RAW_RECEIPTS_V2.json)

## 与先前完整科学包的关系

P15 run-2完整包为 `P15_RECOVERY_REPRODUCTION_20261221_V2.tar.xz`，8196812B、SHA256 `9c80a942bebaa2db90f369227496d3fdc168cc67cf2a7fbd7c6123ce70a741cc`；111内容文件加manifest共112个regular文件。manifest SHA为 `54e54ef8a3078d52446cbe9cd2ea969f53964955e463608244f49ffca83216af`。本包没有改写该包。

主机展开位置：`/private/tmp/hepta-hcsn-upper32-comparison-d01ae8c518bc-v1/p15-recovery-full-v2/p15-recovery-reproduction-v2/`。其独立receiver job `1a29d81ac1f-d253-9d07` exit0，112成员全部核对；receiver receipt SHA `82a3b9e8b32e954b44cfa8d2b541791b38275a707042d2022b03c96821a2dd30`。

先前run-1临时结果在环境reset后缺失，run-2是明确另授权的恢复复现。原源码/理论/输入、实际两轮成本、run-1已捕获字段与run-2的80项逐值对照均在该原完整包。这里不把run-2称独立验证、不恢复丢失字节、不新增科学对比。

本审计在独立`/tmp`准备并立即主机镜像，避免把已满workspace写入失败误作科学结果；没有删除任何原科学数据。发布由root统一完成。
