# 完整 HCSN 状态适配：首次本地资格结果

本片直接执行冻结QVI与原联合目标terminal/pullback，并保持57项原依赖检查。输入、参数、条件目标律和观测核是明确合成fixture；没有自然媒体、codec、训练actor或真实posterior学习。检查generation 1 continuation的完整可微接线，不是从初态开始的完整两层递归root；(0.7,-0.3)是线性微分探针。

| 检查 | 结果 |
| --- | ---: |
| 两步长差分 | 48 |
| 最大scaled error | 1.472220738505342e-11 |
| 冻结阈值 | 2e-07 |
| 漏链负对照 | 5 |
| 非法输入拒绝 | 29 |
| 交换/端点配置 | 5 |
| parent质量误差 | 5.551115123125783e-16 |
| wall秒 | 4.634286957999848 |

差分覆盖body、初态adapter、encoder、driver、head、合成可见核与可见输入；额外body方向区分初始几何、gain和Cell coupling。负对照保持forward不变，由独立差分检测删链错误。

| 删除链 | 梯度差范数 |
| --- | ---: |
| `omit_preference` | 0.00097982345233946894 |
| `omit_probability` | 3.5627927801513242e-06 |
| `omit_child_carry` | 0.00096681025324105261 |
| `omit_initial_deposition` | 1.3698052246274838e-05 |
| `omit_law_input` | 0.0001086853736147571 |

## 实际调用

下列由只读call profiling观察，包含全部差分、负对照与接口检查，不能当作一次推理的成本。没有替换或包裹原函数。

| 函数/计数 | 实际次数 |
| --- | ---: |
| `qvi.initial_state` | 113 |
| `qvi.rollout` | 336 |
| `qvi.step` | 5376 |
| `qvi.step_examples` | 10752 |
| `original_law_map.bind` | 122 |
| `original_joint_terminal.terminal` | 224 |
| `original_joint_terminal.pullback` | 24 |
| `original_law_map.pullback` | 10 |
| `qvi.pullback` | 18 |
| `qvi.reverse_tick_examples` | 576 |
| `qvi.initial_pullback` | 6 |

112个forward probe各执行父段和两child，每段16ticks、batch2；另一次初态用于接口检查。两child同属action A的原±DELTA。父段是合法合成状态构造，不声称原21-node actor选择路径。

当前17单位edge fee在driver外；child自身3单位Emit费已入continuation。将child fee错误移到parent外产生值差 0.00015560184336033123。端点保留None缺失child与None概率VJP；精确稀有尾部和标签交换通过，原输入state保持。

完整执行manifest SHA256：`57dce30f75764f6bfd7784260431de1e20f199db8b8d329c802af5952bdc86cd`。QVI源码SHA40bb9a0d...、weighted SHA12ac94ca...与全部原源保持；详细完整SHA见manifest。Python 3.12.16、NumPy 2.3.5。未安装新依赖；原closure导入Pillow但未执行codec。

执行入口：`python verify_hcsn_weighted_adapter.py`。完整方向数值、错误拒绝和调用记录见 `QUALIFICATION.json`；接线与未完成部分见 `INTEGRATION_ZH.md`。本地结果不冒充Colab或旧protocol重新资格。
