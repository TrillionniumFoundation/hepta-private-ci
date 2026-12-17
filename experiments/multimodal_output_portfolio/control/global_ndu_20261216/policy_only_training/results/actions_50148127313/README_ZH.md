# 首轮真实 policy-only teacher：原 job 结果

## 实际发现

原 run [50148127313](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50148127313)、job154638181071、attempt1 在源提交75efa615069a17bffe373022acec822e7348e7e3成功完成。单轮实际为512条训练轨迹、一次更新、candidate与incumbent各1024条fresh配对轨迹、16次真实static STOP。安装、仓库fmt、一次训练评价、inventory与upload均由原job报告成功。

**这次更新的描述性均值略高于初始随机策略，但仍明显低于static STOP；没有被接受。** 原始负结果完整保留。

| 原job打印的量 | Incumbent | Candidate | Static STOP |
| --- | ---: | ---: | ---: |
| 平均外部quality | 0.7591493298882879 | 0.7597908184215111 | 0.7953921243924478 |
| 平均完整cost | 0.10687500000000001 | 0.10690429687500003 | 0.04 |
| 平均return | 0.6522743298882876 | 0.6528865215465108 | 0.7553921243924477 |
| 平均utility | 0.5209133912527438 | 0.5213081062490933 | 0.5866760644788783 |
| 描述性CE plug-in | 0.6479464659111015 | 0.6485678466360659 | 0.7553921243924477 |
| 实际policy calls | 2070 | 2100 | 0 |
| 实际refinement/reset calls | 1628 | 1652 | 0 |

Candidate相对incumbent的原utility均差为+0.0003947149963494965，相对static为−0.06536795822978506。原两项Hoeffding半径均为0.08322631697966373；不含数值误差的下界分别−0.08283160198331424和−0.1485942752094488，数值误差字段null、accepted=false。

这些是原日志中的描述统计和原比较字段。不能把这一轮解释成已证明总体改进，更不能解释成自然多模态质量提升或全部85维策略无效。解析lambda500候选仍独立于本次SGD候选，需自己的固定价值计算。

## 原件身份与当前复核边界

原ZIP为950629B，SHA256为4364a898bd901874fcf77c94ce4043328ed8a84369b6cd4bfcc8ea497faf7059，artifact17166970556，名称ndu-policy-only-teacher-50148127313-1。原upload报告108个文件；截至本次日志归档，ZIP字节和内部资源回执尚未取回。不能把外层约11秒的日志间隔当作已读取的child CPU或RSS。

本目录保存完整645行job日志、原artifact API清单，以及从唯一ORIGINAL_ROUND_RESULT_SUMMARY段移除时间戳得到的JSON。后者明确命名logged_round_summary.json，不冒充原ZIP内部的result.json。源、梯度、参数及2576条轨迹仍需原ZIP和已经冻结的posthoc读取器逐项重建。

root于21:41 UTC首次读取结果数值。Bernstein联合辅助族的盲稿7182b941在这次读取前已经形成，但原评价实际上已于21:34结束，因此不能称作运行前预注册。该辅助族不会更改本轮模型、原接受条件或试验结果。原静态基线半径辅助模块及其精确算术工程验证有各自更早的冻结来源。

## 下一实际工作

取回同一原ZIP，核108-member实际清单、全部冻结源码、原resource receipt、saved theta/gradient、配对顺序和回报字；执行一次原件后验读取，不再训练或补采样。同时继续固定lambda500的理想区间价值计算，判断当前表示类是否存在优于static的控制，并据此区分优化问题和表示问题。
