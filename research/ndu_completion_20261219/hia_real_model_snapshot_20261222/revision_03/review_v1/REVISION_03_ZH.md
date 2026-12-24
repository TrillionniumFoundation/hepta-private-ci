# Revision 03：最终完整输出计数

父 revision_02 保持原件，SOURCE_MANIFEST.json 为 5330 B / 78acacf230fae3bff7df111c84a0d081fcb66fa883b2f12d328b15b06e963842。父 AST H 1a2a71803b7-d253-19c69 实际 0，只说明八模块能解析；父事务执行次数为 0。

独立审阅指出父 inventory 在写两份最终元数据前允许 2048 件，末尾只重核字节，可能以 2050 件返回 0。新 run_model_copy 在两份元数据完成后扫描全部实际文件，保持 2048 件及 64 MiB 原门，并在 stdout 返回实际 final_count。超过上限的完整计数和总字节进入异常消息，不会改写为成功。

其余变更只使新 revision_03、独立 slot/request prefix、stage/commit/restore keys 和 H 请求一致。模型读入、21 角色、64+64 调用、正常 fresh context、过程输出、事务恢复和全部时间/内存/字节上限不变。四个 Python 模块和两份配置保持父原字节。

保留父 tap 源码层发现、旧 180 s context、原 12+4、negative_u64 的 incorrect 和原 UNKNOWN。旧 context 的时间与 receipts 不被更新；新 context 必须正常产生自己的完整 receipts。

机械 REVISION_03.patch 覆盖所有有变化的运行源；SOURCE_BINDINGS 和请求的差分另完整保存。补充独审仅需核此差异；实际 HIA/Native/model/事务仍未执行。
