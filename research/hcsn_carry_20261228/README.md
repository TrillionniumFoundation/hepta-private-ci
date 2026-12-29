# 0.1B 本机可迁移会话

**压缩文件 hcsn_carry_0p1B.zip 在独立目录完成了关闭、重启、回退和离线原权重对照。** 用法见[随包说明](START_ZH.md)。环境为 Python 3.12.16、NumPy 2.3.5 和标准库 SQLite。无需仓库、模型服务、原始数据、HIA 动态库或 GPU。包内不含以往会话、真实请求、测试标签或训练集。[固定清单](ASSETS.json)绑定 22 份资产，[整包记录](PACKAGE.json)含 29 项文件的总量和压缩摘要。

## 通过的检查

- 从无损分解逐张量展开 100,824,092 个 F32 权重词，加载原首层词组写入和[三个中间块](../hcsn_interior_20261228/README.md)的 12 份物理行列。用 NumPy 的 int64 实现与[共存原型](../hcsn_duplex_20261228/README.md)同样的 Q40 外积，动态物化首层 48 个 drive 行，time 同一区域保持各自的时间常数。离线会话通过显式命令选择路径，语义和记忆不会混为一条输入。仅运行 CPU 推断和直接赋值。
- [回放](TESTS.json)按既有 968 项更新逐步核对，序列摘要与原生 HIA 一致。8 个检查点各验证整数场、240 个值、完整 drive/time 和全部 208 个张量的整模摘要。初态与末态再按原物理路径核对四个合成事件的隐藏、七头、终态及五句手工例子的 24 层隐藏和完整 77 维分数，逐字一致。比较依据为[物理参考](REFERENCE.json)，不使用评测集做权重修正。
- SQLite 单次写入在事务内读取当前版本并检查调用者预期版本。值由实际 48 行激活解出。保存前重建完整整数场并核对。测试包括两个连接交错操作、不同进程打开同一状态、冲突、来源独立撤销、删除、备份到新分支、14 项错误拒绝和单独的事务意外退出。进程在 SQL 更新后、提交前退出，随后恢复到原已提交版本。数据库示例占 204,800 字节，独立恢复帧占 98,452 字节。命令关闭后不保留事件神经状态或输入文本。
- 包大小 7,633,511 字节，解压文件总量 9,475,796 字节。对最终压缩文件独立解压、清除 Python 导入路径后执行 check.py，用时约 38 秒。除计时外，与开发目录的单独运行记录一致。再次从白名单打包，压缩文件逐字相同。

## 仍有限制

每个来源有 80 个物理键，每格取值为 0 到 15 或空。来源是本地编号，并未实现身份认证。只有每个来源最近一次操作可以撤销。恢复备份会创建独立分支。摘要验证不能防止掌握本地文件权限的人伪造数据。该工具不提供跨主机访问、生产签名或不可回退日志。

意图分类仍依赖人工概念和固定英文类别，激活得分没有校准。独立示例中，“My contactless card stopped working.” 返回 contactless_not_working。“Where is my new card?” 却优先返回 getting_spare_card，把 card_arrival 放在第三名。一个无匹配字母串会得到 abstain。不能依赖这些结果自动执行用户事务。写入离散记忆也不会改进未知英语表达。

## 复算

在仓库根目录，以下命令只读取保存的证据，不需要样本或检查点。末尾可附 ZIP 路径，同时检查压缩包内容。

~~~sh
T=tools/hcsn/carry_20261228
R=research/hcsn_carry_20261228
D=research/hcsn_duplex_20261228
python -I -B "$T/review.py" "$R" "$D"
~~~

重建压缩包需要已解开的三档离线实验包目录 BASE 和[内层写入](../hcsn_interior_20261228/README.md)生成的 12 份补丁目录 PATCH。这里只取 0.1B 展开资料、固定词表和两个纯 NumPy 模块。不会扫描并附带目录中的其他数据。

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
I=research/hcsn_interior_20261228
python -I -B "$T/build.py" "$BASE" "$I" "$PATCH" "$R" hcsn_carry_0p1B.zip
python -I -B "$T/review.py" "$R" "$D" hcsn_carry_0p1B.zip
~~~

需要独立重算物理参考时，另需原始检查点 M、首层词组安装根 DRIVE 和上一共存实验产生的 8 份只读快照目录 STATE。单独重算只使用内置合成事件与人工示例。此步骤不属于终端用户使用包的依赖。

~~~sh
export PYTHONPATH="$PWD"
python -B "$T/reference.py" tools/hcsn/duplex_20261228 "$D" "$M" "$DRIVE" "$I" "$PATCH" "$STATE" > reference_check.json
cmp reference_check.json "$R/REFERENCE.json"
~~~

类别表来自 Casanueva 等人和 PolyAI 的 [BANKING77](https://github.com/PolyAI-LDN/task-specific-datasets/blob/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data/categories.json)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 原样附带。
