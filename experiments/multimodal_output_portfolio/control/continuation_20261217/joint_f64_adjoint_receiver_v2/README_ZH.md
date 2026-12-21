# joint_f64_adjoint_receiver_v2

本包准备一次独立数据接收，尚未执行。ROOT 是唯一 staging、receiver、H 和 Git ref 调度者。入口是 `receive_joint_f64.py`；只使用标准库，不执行模型、codec、VJP/JVP、LP 或新候选。

## 具体已绑定原件

- 新科学作业：`1a2982e7dd8-d253-3311`。
- RESULT：Git `a24deef657af4a6a03943042fd3a7286a2b099b5`，6,798 B。
- manifest：Git `8be8bd86c4dab318c25c9b474fb03376e4c105e0`，5,008 B，列36个payload，共60,806,992 B。
- 实际科学 INPUT：Git `9528dd54ea10e7f5fbe47050c143f722967c63db`，34,848 B。
- 真实原生 exit.json：Git `338aa126f764756b2534ca396eddb1a7fda4e9a1`，502 B，原路径与nonce均在本包 INPUT。
- 旧完整失败接收：Git `32722d460ce411e578d3f9c0005643994b941749`；13项原F32失败保持不变。

新 RESULT 已报告全部有限菜单通过；本包只是把这些原字节固定为输入。自己的通过结果必须等 ROOT 唯一运行后产生。

## 运行闭包

新目录为 `/home/qian-qi/HeptaRuntimeTasks/ndu-joint-f64-adjoint-reception-v2`。仅需独占物化3份新文件，总119,448 B：入口源码、原科学 INPUT_TEMPLATE 的完整原字节副本、本接收器 INPUT.json。它们的路径、字节、SHA和Git针在 SOURCE_CLOSURE.json。其它105件科学输入、37件实际产物、原科学INPUT与exit.json保持原路径只读；不要修改旧目录，也不要制造缺失科学文件。

PROCESS.json 已列完整Python路径、argv和精确stdin文件。入口不接受 `-O`，要求传 `--input-sha256`，stdin必须是56750B INPUT原字节。工作20CPU/35wall，出版累计24CPU/43wall，CPU RLIMIT25/26，外层45wall，单CPU0/Nice15/512MiB真实cgroup，swap0。资源或原件不满足时保留失败，不重放科学。

105输入完整SHA读两遍；16个前向容器全部读取，58,365,696 B；新37件产物均核完整原件。8 ZIP本身已经超过旧小型Colab私有输入上限，本包不声称可以沿用8MiB云输入合同。

## 输出与解释

固定输出 RESULT.json + MANIFEST.json，每件最多1MiB，合计2MiB。正常接收要求外部receiver exit0和manifest完整，两者缺一不可。接收exit0可以对应完整科学不匹配；`scientific_functional_passed`和`accepted_complete`分开。

本包独立核480个保存F64→F32 RNE导出、72个策略偏置差投影，以及原216方向/960actor/24value门。未保存的其它完整梯度数组不能从SHA恢复；channel/alias摘要和节点反向记录不是重新执行VJP。通过有限功能检查不使79/96变为96/96，不产生thetaF，也不表示已训练全局NDU。

THEORY_ZH.md给出RNE边界、接收层次和失败状态解释；FIXED_MENU/WORK_BUDGET固定全部次数与资源；SOURCE_DELTA是旧接收器的完整正反文本差分。NATIVE_EXIT_SCHEMA_DELTA保留从初稿状态文件假定到实际502B原生exit.json的最小修正，未更改数学菜单。
