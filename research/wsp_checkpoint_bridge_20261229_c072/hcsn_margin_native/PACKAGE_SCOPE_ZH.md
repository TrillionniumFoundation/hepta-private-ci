# 本目录的保留范围

本目录保留实际执行的 HIA 源、Python 驱动、固定原始有理参考、冻结协议、原始构建/资格回执和独立审查。源与科学 JSON 字节未修改；中文独立审查与补充量化说明仅统一术语。

`manifest.json` 是原执行目录的完整清单，其中包括已实际执行的 17,824 字节 `qualification/hcsn_column.so`。仓库不嵌入这个生成的 ELF；它的 SHA-256 为 `bb0a3d9065a0c870449f7482868e1c5a4288e456c4aae59bf839c9cf722843f4`，随单独的原生执行工件附件保留，也可由固定后端和源码重建。`published_manifest.json` 列本目录实际发布文件，二者用途不同。

原构建回执中的 `native_emitted_not_executed` 表示编译阶段；随后 `qualification/qualification.json` 的 `native_hia_executed=true` 记录真实加载和执行，两份回执均保留。

函数返回 1 表示这一列满足给定正阈值；0 表示该充分条件未满足；2 表示编码无效或不支持。调用方须明确比较 `status == 1`。多个列必须绑定同一模型、状态域、时间单位、权重和阈值。真实风险率全域界、编辑效果、NDU 和公共 MCP 路由没有由该单列核自动证明。

补充的 `quantization_budget_manifest.json` 绑定原执行目录中的量化说明、驱动和结果；发布目录的中文说明做了上述术语编辑，其当前摘要以 `published_manifest.json` 为准。新增两次原生调用复用了原 ELF，没有重编译或重跑原 10,439 例。重跑补充驱动应使用独立输出副本，保留本次结果；原执行驱动的同名输出行为没有在事后改写。
