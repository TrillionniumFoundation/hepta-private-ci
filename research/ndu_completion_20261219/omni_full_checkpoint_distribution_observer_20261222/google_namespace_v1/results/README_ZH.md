# Google namespace guard：单次有限资格实际结果

固定 source publication 为 0d2d5963761ce88bf1f236ed7d8d3e7eeb089092。
唯一 H 作业 1a2a405210c-d253-14b2e 实际 succeeded / exit 0；非 timeout，双流完整持久、终态已确认。
stdout 30 B，stderr 0 B，双 EOF。没有自动重试。

## 固定结果

18 / 18 情形通过：1 项应接受、17 项应拒绝；全部原记录见 CASES.jsonl。
包括模块名、fetch 时点、请求/解析路径、owner 数量/name/version/root、链接/类型/权限/uid/尺寸及同尺寸字节漂移。
正例仅登记一个官方 namespace 普通文件，whole_distribution_verified=false；未把 google-colab 整包准入。
各负例保留固定预期错误与实际错误，未以任意异常冒充合格拒绝。

candidate 为 28,904 B / c046547ee56442cbb0a7b29042c15cf49507d9ccc5492f5356ed9d07018c58a9。
官方 namespace 为 774 B / c2ae5d4e8e9c6e95ab2b0ffaa19dbb5ebcaf85f78743452b4d0f8d215ce9be02；
来源 googlecolab/colabtools@b82964b68358d9e6304689cc3db59b5e035a88ad 的 google/__init__.py。
解释器、9 个声明标准库文件与 3 个固定资格文件共 13 项首末身份一致；这是选定文件范围，不是完整解释器/标准库/native 闭包证明。

## 适用范围

本次只经 AST 提取新 guard，使用固定官方字节及模拟 filesystem/owner；0 候选模块导入、0 Torch、0 网络、0 provider 文件访问、0 模型。
未证明现场 qiqian 的 google/__init__.py 字节已匹配官方来源，也不证明完整 LoadedClosure、ABI、checkpoint 或 80-forward 流程通过。
fetch=False 拒绝首次未知 namespace 来源；父 known 分支仍允许再次核验已经验证的同一文件。
新云流程继续执行全部原来源、RECORD、native、device、ABI、checkpoint、费用与时间门；此有限结果不替代它们。
旧失败任务及原 null 字段保持原件，不由本次 fixture 结果补写。

后继完整 profile 的 30 指冻结输入文件数；原文本闭环仍为 4 请求、最多 80 forwards。
