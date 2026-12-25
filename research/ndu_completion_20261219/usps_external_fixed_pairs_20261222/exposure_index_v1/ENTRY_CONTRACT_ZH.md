# 已知暴露索引薄入口（未执行）
本批在 Batch A 之上只增加 run_index.py、完整源冻结、位置模板与一次请求；复用原 Reads，单进程，无新 owner/子进程/模型/联网/采噪。
入口读取实际 SOURCE_FREEZE 的完整 SHA 参数，并核全部 12 个源路径：Batch A 八件、入口自身、三个原 byte/number helper；不能仅凭目录名或 Git HEAD 放行。
实际 Python 必须是已固定的 /usr/bin/python3.14（7477160 B，52e0a13e…），以 -I -S -B 运行，首末完整读核其 SHA。
只按已核 raw bytes 按依赖顺序加载七模块；加载尝试与返回分别记录。新模块有标准库导入，原 NPZ header 在未来实际调用中会作有界 ast.parse；本次作者没有导入/AST/执行它们。
标准库语义仍是固定解释器环境的实现前提；本索引不是 stdlib/原生库的机器精化或硬件证明，不将 Python 二进制 SHA 独自说成全部加载模块证明。
## 来源输入
SOURCE_LOCATIONS.proposed.json 的七个历史 NPZ 位置故意为 null；即使两个已知路径存在，原九件不全仍拒绝。
Root 核实际原档案及容器后，另保存 SOURCE_LOCATIONS.actual.json（同 schema，仅 paths），完整 SHA 作为第三个入口参数；禁止将占位词作为实际值。
Library 完整档资源已定位，但当前 manifest 不写已经下载、整档 SHA 已核或提取已完成；Root 实际完成后才可填写原文件位置。
位置文件全读、全 pin、首末字节比较；任意路径的内容仍必须满足 Batch A 固定容器身份，不因路径变化放宽数据。
八份 NPZ 必须是原实际数据，历史 seed/版本不能授权重建 missing x；旧 USPS test 的无噪声确定性转换来源另有完整固定源码。
成功索引只覆盖四个显式已暴露域；private_history_complete、writer_disjointness、semantic_independence、real_holdout_qualified 保持 false。
## 真实有限预算
独立一次 key：ndu-known-exposure-index-282018167c22-v1；work 240 s / final 280 s / H 300 s，512 MiB / CPU100，不承诺数据必在时限内完成。
bootstrap/源首末/Python 首末/输出全文回读统一最多 96 次读取、24 MiB 返回字节；每次 read 预留 cap+1 且所有返回先计费。
原数据 Reads 另限 18 次、6072636 B；合计文件返回字节严格少于 32 MiB。NPY 解压 cap 4891227 B 和 BZ2 32 MiB+1 独立列账。
输出总帽 8 MiB，正常写入预留最后 64 KiB 给失败，最多正常四件/含失败五件；每次写计全部实际返回、fsync、显式 close，正常文件完整再读比较。
stdout 保留 1 MiB，stderr 64 KiB；Root 读取全部字节与 EOF，不把输出摘要代替 RESULT/库存。工作没有新的科学模型/AD/数值搜索。
## 输出与失败
正常四件为 KNOWN_EXPOSURE_INDEX.json、EXPOSURE_ROWS.json、RESULT.json、OUTPUT_MANIFEST.json；manifest 含前三件 pin，stdout 再给四件 pin。
RESULT 的 complete 只记录算法、输入/源首末与前两个数据输出阶段；整体成功还必须是原 H integer exit0、三终态、双 EOF、最终库存和 stdout 后 deadline 全部闭合。
完整索引不能由它的 all_declared_sources_complete 布尔独自授权；Root/后继 cohort 必须绑定本次真实 RESULT、manifest、H 与完整四件。
任何正常阶段失败保留 work、data IO、bootstrap IO、原首错；结果写入/最终库存失败用 create-only FINAL_FAILURE.json 尝试保存，不覆盖原文件。
初始非法 argv/解释器标志或 output 已存在时尚无 owned 输出，保留非零与完整 stdout 首错；不向已有目录补写。
若最后 stdout 后截止失败，H 非零即拒绝，保留此前结果而不改写为通过；进程被外层终止亦不能伪称完整成本。
新数据读取转换未执行；所有 future status/pins/H 均由 Root 实际产生。未写 Git tree/commit/ref，只有不可变 source blobs。
## 小范围人工核点
F32→F64 是精确值上转并保留符号零，F32/64 exponent 全1拒绝；它不是重新生成 mask/noise。
旧 USPS 每个目标只用四个原十进制 Fraction 的精确和与 /8 后的一次 F64 舍入；没有 exp/log 或模型参考。
五个输出尝试/8 MiB 帽均含失败原件；源冻结与实际位置模板不含授权下载 URL、headers 或其他凭据。
