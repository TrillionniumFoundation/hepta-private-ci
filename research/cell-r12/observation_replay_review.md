# R12 统一观察可见性原型：独立审阅

审阅日期：2026-12-13（America/New_York）。本报告在完整 64 流 × 256 目标的云端实验启动前形成。审阅者未运行该完整实验，未重跑 R10/R11 历史面板，也未修改被审阅源码。

## 结论

**当前冻结实现适合启动完整云端验证。代码审查和补充小范围检查没有发现阻断性的时间因果、事件顺序或学习分数缺陷。** 这是一项运行前审阅，不能替代完整结果收集，更不能据此宣布生产 P03/P05、七类闭环或 RSI 通过。

被审阅文件为同级 `observation_replay/` 中的 `PROTOCOL.md`、`experiment.py`、`checks.py`、`run.py`、`pack.py` 和 `FREEZE.sha256`；同时阅读所复用的 `delayed_learning/owner.py`、`native.py`。执行源码身份如下：

| 文件 | SHA-256 |
|---|---|
| `experiment.py` | `026a271e137048b1510ac49e86ea7ae4b0bf11c979846c778fdc680dd4b2f689` |
| `checks.py` | `dc186ac6db48b18cea8dcf525e8701309de8857890758df2304e001d6643079f` |
| `run.py` | `d0b61af2e570a2c004eed07bdac2587687e23dea6546a5dd087e3032b79993b0` |
| `pack.py` | `17de3c0010269c9993087419b39e6cd404f6b58dadb05154c3287b8fcb264c0e` |
| `../delayed_learning/owner.py` | `b9bd4c8a41ad70e53d214142fbecdeb1e56556121cf3f7be4cb404de4069087e` |
| `../delayed_learning/native.py` | `eb05be002aaf08fdafae37d56dbf63e0f7d135a77641eed8da59564eb01a4139` |

协议最初审阅摘要为 `52cb86893f4b77258361627a8e1a03de756773e49b510707153052efc9f85d65`。后续只澄清混合模式名义信用时间的描述，冻结摘要变为 `d19ba91a598283751c6c49e36d9b8dd4f37274cd83a4fc400e8fce83d9528b19`；上述执行源码摘要不变。最终云回执仍须记录实际提交的完整源码包身份。

## 信息前缀与事件顺序

1. 除初始锚点外，原值 `i` 的到达时刻不早于 `i+1`。预测在时刻 `i` 发出，因此目标原值不会成为自身预测的特征。
2. 标签 `i` 的实际可见时间是名义信用时间、原值 `i-1` 到达时间、原值 `i` 到达时间三者的最大值；任一必要来源永久缺失，标签也永久缺失。不能仅通过派生标签重新获得缺失的原值方向。
3. 队列键为 `(arrival, kind, index)`，raw 的 kind 为 0、label 为 1；同一时刻全部 raw 先于 label，随后才 issue 当前动作。标签对应事件此前已经 issue，owner 时钟不倒退。
4. 特征只读取已交付的原值，记录原始索引、到达时刻与数值。最近观测按原始索引选取；lag-8 严格读取 `tick-9` 与 `tick-8`，不以第八个可用观测替代缺失索引。
5. 干预改变单个原始测量值后重新运行全部下游特征、预测与标签；其最早可见时刻之前的完整决策记录必须相同。缺失原值还阻断本点与下一点的两个派生标签，所以其干预不能改变任何动作。
6. `observation_now` 中，原始观测到达后可以早于显式信用恢复方向。这一臂测量信用延迟，不主张结果信息完全不可知。三个实验臂在协议中保留了这一差别。

上述规则在 `availability`、`flush`、`features` 与 `issue` 的实际调用顺序中一致。`run.py` 使用显式 `if not __debug__` 拒绝 `-O`，因此不依赖一个会被优化模式移除的入口断言。

## 独立小范围核验

补充检查使用 **6 条合成流 × 96 个目标 × 3 种模式**，仅执行标量后端。没有调用 HIA 重编，也没有执行 64 × 256 完整实验。

对每个时刻 t，根据已记录预测和实际到达标签独立重算：

\[
S_k(t)=\sum_{i:\,a_i\le t}\mathbf{1}[v_{ik}=\mathbf{1}(x_i>x_{i-1})],
\]

