# v2 冻结：仅修复 CE 门的 JSON 类型边界

v1 在本轮执行中保留六个完整负例与九个持久化失败正例，详见
[`INVERSE_TARGET_V1_FAILURE_ZH.md`](../../hcsn_audit_20261219/INVERSE_TARGET_V1_FAILURE_ZH.md)。
本修订不更改输入、随机种子、标签、物理参数盒、读出、步长网格、
容差、最大更新次数或科学通过条件。

## 源改动

`editor.py` 只把 `decrease > guard` 转为 Python `bool`，避免 NumPy
布尔值无法由标准 JSON 序列化。比较结果不变。

`run.py` 新增可选 `--manifest`，默认仍采用协议内 `source_manifest`。
显式 manifest 必须解析到协议声明的同一路径，并仍执行实际协议绑定、
全部源哈希、父逆哈希及运行后源核对。CLI 旧用法仍可解析；历史 v1
必须使用旧 Git 源，不能让修改后的源绕过其旧 manifest。

`serialization_check.py` 从实际 editor AST 取出该门，用正、零、负
CE 差检查原真假值保持以及 Python bool 类型，再调用实际保存器核对
JSON 与 NPZ 哈希。它不构造科学数据，不调用物理逆、不做 SVD 或训练。

v1 `protocol_v1.json`、`FROZEN_SOURCES.json`、`FREEZE_RECEIPT.json`
及原始结果不改动。v2 协议只改变 schema 版本与 source_manifest 路径；
其余字段与 v1 逐项相同。v1 的执行失败与 v2 的后续执行需要一起计入研发费用。

## 发布后的唯一执行入口

```sh
python -B run.py --protocol protocol_v2.json --manifest FROZEN_SOURCES_V2.json --output results/run_v2
```

本文件写入时 v2 尚未科学执行。发布源和冻结身份后再按该协议执行一次，
保留所有失败、候选、计时及未达到预期的结果；不以 v2 覆盖 v1。
