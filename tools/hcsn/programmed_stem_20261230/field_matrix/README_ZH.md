# HIA v9 多值电影关系路径器

**已将一至三跳的活动集传播放进一次 HIA 原生调用。** 对 [Cinema 固定预测摘要](../cinema/PREDICTIONS.json) 对应的 40,159 行，用四个图快照、两种输入、四项路径控制共调用 1,285,088 次。954,231 次有非空程序，累计返回 4,836,218 个成员。完整输出与旧流逐字节相同，摘要为 05d3fb65b754129d9f1e537cd272fb8548c964d5eed56ba9919e6b8552b4dd1a。

这是一项等价替换测试。只读公开电影图和已冻结的根节点、事件观察。按 [电影头](../cinema/head.py) 的 15 个 F32 位面重新读出每个地址及清历史对照，另跑关系轮换和只走首跳。编码、计算完成后才逐条核对原有解答流。没有把各题目标、正确性或答案行作为图输入，没有提升或重估原始问答准确率。图的四种版本、问题和逐题预测均不包含在交付文件中。

## 执行边界与接口

| 步骤 | 实际执行 |
|---|---|
| 词表、正反向稀疏权重编排、增量、压实、快照、核验 | 宿主 Python |
| 从根和程序逐跳读关系列和目标、前沿迭代、并集、按跳去重和去根 | [walk.hepta](walk.hepta) 原生 HIA v9 |
| 三步 θ 历史位写入、系数读出、阈值门和第三跳重访分化 | [timed.hepta](timed.hepta) 第二版原生 HIA v9 |
| 程序地址的 HCSN 数值消费、参数打包、结果排序及名称映回 | 旧数值头与宿主 |
| 核验基线 | [scene.Graph.lookup](../cinema/scene.py) 的集合传播和独立三点稠密穷举 |

[生成器](program.py) 继承已固定的 HIA 汇编写法。[构建](compiled.py) 先核对源码和生成结果，再由 [原 75 件编译器依赖](../action_native/DEPENDENCIES.json) 经验证、机器码发射、两次链接比字节和 ctypes 调用。运行时使用标准字节借用入口，位图清零通过编译器的 buffer.fill_range 降低为 memset。没有用 C 另写一遍关系循环。原版机器码 17,661 字节，带 θ 为 20,871 字节。首次本机运行在完整重放时失联，复验环境重新生成原 HIA 的源、核心、对象、动态库摘要逐项相同，并重新按固定公开版本生成预测流，完成普通路径器的全量比对。

在本目录调用，deps 是已有本地编译器闭包的路径。这里演示多值、反向边和可追溯权重更新。每个坐标权值为 1。没有记录的有效坐标取 0。

~~~python
from matrix import Matrix, Stack, Session, build
from theta import SessionTheta

def example(deps):
    plain, _ = build(deps)
    timed, _ = build(deps, timed=True)
    graph = Matrix.compile(4, [(1, 1, 3), (2, 1, 3), (2, 1, 4)])
    old = Session(plain, graph)
    assert old.lookup(1, (1, 11, 1)) == (3, 4)
    assert SessionTheta(timed, graph, 1).lookup(1, (1, 11, 1)) == (3,)
    assert SessionTheta(timed, graph, 2).lookup(1, (1, 11, 1)) == (4,)
    shelf = Stack(graph)
    snap, changed = shelf.edit(shelf.active, [(2, 1, 4)], [])
    assert Session(plain, snap.matrix).lookup(1, (1, 11, 1)) == (3,)
    assert old.lookup(1, (1, 11, 1)) == (3, 4)
    assert shelf.undo(snap).matrix is graph
~~~

Session 绑定不可变快照且独占工作区，lookup 用互斥锁保护。改权后需要显式把新快照交给新的读取器。图更新不含外部事实真值的发现，也没有持久化事务。重复写入和旧版回滚语义、传播证明以及边界反例见 [THEORY_ZH.md](THEORY_ZH.md)。

## 实际权重与编辑

联合词表 43,434 个节点。原图 134,741 条输入三元组规范化为 133,582 个前向坐标，增加 97,521 个允许的反向坐标，共 231,103 个非零元素，112,634 个非空关系行。三个原图缓冲区分别占 347,480、901,080、462,214 字节，合计 **1,710,774 字节**。不带 θ 和带 θ 版每个会话工作区分别是 792,688、841,840 字节。

| 权重版本 | 删除 / 增加前向坐标 | 实际变动行 | 重新编码的源节点 | 新追加字节 | 压实后总字节 |
|---|---:|---:|---:|---:|---:|
| 交换 | 983 / 986 | 1693 | 1655 | 92770 | 1710794 |
| 改名 | 200 / 200 | 596 | 596 | 14612 | 1710774 |
| 删除 | 295 / 0 | 488 | 485 | 26106 | 1708430 |

每次比较增量压实权重和独立全量构建，检查无效重放、逆坐标改写及栈撤回。原图的 80,318 个主路径输入有 50,159 个多值终点，单步最多同时激活 218 个节点，扫描 1,568,061 条有向边，有 270,868 次去重或排除起点。全部图统计见 [OUTPUT.json](OUTPUT.json)。

## 核验边界

普通路径器已完成全量电影流、增量编辑及回滚核对。θ 版本已实际生成和运行。上述四节点证人的普通、重访、新见三个输出基数分别为 2、1、1，错误阈值控制得到 0。对长度 1 至 3 的 14 个二值历史，三个 Q24 系数的有限读出与原满模态 binary64 递推的最大差低于 6.58×10⁻⁸。该误差比较不包含自然语言解析。

在本次提交前，复验环境的回读服务中断。没有取得 θ 版完整电影流、全域小图、逐题局部保留复核及计时的可核验结果。本次仅报告已取回的主结果和上述小测试。不主张原生读出提速或 θ 改善了答案质量。

## 可复算步骤

依赖 Linux x86-64、Python 3.12、NumPy、系统链接器、旧 Cinema 与 v9 编译器及 θ 组件。公开来源固定在 [PUBLIC.json](../cinema/PUBLIC.json) 的 MetaQA 与 MetaQA-CF。输入复用以前的处理方式。程序读取实际原图、交换、改名、删除文件，并按 pin 逐件核对。数据根 F 及输出流 S 的生成过程见 [Cinema 复跑](../cinema/README_ZH.md)。如已持有与 PREDICTIONS.json 匹配的本地流，则无需重新下载。首次运行需要在本目录下创建临时构建目录，执行后自动清理。

~~~sh
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B program.py
python3 -I -B theta.py
python3 -B compiled.py "$DEPS" | cmp - BUILD.json
python3 -B compiled.py "$DEPS" timed | cmp - THETA_BUILD.json
python3 -I -B check.py "$DEPS" "$F" "$S" | cmp - OUTPUT.json
~~~

两份 HIA 源有独立记录 [BUILD.json](BUILD.json) 和 [THETA_BUILD.json](THETA_BUILD.json)。CPU 上的逻辑与时钟核验只针对声明的离散域和固定权重，未进行训练。
