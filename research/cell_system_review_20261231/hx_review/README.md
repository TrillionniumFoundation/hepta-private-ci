# HX 保存结果的独立复核

本目录保存实际使用的两个纯标准库脚本，字节保持原执行版本。它们读取固定科学来源及原始产物，不 import 项目模型，不生成 field/jet，不运行原 qualify，也不提交云任务。

| 脚本 | 输入与输出 |
|---|---|
| recheck_hx_published_result.py | 第一参数为输入目录，包含 RESULTS.json、PUBLIC_RECEIPT.json 及按仓库路径排列的六份冻结来源；第二参数为输出 JSON。核对19项身份、精确阈值与摘要一致性，保留近似展示的1 ULP差异。 |
| recheck_hx_raw_artifacts.py | 一个准备目录参数；读取原 ZIP、manifest、Git 索引及两份 JSON，输出该目录内 research/cell_system_review_20261231 的两个 HX_RAW JSON。 |

归档固定提交为 `22d8988d0e3186328a0d6f5919c100c4e7e69e35`，科学来源为 `93bbb130433dc0a2579e82bfa99a7682cee342ec`。FIXED_GITHUB_FILE_INDEX 保留当时 GitHub 目录返回的身份，不代表当前 main。脚本逐个核对实际归档字节。

## 输入布局

准备一个独立目录，放入以下内容。路径均相对该目录；原科学文件通过固定 Git 版本读取，不用当前源码或新生成产物替代。

| 相对路径 | 固定来源 |
|---|---|
| IDEAL_HX_FIELD_R4_V1.zip | 22d8988 的 tools/hcsn/financial_feedback_field_20261230_r4/run_v1 同名文件 |
| FIXED_GITHUB_FILE_INDEX.json | 本目录同名文件 |
| RAW_ARTIFACT_MANIFEST.published.json | 本目录同名文件；字节等于原 run_v1/RAW_ARTIFACT_MANIFEST.json |
| inputs/PUBLIC_RECEIPT.json | 22d8988 的 run_v1/PUBLIC_RECEIPT.json |
| inputs/RESULTS.json | 22d8988 的 run_v1/science/RESULTS.json |
| inputs/tools/hcsn/financial_feedback_field_20261230_r4/{interval_core.py,model.py,qualify.py,THEOREM_ZH.md,PROTOCOL_ZH.md} | 93bbb130 的对应五份源文件 |
| inputs/tools/hcsn/feature_identifiability_20261230_r2/model.py | 93bbb130 的对应源文件 |

使用正常 Python 执行，不启用删除 assert 的优化模式。两个脚本只将审核输出写入给定准备目录，原科学来源不会被修改。原始审核确认18成员、17项 manifest、157叶覆盖、313尝试/156失败，以及2,504项保存误差的精确代数，最大界严格小于2e−13。

结论以保存的解析导数包含为前提，不独立重证这些包含、Taylor余项或Horner舍入引理。它不增加HIA、Agentd或任务泛化资格。详见[原始产物审计](../HX_RAW_ARTIFACT_RECHECK_ZH.md)。