其中 `a_i` 是完整来源闭合后的标签到达时间。再由这个独立分数向量计算稳定平局选择，而不是沿用 owner 内部增量更新。

| 核验项目 | 结果 |
|---|---:|
| 六维分数、稳定平局动作、可见原值集合与来源内容 | 1,728 个前缀全部通过 |
| 缺失原值同时阻断本点及下一点标签 | 53 项全部通过 |
| 每流最终分数与全部获准标签的直接求和一致 | 18 条模式轨迹全部通过 |

这是审阅阶段的补充正确性检查，不是新增真实任务、预注册性能评估或统计泛化证据。它使用实现给出的到达表，但分数期望不调用 owner 的更新或重建函数。

在已经具备同级源码的仓库根目录，可复现此次检查：

```bash
python3 -B - <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, str(Path('research/cell-r12/observation_replay').resolve()))
from experiment import MODES, Scalar, availability, generate, replay
checks = 0
missing = 0
for series in range(6):
    values = generate(series, 96)
    for mode in MODES:
        obs, labels = availability(series, 96, mode)
        assert obs[0] == 0
        assert all(a is None or a >= i+1 for i, a in obs.items() if i)
        result, rows = replay(values, series, mode, Scalar())
        for row in rows:
            tick = row['tick']
            visible = {i for i, a in obs.items() if a is not None and a <= tick}
            assert row['frontier'] == max(visible)
            assert row['observed_count'] == len(visible)
            assert all(i in visible and at == obs[i] and v == values[i]
                       for i, at, v in row['sources'])
            received = [i for i, a in labels.items() if a is not None and a <= tick]
            assert all(i < tick and i in visible and i-1 in visible for i in received)
            truth = {i: int(values[i] > values[i-1]) for i in received}
            expected = [sum(rows[i-1]['votes'][k] == truth[i] for i in received)
                        for k in range(6)]
            assert row['scores'] == expected
            selected = min(range(6), key=lambda k: (-expected[k], k))
            assert row['action'] == row['votes'][selected]
            checks += 1
        for i in range(1, 96):
            if obs[i] is None:
                assert labels[i] is None and labels[i+1] is None
                missing += 1
        expected_final = [sum(rows[i-1]['votes'][k] == int(values[i] > values[i-1])
                              for i, a in labels.items() if a is not None)
                          for k in range(6)]
        assert result['final_scores'] == expected_final
print({'prefix_checks': checks, 'missing_source_checks': missing, 'result': 'passed'})
PY
```

## 后端比较、冻结与云端收集边界

- `qualify` 的 2 流 × 48 点 × 3 模式共 6 条轨迹直接比较完整返回对象，包括全部决策行。完整运行比较全部动作、每流覆盖完整决策行的规范摘要、最终分数和统计；并不是逐行保存两套明文后再直接比对。
- 两个后端共享调度器和 owner。相等只约束后端数值行为，不单独证明共享信息流正确；来源干预、时序断言与本报告的独立直接求和提供了不同检查。
- native 路径写入逐决策 gzip 日志，scalar 路径不写，测量记录已保留 `includes_log_write`。两者耗时不能作为公平的后端速度比较，也不能据此宣称 HIA 提速。
- gzip 容器可能包含随运行变化的时间戳。复现应核对解压后的规范记录或 `decisions_sha256`，不要求跨运行 gzip 字节摘要相同。
- 源码运行前后均检查 `FREEZE.sha256`。打包器另打印完整 launcher SHA；云端控制器应将该 SHA、实际提供方请求、冻结输入、退出码、结果及产物摘要一并保存。`run.py` 的源码表本身不包含 launcher SHA。
- 外部 300 秒超时是执行上限，不是通过条件；必须收集成功退出及实际结果，再核对运行规模和源码身份。本报告形成时这些完整云端结果尚不存在。

## 仍不能据此关闭的目标

合成生成器及六个固定规则用于检查观察与反馈时间的一致性，既没有学习基础模型，也没有真实多模态或工具任务。原始测量干预固定其他测量，不是重新模拟潜在动力学。当前 owner 是可信来源下的研究所有者，不能代替生产身份认证、Cell→策略→实际效果→反馈的纵向接入、跨机恢复、候选选择采用与任务保留。

完整实验即使全部通过，也只增加有限合成系统的信息流和数值一致性证据；P03/P05 的生产验收，以及 P13/P14 的 RSI 与范式优势仍须分别证明。
