# 单事件精确代数核：有限控制待审协议 V1

状态 PREPARED_NOT_EXECUTED；本文件不是执行授权。旧模型、旧suite、ODE、root定位、数值微分、solver、checkpoint、云与H运行均0。

## 冻结与入口

SOURCE_FREEZE_V1.json绑定三份Python、数学说明、来源合同、本协议及状态。原预览tree4bedb4088225ea5f1c72a380a1cb32b685aeba05保留。两个核不变；checker只按Root要求补完整返回/拒绝trace与stdout cap，不改案例。

入口check_literal_controls.py:main。Root可用已有local exec+timeout；若用Python -I，须在明确可信启动片段中先把冻结绝对目录插入sys.path，再runpy.run_path该脚本。不能假设-I仍保留脚本目录。无需新增wrapper。

建议单核、CPU soft10/hard15s、wall20s、AS256MiB、stdout262144B；实际argv/runtime/source前后核/成本与收尾由Root准入绑定，本交付不派发。

## 计划而非已通过

18组=10正+8预期ValueError拒绝；20 API尝试、12返回、8拒绝。细分：event成功8/拒绝8，geometry1、列选择1、连续密度1、总梯度1。174 check是源码手计，待实际核实。

returned_records保留12项完整kernel.json_ready返回与work trace；rejection_records保留8项拒绝trace。意外异常另记last_failed_api_trace。超过262144B时只输出有限failed摘要、numerical_records_retained=false并非零退出。

整进程CPU/wall/RSS/source前后另计，不从有理操作数推估。失败保留，不自动重试，不重跑旧suite。

## 范围

合成4态输入不是原_flow观测。通过不证明真实事件存在、金融domain、root位置、稳定拓扑、ODE误差或任务保持。新旧fp同为4×16但坐标不同；未来调用方必须绑定来源，禁止重复remap。近似root不能把guard_value强填0。

没有Brownian路径导数、HIA/native、分布式速度或原金融default新机制声明。
