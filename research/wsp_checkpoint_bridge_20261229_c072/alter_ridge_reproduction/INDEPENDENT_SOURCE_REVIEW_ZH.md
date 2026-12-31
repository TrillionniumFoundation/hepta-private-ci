# ALTER 小矩阵复演：修订后独立源审

## 结论

v1 唯一提出的执行合同问题已在首次科学执行前修复。此次只审原 wrapper 的增量、前后协议及全部 22 项输入身份；未 import 被审模块、数值库或执行作者例子。检查时 qualification 仍不存在。当前版本未发现剩余数学或执行接线阻断，可以提交 root 按其单次预声明决定执行；这不是实际结果 PASS。

## 精确身份

- PROTOCOL.json：5864 B，SHA256 `7c19d2f3be5a12e19409efb9a5e82fb471f228f6f7baf3e6b8f6bac4c2ba61cd`。
- run_reproduction.py：10294 B，SHA256 `73cb02abc44c3f08a833c55a9c9fca2e5592ea2d6de239049dcb5612216f6769`。
- PREPARATION_HISTORY.json：599 B，SHA256 `9fca1a87c045530a785aa379e27cad0d0e913278534d29fa9c76d5465074cb3c`。
- 前一版完整源审 INDEPENDENT_SOURCE_REVIEW_V1_ZH.md：5135 B，SHA256 `41a4f17a12381bee154710f631692b178360e7d3f2a53314022d773be194b00d`。

原协议 429abdcc…f887e2 和原入口 fe2e54f5…c2c73f 已以 preparation_v1/*.source 原字节保留并纳入新版 22 项输入。独立重读所有 22 项长度与 SHA256，全部一致。协议除增加准备修订说明、新输入身份、入口 pin 和预载要求外，资源、单次限制、原作者种子/矩阵/容差及四组判据未变。

## 唯一代码差异及其作用

实际 diff 仅增加 importlib 与 8 行预载逻辑。审计 hook 与输入身份检查完成后，先导入 NumPy/SciPy 并核对既定版本，再把固定 replay 路径置于搜索首位，导入该版本 wsp_cl.ridge_path 并确认 ModulePath 存在；全部完成后才进入未改的作者 example。

缺少 NumPy/SciPy、版本错误或固定 ModulePath 导入失败现在会在 author_example_executions 置为 1 前结束。因此作者例子的 ImportError→NumPy fallback 分支不会因这类缺失被运行。若后续 ModulePath 构造内部的 scipy.linalg 导入或数值分解失败，错误会直接上抛为失败，也不会进入作者在模块导入处的 fallback。原 example、官方 helper 原件与 replay 均未改变。

前一版源审的其余结论继续适用：四组门分别是 dense 正规方程一致性、固定 strength 网格与三点有限差分、SciPy 广义路径一致性、O4/RegMean 数值关系。AlphaEdit 仅打印度量，不是额外等价门；rank=4 仅为该固定实例，不能代替一般秩保持。PORTABILITY_THEOREMS_ZH.md 的全局二次最优、固定因子宽度与数学秩区别、加权收缩以及普通范数/未覆盖探针放大反例，均在原审查中逐项核对正确，数学稿字节未变。

## 仍需实际证据的事项

资源限制与禁止 fallback 已从源码接线核验；实际库版本、导入模块路径、全部作者判据、有限数值、资源终态、输出完整性及前后输入身份仍只能由唯一实际运行回答。本次没有数值运行，不把源码结构、理论推导与机器人/Hepta 端到端效果混称复现。
