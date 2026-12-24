# S3 非科学装配与元数据结果

## 实际完成

固定父目录为 /home/qian-qi/.cache/ndu-hard-mac-s3-runtime-282018167c22-v1。装配、元数据入口及本交付分别有独立实际 H，不替代后续科学派发或 Git publication receipt。

| 阶段 | 实际 H | exit | stdout / stderr | 终态 |
|---|---|---:|---:|---|
| 只读准入 | 1a2a5d3216b-d253-17623 | 0 | 1930 / 0 B | 双 EOF，complete/durable/confirmed |
| create-only 装配 | 1a2a5d38ce1-d253-1762a | 0 | 232 / 0 B | 双 EOF，complete/durable/confirmed |
| prepare_identity | 1a2a5d4765f-d253-17643 | 0 | 167 / 0 B | 双 EOF，complete/durable/confirmed |

完整白名单请求/状态/原始日志投影在 ACTUAL_H_PUBLIC.json；完整原回包保存在父目录 control_v1/ACTUAL_NON_SCIENCE.private.json，私有原包不发布。

## 110 → 111 → 112

装配得到 110 件、1,045,501 字节；SOURCE_PLAN.json 为 17,041 字节，SHA256 d27c027595182d4d7bdfa87c0d8d29b6e4714c6117a74cc5b5c073cd6a302cfd。其全部 110 项与旧冻结源、S3 review、有限资格及实际 S2 的独立来源映射相等，AST 检查已随实际装配通过。

prepare_identity 新增 execution/RUNTIME_EXTRA.json 后，SOURCE_FREEZE.files 列 111 项；SOURCE_FREEZE.json 本身计入后，完整 frozen_v1 为 112 件、1,252,842 字节。原 110 项均保持原 SHA 和长度。

| 原件 | 字节数 | SHA256 |
|---|---:|---|
| frozen_v1/SOURCE_FREEZE.json | 17116 | 41fdd0c3d51bed9e8d8bd62fd63a8ac10cc8b386b8b61e7fe820e5309ccc42a5 |
| frozen_v1/execution/RUNTIME_EXTRA.json | 190225 | e1a9c84ba624ec090e277ab9d1249df121efa291ea6cb862204afa1f3c614e93 |
| metadata_run_v1/RESULT.json | 27244 | e7573b5a8c69b7f59cd4f4066ff706e37ee8f2aa55164cfa34d5bdfb05ade850 |
| metadata_run_v1/MANIFEST.json | 108 | acb2bf1125d29f9fb374771c1434187580ec3da936ff210ddccd84319ca4d15b |

FINAL_FILES.json 独立列全部 112 文件的完整 SHA256、Git blob、文本行数及字节数。FROZEN_PATCH_GROUPS.json 给全文件新增时的 19 个小提交组，每组少于 500 行；已发表的相同字节可由根代理复用其 Git 路径。

## 真实元数据与 IO 边界

元数据通过：passed=true、errors=[]；scientific_imports、arrays_decoded、model_calls 均为 0。执行路径为固定 venv/bin/python，使用 -I -S -B -X 和首次创建的空 cache；未换成系统 Python 路径。

只读准入实际读取并核验 135 个源/装配输入、1,587,402 字节，全部输出位置初始不存在。装配仍按原实现读入完整材料，create-only 写出并完整回读；这里不把 135 输入长度之和冒充装配全部 IO。

元数据实际扫描 10 个训练输入，单遍 1,932,942 字节。成功路径中的 before/after 两遍完整哈希共对应 20 个文件读取、3,865,884 逻辑字节；数组未解码。14 项保留运行库单遍 499,303,194 字节，两遍完整哈希对应 998,606,388 逻辑字节。运行库和训练输入的前后身份均相等。

RUNTIME_EXTRA 另保存 703 项实际身份，其包含范围为 stdlib 的 .py/.so 与 11 个 NumPy RNG 文件，包含 ctypes/_layout.py。全部 703 项及字节总量来自实际保存 JSON，不重新扫描运行库；这不是全部 Torch 依赖的来源证明。STAGE_IO_SUMMARY.json 给出两遍逻辑哈希量与确切范围，不将其称为物理磁盘字节、系统调用总数或推理成本。

prepare_identity 实测 CPU 为 633,771,381 ns，wall 为 1,180,473,725 ns，计时截至结果封存前；最终写入与 H 收尾不在该计时中。源、助手、上游来源树的额外读取仍存在，未用上述局部数值冒充全部 IO。

## 完整字节交付

FULL_NON_SCIENCE.tar.xz 为 216324 字节，SHA256 6c9b75d785173146b7cbbe11863fc6d8eb923860dbd8cdc0249fc49ed8b324bb。归档含 112 冻结文件、SOURCE_PLAN、完整 metadata RESULT/MANIFEST，共 115 件，全部逐成员字节回读相等。它保存源和元数据证据；外部运行库与训练数组仍由原绑定引用，不在此档案内。

公开传输有 2 个分片，标准片长固定 196,608 字节，最后一片保留实际长度。PARTS_MANIFEST.json 给顺序、offset、长度、SHA256、Git blob 与全档重组身份；全部分片已拼接并与全档完整比较。ARCHIVE_MEMBERS.json 给 115 原件身份。完整 tar.xz 本地留存，发布时使用分片即可。

本独立交付仅读取、提取保存 JSON、散列、统计文本行、压缩和比较字节；没有导入研究模块或重新执行资格、成本、LP、模型、反向 API。READBACK.json 保存最终 112 件未变、元数据原件未变、空 cache 与科学输出尚未创建的事实。包装自身费用在 BYTE_CHECK_COST.json，和元数据费用分开。

本代理没有启动 prelaunch、collector 或任何科学阶段，没有推送 Git。后续需要根代理对最终源码的真实发布、完整内容/blob 与正常 ref 回读，生成实际 publication receipt，再按既有门继续。现有五项端点接受门及资源合同保持原字节。
