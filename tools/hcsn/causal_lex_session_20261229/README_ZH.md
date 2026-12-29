# 私有后缀编辑的恢复、撤回与独立核验

[session.py](session.py) 将一个指定档位的先验、支持清单和稀疏权重绑定到当前版本。撤回后只从仍保留的支持重新计算，旧权重无需存在。查询只更新临时副本。只使用自拟的合成数据测试，没有导入任何用户历史、授权或偏好。没有对模型或原运行时执行替换。

## 生命周期

1. 创建时为每份支持指定唯一递增整数编号，记录字节数和 SHA-256。每份至少包含一次转移，每份单独开始，跨文件不拼接后缀，全部已提交支持最多 4,096 个转移。用原有 Head.support 和 Head.pack 写出稀疏头。
2. 当前清单 latest.json 包含版本号、已使用的最大编号、全部有效支持的有序摘要、权重长度与摘要、转移总数、模型档位、表摘要、物理键和读出身份、增益、相关程序摘要。返回清单的 SHA-256 作为外部 pin。调用方需要在权重目录之外独立保留最新 pin，控制目录也应独立保存。相同权重来自不同支持清单时，pin 不同。
3. 每次恢复或预测先锁定控制目录，检查外部 pin 与当前清单相同，再检查模型与程序身份。随后用原表加载器检查先验，最后只按当前版本编号和 pin 打开唯一对应权重，调用 Head.unpack 并核对转移总数。清单过期、档位变化、当前表损坏或加载失败都会中止。不搜索旧头、不回退、不让长期对象缓存旧头。恢复不需要原始支持文件。
4. 追加和撤回先核对修改前的 pin 和支持编号。追加的编号须高于已使用最大编号。撤回只收保留项的文件或字节串，不接收被撤项的内容。所有保留项必须与原登记长度和摘要一致。两种操作均从空头重建，不读取现存的任何头。撤回全部时产生空头。留存的内容若只存在旧头中，无法通过这个接口恢复，操作应中止。
5. 更新持独占锁，先写新版本再原子切换当前清单，完成后删除旧版本文件。共享锁覆盖读取至计算结束，避免在一项计算中混用不同版本。切换前失败时原版本仍有效。若已完成切换但后续同步或清理失败，异常会给出新 pin，须单独检查耐久性与清理。操作之间没有全盘事务保证。已有离线副本、备份、缓存、导出的概率或文本不会随当前版本的撤回自动消失。

每次调用都依赖独立保管的最新摘要和可信控制记录。两者连同数据一起回滚时，单机无法证明曾有更新版本。程序验证当前路径的实际内容时，必须先读出该文件才能校验其摘要，若内容被外部替换会拒绝使用。这里的“先拒绝”专指旧 pin、旧编号、错误档位或程序身份在读取权重文件前遭到拒绝。参与者需共同遵守本地 Linux 文件锁。摘要不能代替访问控制、加密或外部单调版本服务。原始支持、稀疏头中的后缀、清单中的内容指纹、pin 和查询结果都应作为私有数据处理。

## 调用

在本目录运行，Python 3.12、NumPy 2.3.5、SciPy 1.17.0。原生核需要 Linux x86-64、GNU ld 及[既有 HIA 编译器](https://github.com/TrillionniumFoundation/Hepta/tree/11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc)。TABLES 指向按 [vocabulary.py](../causal_lexical_20261229/vocabulary.py) 构造的先验表。模型表、私有权重目录和可信控制目录相互分离，每对目录只服务一个会话。使用专用的新目录。每次编辑都返回新 pin。下面是完全合成、进程结束即清理的调用例。

~~~python
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from session import Store, exact

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    s = Store(root / "weights", root / "control", os.environ["TABLES"], "0.1B")
    first = (1, b"blue gauge 15")
    second = (2, b"test gauge 17")
    p1 = s.create([first])
    p2 = s.append(p1, [first], [second])
    p3 = s.withdraw(p2, [1], [second])
    print(s.restore(p3))
    nums, den = s.distribution(p3, b"test gauge ", exact.Kernel())
    assert sum(nums) == den
    print(s.evaluate(p3, b"test gauge 19"))
~~~

命令行形式为 python -B session.py TABLES SIZE STORAGE CONTROL 后接以下命令之一。将大写占位符替换为实际参数。只在私有本地环境操作，避免将摘要留在公开的命令历史中。

| 操作 | 参数 |
|---|---|
| 创建 | create --support ID FILE |
| 追加 | append PIN --support RETAINED_ID FILE --new NEXT_ID FILE |
| 撤回 | withdraw PIN --remove REMOVED_ID --support RETAINED_ID FILE |
| 离线核对 | restore PIN |
| 临时评分 | query PIN FILE --hia |

各项支持可按编号重复传入。保留集合为空时省略 --support。撤回多项可重复 --remove。查询结束后没有隐式提交。恢复的方法是按当前 pin 重新装载通过验证的当前版本，无法将失效 pin 重新激活。

## 推理复核与边界

[独立程序](review.py)复核 [predict.py](../causal_lex_precision_20261229/predict.py) 和 [confirm_exact.py](../causal_lex_precision_20261229/confirm_exact.py)。[数值记录](review.json)仅为合成一致性测试。

- 对每个字节，用已有上下文先冻结候选，再看真值并写入历史。稀疏展开的每层把已有缩放和修正同乘增益，按字节加上该层目标计数乘旧分母，分母乘增益与总数之和。它与整数更新完全相符。三档各测 173 次预测，每次重新枚举支持和查询前缀，用 Fraction 核对目标概率，并逐类交叉相乘核对整行分布。另按相同整数区间独立采样 12 步，输出和终态一致。超出命令行边界的长度在反馈前被拒绝。
- predict.context 省略零计数层。较早的 exact.forecast 在空层同时把分子、分母乘以增益。两条路径表示相同有理概率，原始整数对可能不同。同一随机种子在不同分母范围的 randrange 上可能产生不同轨迹。会话采用 predict 的省略约定。修订后的目标损失已使用 exact.nll，避免直接除法在接近 1 时先舍入为 1。
- 固定形状复核用了 21 个各自不同的自拟字节窗口，每个重复 48 次以符合 slots 数组形状。仅在测试进程中替换归档根目录、位置和清单，不读取真实书籍或真实作者的结果。浮点对照从同一张 Q48 表开始，使用原有计数函数。共核对 967,680 次原生目标计算和 2,016 次进程内权重往返，最大平均损失差小于 1.39×10⁻¹⁶。7 项异常归档涵盖组别、形状、分块、尺寸顺序、方法顺序、记录编号及数组摘要，均被拒绝。重复窗口只验证控制流和数组维度，没有独立样本含义。确认脚本报告阈值失败数，调用方仍须检查该值。
- 直接的 Head.unpack(wire,sha(wire)) 只检验进程内序列化往返。会话接口把期望摘要取自外部 pin 事先绑定的当前清单。[五项测试](test_session.py)涵盖独立进程恢复、缺失旧头与已撤支持时重建、旧路径残留但不打开、同权重异清单、错档、错表、摘要失配、超预算、清单切换前中断与查询后状态隔离。撤回后的 256 类分布与从头只用保留样本计算的结果完全相同。

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH="$HEPTA"
export TABLES
sha256sum -c RESULTS.sha256
python -B -m unittest -v
python -B review.py "$TABLES"
~~~
