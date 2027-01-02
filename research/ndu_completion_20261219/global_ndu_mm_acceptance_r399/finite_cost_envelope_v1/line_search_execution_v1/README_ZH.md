# 原单次执行的冻结控制源码

这里保留 a8abdd/session94831 → 2f0b74 exit 0 的原 owner、freeze 与请求，字节与原 76aca611f5881a49769ace2c661875d70a99659e 完整包一致。原请求中的 SOURCE_ONLY 是执行前状态；其实际结果见上级目录 LINE_SEARCH_EXECUTION.original.json 和 LINE_SEARCH_ROOT_ACTUAL_ACCEPTANCE.json。

原绝对路径、解释器与 create-only run identity 按历史保留，不把复制后的控制源码冒称新的执行。四个功能模块在上级目录；可用标准 unittest 调用 test_affine_line_search.make_suite({}) 重现功能定义。任何新受限执行应有自身的新身份与输入冻结，不能重派原请求。完整原 RESULT 304797 字节/878d57afe14239504ac3f3a9ee97366cc63dd56d5dd9c58ead8385d13c239c18 与所有源、双流、首末记录由完整实际归档保留。
