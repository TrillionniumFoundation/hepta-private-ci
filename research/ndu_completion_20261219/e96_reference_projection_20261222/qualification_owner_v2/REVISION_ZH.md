# 资格 owner v2：真实 connector 发布依据

原 owner v1 已字节冻结但没有执行资格，原件与回执完整保留。本修订只更正发布证明接口及新source/auth路径；60例、数据、运行库内容、五项4MiB writer cap、150/170/180s、16MiB/64文件和单H进程方式不变。

v1的 publication() 沿用了旧git进程式 actual_ref.exit_code=0，与本次真实GitHub connector更新ref不符，不能把connector成功虚构成git实际退出0。

v2显式读取 observed_commit（40位）、source_manifest_sha256、normal_ref_full_content_and_blob_equal is True、verified_ref_update_succeeded is True。后两项由Root在真实connector更新及正常分支全文/blob回读完成后投影，不增加任何网络调用、git进程或新验证器。三个先决源的已发表commit保持精确固定。

SOURCE改为 qualification_owner_review_v2，AUTH改为 qualification_owner_authorization_v2/AUTHORIZATION.json，授权schema为v2。输出根与唯一资格H key仍是原预定v1，因为资格从未运行；这不是重放任何实际任务。Byte authoring使用自己新的v2 key。

e96_qual_owner_io.py和e96_qual_owner_saved.py逐字相同，原60例与全部三源包不变。新的字段不能代替H实际exit0、三终态或stdout/stderr双EOF；程序仍将这些列为必须由Root外部核对的条件。

本轮只做AST、归档和全文字节回读。原owner v1的作者H0只证明字节写入完成，不是资格H0。缺失的Torch libc10属于后继科学runtime门；本资格只核并使用固定NumPy及stdlib，没有因此绕过科学缺库。
