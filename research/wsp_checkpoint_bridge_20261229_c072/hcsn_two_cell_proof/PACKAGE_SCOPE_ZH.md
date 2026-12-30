# 本目录与原执行工件

`manifest.json`绑定原19个交付文件，含真实的 `qualification/column.o` 和 `qualification/column.so`。本仓库不嵌入这两个生成文件；它们随独立执行工件附件原样保留，源、构建和验证回执仍足以核对身份。

`published_manifest.json`列出本目录实际发布的源、原结果、原SMT查询/结果、原manifest和新增独立审查。隔离安装的 `proof_deps` 不包含在交付中，固定Z3绑定与库摘要已在原machine receipt中保留。

复现使用同一个已固定Hepta编译器及相邻通用HCSN原生工件，并选择新的输出目录。仓库中的冻结回执不应被新的运行覆盖。
