# 历史反馈能找出稳定伙伴，遇到突变会完全失效

**稳定伙伴关系下，保留 672 个有向许可就保持了全部 2,557 次可正确路由的异库改写。** 同一方法在第 5 批突变后，连续四批都没有找到新伙伴。预先选择少数端的限制见[精确容量和按批寻址](budget/README.md)。

[预案](PLAN.md) · [登记](train.py) · [清单](sealed.json) · [选择器](policy.py) · [测量](measure.py) · [前向](run.py) · [结果](results.json) · [两次](time.json)[计时](time_repeat.json) · [逐项核对](test_results.py)

## 时间顺序和计量

在 [9286c867](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9286c86748d5f686c555c6539310920284eff197) 固定程序，此后[抽种](seed.txt)。按规范化主体排除原测试表全部 2,191 项中的 2,170 种不同写法。保留原有模板和关系映射，训练表 19,728 项有 15,472 项合格，共 14,761 个不同主体。一次取 3,072 个，涉及 34 类关系、394 个目标词。先[发布登记清单](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f80be57140a3b6a4fd16543636ee181697843da0)，再读取改写和邻近文本。未使用旧面板的主体，可重用已知模板，且 Pythia 的预训练接触情况未知。

每批 48 个库各有 8 个新登记。前一批的登记全部清除。每条记录有两种改写，分别交给本端和模拟异端，另有十个来自本端的邻近问题。对相同文本、冻结 Pythia-14m 和完全相同的批次，复用未改写分布和激活时的[投影](../ceil/README.md)。没有库冲突，5,953 个可激活结果均有实际投影。全部 36,864 项含 26,972 种不同原文，和旧测试表的改写、登记及近邻逐字比较，两类改写均无重合，12,260 条近邻出现过。改写是虚构目标，本实验不证明事实真伪。无模型主干训练。

### 固定门槛下的第 2 到 8 批

共 2,688 条异端请求、2,688 条本地改写和 26,880 条近邻。全开仍漏掉 131 个异端请求。因此衡量稀疏方法的目标是保住**全开可得**的正确激活。此处正确激活数恰等于相应目标的首选命中数。所有方法均保留 2,573 次本地正确激活。

| 选择方法 | 伙伴稳定 | 中途突变 | 伙伴分散 |
| --- | ---: | ---: | ---: |
| 只用本地 | 0 | 0 | 0 |
| 全开 | 2,557 | 2,557 | 2,557 |
| 随机两端 | 151 | 98 | 114 |
| 将历史选择循环错位 | 25 | 97 | 103 |
| 累计正分最高两端 | 2,557 | 1,095 | 115 |
| 仅看前一批再探索一端 | 2,557 | 2,184 | 994 |
| 知道本批最常见的两端 | 2,557 | 2,557 | 826 |

只对实际激活的外端返回一个正确位。首批全开，支出 2,256 个方向，正确 355 次。稳定日程中，主方法的后续方向数是全开的 4.26%。若连首次全开也计入，则为 2,928/18,048，约 16.22%，不能再宣称整个冷启动阶段合计节约 90%。在主窗口中全开会改变 97 个邻近问题的首选。稳定伙伴下累计正分法改变 6 个，最坏调用者的平均 KL 从 .003372 降到 .001201。两者均通过逐成员保护门槛。

突变后的问题在于观测。旧边不再收到正例，但旧的净成功数依然大于零，未选边没有机会收到正例。新鲜度和额外探索可恢复大部分命中，但需要 3,073 个方向，超过 1,579 的预算。分散日程中主方法只比随机多一次命中。两种方法均未通过跨日程门槛。48 个编号和需求由模拟器产生，结果说明这条学习规则能恢复预置结构，不能据此断定用户增多会自发形成神经组织。

## 复算

从研究目录运行。复用[既有本地数据](../scope/README.md)、锁定模型和依赖，FACT 含两张原始表和先前生成的 registry.json。ARROW 解释器需安装 PyArrow。MODEL 是 Pythia 的五文件目录。需要具有原始模型回执对象的 Git 检出。首次与复算 CPU 时间 500.23、551.67 秒，含输入核验、模型重建、全部策略和统计。两次非计时结果逐字相同。

~~~sh
export PYARROW_PYTHON="$ARROW" TRANSFORMERS_OFFLINE=1 HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
tmp=$(mktemp -d)
"$TORCH" -B -m neuron_write.partners.train "$FACT" "$MODEL" . "$tmp/register"
cmp "$tmp/register/sealed.json" neuron_write/partners/sealed.json
"$TORCH" -B -m neuron_write.partners.run "$FACT" "$MODEL" . "$tmp/replay"
cmp "$tmp/replay/results.json" neuron_write/partners/results.json
python -B -m unittest discover -s neuron_write/partners -t .
~~~
