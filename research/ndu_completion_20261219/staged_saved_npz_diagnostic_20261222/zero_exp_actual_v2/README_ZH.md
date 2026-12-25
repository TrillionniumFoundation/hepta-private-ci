# 保存 NPZ 的实际 cheap 诊断原件

实际 H `1a2a7ff7adb-d253-1c076` exit 0；三终态标志和双 EOF 已核。固定 7103/k4、8207/k5、9301/k4，各 512 输入，共 1536 对保存端点。全部保存均值、负项索引、q+ 整数律及实际 MAC 对原 SUMMARY 精确相等。

12 个原件、10945126 B 已由 Root 完整读取并核 SHA。三份 512 行 JSONL 各拆为四段原始 128 行字节，以满足每次提交少于 500 文本变更行；没有重新序列化 JSON。ORIGINALS.json 给出完整及分段 SHA。运行 `python reassemble_originals.py /path/to/new_directory` 可生成原始 12 个文件，目标目录必须不存在。

| seed / k | quality 下降行 | pixel 上升行 | MAC 上升行 |
| --- | ---: | ---: | ---: |
| 7103 / 4 | 369 | 244 | 78 |
| 8207 / 5 | 412 | 267 | 42 |
| 9301 / 4 | 384 | 270 | 78 |

三组平均 quality、pixel、MAC 条件均通过；上表保留逐输入负项。此诊断不执行模型、AD、LP、exp/log 或 CE，新的 root CE、Armijo 和五门结果保持 null。旧 CE 只作为历史字段，原 TRACE、observer、Dense 调用和时序没有重建。

实际登记 11850369 Fraction 操作，1536 行、3072 端点 payload、1443840 叶律乘积、983040 MAC 乘积；Fraction 最大位长 277。脚本账本到 stdout 构造约 wall 14.419601300 s / CPU 13.559675186 s，不能当作整个外层 H 时长。

完整原始 stdout/stderr 与 H 身份见 ACTUAL_H.json。新 CE 与固定 epsilon=1/512 鲁棒根检验是后续独立新计算，不由本结果代替。
