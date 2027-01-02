# 固定主仓 research 目录元数据补全

## 1. 结论

固定提交 `1533030be50eb790c62095c4c766a631a43329f4` 下，`research/` 的**完整目录元数据覆盖已闭合**，未解决子树为 0。本次不再依赖 GitHub 搜索的 100 条分页结果，而是从固定 Git 对象沿目录树取回全部子树，并重组校验 Git tree 身份。

| 项目 | 实际数量 |
|---|---:|
| research 根下一层条目 | 236 |
| 其中一级目录 | 235 |
| research 后代全部条目，不含 research 根本身 | 38,997 |
| blob 路径 | 32,469 |
| tree 路径 | 6,528 |
| 不同 blob 对象 | 23,886 |
| 不同 tree 对象，含 research 根 | 4,933 |
| 重组并验证的研究树路径，含 research 根 | 6,529 |
| 研究树身份不匹配 | 0 |
| 另行重组的主仓根树 | 1，59 个直接条目，身份匹配 |
| 未解决子树 | 0 |
| 本次读取源码 blob 内容 / 科学执行 | 0 / 0 |

主要结果见 [SUMMARY.json](SUMMARY.json)、[RESEARCH_TREE.json](RESEARCH_TREE.json.gz) 和 [TREE_HASH_VERIFICATION.json](TREE_HASH_VERIFICATION.json.gz)。

该结论只覆盖这个固定提交的 research 目录元数据。它不表示所有文件全文已审读、不表示其他目录/其他分支/后续 head 已全部覆盖，也不证明文件中的研究结论、程序或执行记录正确。

## 2. 失败分区如何闭合

原完整 `research` recursive 请求返回 `Transport closed`。本次沿原单层 236 项建立队列，先读取名称含 HCSN、cell、neuron、NDU、PFT 或 parameter_field 的 57 个一级分区，再处理其余一级分区。

本次共发出 398 个 recursive 子树请求：

- 397 个成功，全部 `truncated=false`。
- 1 个失败：`research/ndu_portfolio_continuation_20261229`，错误同样为 `Transport closed`。
- 该 NDU 目录使用先前已按相同固定 tree SHA 取回的完整单层响应，共 173 项，其中 163 个子目录、10 个文件；继续读取 163 个子树，全部成功且未截断。
- 复用的完整 nonrecursive 响应为 research 根和该 NDU 目录两份，没有改写原失败回执。

NDU 分区最终重组得到 24,288 个后代条目，其中 19,624 个 blob 路径。原失败不是空目录，分解后的完成也不使原错误记录消失。原错误见 [FAILED_REQUESTS.json](FAILED_REQUESTS.json)，逐次请求的路径、身份、状态、截断和返回数量见 [PARTITION_REQUESTS.json](PARTITION_REQUESTS.json.gz)。

本轮没有出现 `truncated=true`。所有成功子树及两份直接目录索引合并后，每一个目录 SHA 均可重算匹配，因此无需以“返回数看起来足够”来猜测完整性。

## 3. Git 身份验证口径

原 branch 响应绑定：

- commit：`1533030be50eb790c62095c4c766a631a43329f4`；
- 主仓根 tree：`ab8f1054b8f052af3c8f4caaf5b4903fa00671f6`；
- 主仓根目录中的 research tree：`4ee6010cfdb0f0067531bc79b02797f4236e062e`。

每条元数据保留 `path, mode, type, sha, size`；目录等 API 未提供 size 的对象记为 null。重组时按 Git 的名字排序规则处理目录名的末端斜线，再拼接 mode、空格、UTF-8 名字、NUL 和原始对象 SHA，构造标准 tree 对象字节并计算 Git tree 身份。脚本还检查重复路径一致性、父目录存在、mode/type 对应和每个请求根与上层树身份一致。

6,529 个研究树路径全部匹配，包含路径不同但对象 SHA 相同的目录。不同研究 tree 对象数量为 4,933，不能把 6,529 写成 6,529 个独立树对象。主仓根树另用其 59 个直接条目重算，匹配 commit 中的根 tree，再核对 research entry 的 SHA。见 [COMMIT_TREE_LINK.json](COMMIT_TREE_LINK.json) 和 [REPOSITORY_ROOT_VERIFICATION.json](REPOSITORY_ROOT_VERIFICATION.json)。

这是 Git 对象的结构完整性校验：名字、mode 和子对象身份与固定提交一致。**未下载所有 blob 内容，未重新计算 blob 对象，也未独立验证 API 的 size 字段。** API 报告的 blob 路径尺寸总和 841,905,300 字节包含重复对象路径，不是本次下载量或去重存储大小。

