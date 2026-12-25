# 最小差分
父 revision_02 保留；精确源差分见 PATCH_FROM_REVISION_02.diff。
只增加634B已知配置identity、cwd路径和已存在空flags条件，保存固定识别标签；其余拒绝条件不变。
private/public schema变v3，source_scope相应收窄。
本目录没有新AUTH/REQUEST；新controller接线另行冻结并授权。
旧prepare失败和配置identity在SOURCE_BINDINGS绑定，不回填旧结果。
