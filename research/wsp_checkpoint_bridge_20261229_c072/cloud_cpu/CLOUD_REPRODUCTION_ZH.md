# Colab CPU 跨环境复验

本次通过HeptaRuntime完成一次有界Colab CPU任务，使用同一冻结request依次plan、execute、inspect、collect。四阶段均退出0，task所属runtime/kernel各提交一次并已释放；释放时间为2026-12-29 21:06:53 America/New_York。没有重放execute、轮换账号或另建任务绕过失败。

任务只含公开源码、官方MIT权重与合成夹具，不含行情或实际checkpoint，也没有训练、GPU调用或付费LLM调用。

## 冻结源与执行环境

task为69,917字节，SHA-256为 `d93e9a2b36fa0908ccaf011f2e10b3d1ff8ac29d65eda4b4ba545bad0f3eee9f`。内嵌archive为48,581字节，包含18份源码/许可/权重清单项，SHA为 `7bd95df091036751ade7b791c8e671d60148994e2332737a1e3e1e4c69da80d5`。取回的SOURCE_MANIFEST与build_receipt逐项相同，运行前后sources_unchanged=true。

云端Python为3.13.18、NumPy为2.4.6；原本地NumPy为2.3.5。实际runtime规格为accelerator=NONE、STANDARD、DEFAULT。线程限制为1，总期限600秒、各子进程180秒；实测任务主体wall为25.4057秒。

两个自写wrapper只删除了无用的future annotations导入。独立读取旧发布commit `dde2adcfe7499483dbd24410c08ef2545458af05` 后，确认去掉该导入的旧AST与当前AST完全一致。官方vendor字节不变；旧本地结果/source SHA与新云结果分开保存。

## 实际结果

| 子任务 | 覆盖与结果 | wall/秒 |
|---|---|---:|
| 准入资格 | 32个合成控制全部通过，exit0 | 0.0658 |
| 官方WSP原语 | 32个线性案例＋24个steering案例完成，exit0 | 0.2366 |
| LoopedWSP程序重放 | 38个案例的规定正控/负控结果相符，exit0 | 25.0943 |

LoopedWSP公开作者权重的maze为9/9、Hanoi为10/10；共享block置零负控分别为1/9和0/10。maze负控的单个成功是起终点相邻的简单题，原样保留。

**原语56个案例“完成”不是56项保留条件都成立。** 这些案例也复现了官方低特征值近似投影在满秩背景上的漂移。它们的局限仍成立，不能把completed计数写成模型能力全部通过。

## 云地逐字段对比

执行前PLAN_RECEIPT声明原语浮点容差：绝对1e−6＋相对1e−4×原本地值绝对值。比较代码与回执为 `compare_results.py` 和 `NUMERICAL_COMPARISON.public.json`。

| 对象 | 实际比较 | 结果 |
|---|---|---|
| 准入32项 | 64个case名称/布尔叶字段 | 完全相同 |
| 原语56项 | 264个浮点字段、256个精确字段 | 最大浮点绝对差5.2557e−9，无超容差项；精确字段相同 |
| LoopedWSP38项 | 输入、输出、oracle、seed等10,962个精确叶字段 | 除排除的wall时间外完全相同 |

排除的是每case耗时以及顶层环境、时间、wrapper身份元数据。这里重复使用相同夹具和seed，不增加独立样本数；跨主机时间差也不是方法加速证据。公开作者权重的重放不是重新让GPT生成权重程序。

## 回收与证据

`LIFECYCLE.public.json`记录四个稳定操作key、原始job身份、终态、artifact摘要和owned runtime释放。账号、endpoint、kernel/session等敏感运行信息未写入Git。14份原始生命周期回执保存在仓库外私有工作目录；公开文件仅保留长度与SHA承诺。

| 取回文件 | 字节 | SHA-256 |
|---|---:|---|
| `colab/wsp_cloud_cpu_report.json` | 10,516 | `5b5186c11b0e296a6742feec02adb2043c4f75c2820868f51a1519d2860ea9f9` |
| `colab/wsp_cloud_cpu_evidence.zip` | 19,593 | `86b62406a68582386b2e7ac6aab118a96684d65650f6b350fcdb0a877a750aa7` |

两个artifact及stdout/stderr均完整取回并对比本地SHA，ZIP中的report与单独report逐字一致。子任务结果、完整stdout/stderr和SOURCE_MANIFEST位于 `colab/evidence/`。

本次新增证据是冻结公开任务在第二环境真实执行、数值与输出可复现、产物完整收回且专属runtime释放。它不新增行情，不证明实际HeptaTrader checkpoint、泛化、ACT/NDU或收益改善，也不替代候选完整原生前向和生产calibration评估。
