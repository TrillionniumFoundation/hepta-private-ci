# Q16 Gate140：真实原始字节已经备齐，执行路径待绑定

本目录保全真实140×128 raw F32 workload（3,666,920B）、12,384B biased-u64门体、未执行Core、一次字节准备源与实际计数、逐行来源和完整有限协议。所有数据来自此前公开封存的原始字节；没有以Q16倒造F32，没有重算gate或模型。

当前状态为 BYTE_PREPARED_CAPTURE_PATH_UNRESOLVED。HIA默认借入buffer路线具有所需源码/ABI合同，但新Core仍未通过实际admission/emit/evaluate。profile允许8MiB path capture，内联只有65536字符；现有回执只提供根数量与摘要，未提供实际根路径。不得猜路径或调整profile。详见 CAPTURE_PATH_FINDING_V1_ZH.md。

REQUEST_SEQUENCE_V1.json含完整8步新请求模板，尚不可直接提交；host/path明确未定，且必须由Root审阅新600s/30s/256MiB预算与最终原身份驱动。所有静态准备、14块上传和2项artifact注册应在context时钟开启前完成。本包只提供合法接口方案，未执行任何上传或HIA科学动作。

EXECUTION_PROTOCOL_V1_ZH.md明确280 VM+280 native的有限验收、两build、所有raw/partial/成本与GLOBAL ledger不公开的边界。原fixed64 V2不重跑。相同ELF两角色不说明优化或模型效果；140输入已曝光，不作fresh holdout。

GATE_BODY_U64_BIASED_LE_V1.bin的Git创建已确认；Git connector拒绝二进制readback，因此另附可逆base64全文与SHA。Workload已有完整Git读回。byte preparation的865ms只是明确截止的局部计时；CPU/RSS未知。原receipt和计时补记分开保留。