## 4. HCSN 相关入口发现

选择规则是路径名匹配 `hcsn|cell|neuron|ndu|pft|parameter[_-]?field`，不对文件内容作新的语义判断。

| 发现范围 | 数量 |
|---|---:|
| 一级相关目录 | 57 |
| 路径命中相关名称 | 29,367 |
| 路径字面包含 HCSN | 2,417 |
| 按 README/THEORY/REPORT/STATUS/PROTOCOL 等文件名筛选的报告入口 | 1,193 |

1,193 是文件名候选条目，可能包含冻结源、归档、副本及历史报告；它不是 1,193 个独立研究成果，也不是已经完成全文审读的数量。

完整入口表见：

- [RELATED_TOPLEVEL_CATALOG.md](RELATED_TOPLEVEL_CATALOG.md)：57 个一级目录的 tree 身份、后代数量与第一层报告候选。
- [HCSN_RELATED_ENTRYPOINTS.json](HCSN_RELATED_ENTRYPOINTS.json)：完整匹配规则与 1,193 个报告候选的 path/mode/type/sha/size。
- [HCSN_LITERAL_PATHS.json](HCSN_LITERAL_PATHS.json.gz)：2,417 个路径字面含 HCSN 的对象。

若后续开展语义补审，以下分区已经可以使用固定身份准确定位：

| 分区 | 后代条目 / blob |
|---|---:|
| research/hcsn | 190 / 164 |
| research/hcsn_fbsde_review_20261231 | 56 / 50 |
| research/hcsn_multi_observation_parameter_field_20261231 | 35 / 30 |
| research/hcsn_foundation_20261227 | 207 / 183 |
| research/hcsn_free_boundary_audit_20261230 | 76 / 69 |
| research/hcsn_arbitrary_prior_20261231 | 20 / 17 |
| research/hcsn_rsi_continuation_20261231 | 102 / 89 |
| research/cell_system_review_20261231 | 1,144 / 1,036 |
| research/cell_event_confluence_20270101 | 21 / 21 |
| research/ndu_portfolio_continuation_20261229 | 24,288 / 19,624 |
| research/pft_stable_transport_20261230_9712 | 73 / 53 |

本轮仅清点路径元数据，没有研究任何密码攻击内容，也没有读与此元数据任务无关的源码内容。

## 5. 重复对象与归并边界

本研究树有 2,500 组 blob SHA 对应多个路径、283 组 tree SHA 对应多个目录路径。完整对应见 [DUPLICATE_OBJECT_PATHS.json](DUPLICATE_OBJECT_PATHS.json.gz)。它可以帮助统一导航和识别相同冻结源，但不自动证明这些文件可删或其科学语境重复。例如，同一空日志或同一源文件可能合法地属于不同执行包。归并仍应保留原执行身份、失败记录和引用关系。

本次没有移动、删除或改写任何用户源码、历史实验或冻结产物。

## 6. 对前一轮消费者审计的增量

前一轮消费者审计中的“research 整体递归请求失败、搜索仅返回 100/3304”是当时真实观察。本补充保留原观察，新增以下完成状态：

> 在固定 `1533030be50eb790c62095c4c766a631a43329f4` 上，research 目录元数据已通过分区获取与 Git tree 重组闭合，未解决子树为 0。代码搜索本身仍存在分页和索引漂移；该问题已不再阻止此固定 research 树的目录清点。源码语义审计与后续提交增量仍需单独记账。

不得把该增量写成“全仓所有源码/结论审计完成”。其他目录、其他分支和较新提交不会因本次固定对象覆盖自动获得完成标记。

## 7. 复核与完整原件

Git中的大JSON索引以gzip保存，解压后与原始JSON逐字一致；映射、大小和两侧SHA见 [COMPRESSED_METADATA_MANIFEST.json](COMPRESSED_METADATA_MANIFEST.json)。SUMMARY和这些索引共同保留完整固定树，不把目录元数据当源码内容审读。

原52批API响应、队列、原错误、原始根索引和 `assemble_and_verify.py` 已完整保存在Library的 `RESEARCH_TREE_COMPLETION_BUNDLE.tar.gz`：3,565,903字节，SHA256 `8908238d15feb8bc49df3e8a7470dc823df18ed028e015a319a90b017f04197e`。在解包目录执行 `python3 assemble_and_verify.py` 可重做纯目录身份验证。该复核不访问源码blob、不请求网络、不运行科学。

本目录是该原件包的规范导航与压缩索引发布版，不重复保存52批中已有的相同路径内容。消费者全文审计与后继57个研究入口概览分别记录自己的语义范围。
