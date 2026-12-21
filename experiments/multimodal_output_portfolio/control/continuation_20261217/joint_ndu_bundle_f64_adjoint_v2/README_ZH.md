# joint F32 前向 / F64 伴随 v2

本包给出实际可执行的数值实现和完整固定功能合同，尚未由作者执行。ROOT 需要按 PROCESS_TEMPLATE.json 选择一个当前合法单 CPU、把 INPUT_TEMPLATE.json 的两个明确字段变成具体值并固定其 SHA；除此之外不改源、菜单、原门或数据。

主要实现是 primal32_adjoint64.py。它对原 F32 前向值提供声明的一阶 F64 reverse operators，并以同一 16 块、827123 坐标的 F64 shadow leaves 接收真实 torch.autograd.grad。joint_ndu_bundle.py 继续构造完整四输出、两个 mass 通道和共同参数链。独立 saved_forward_tangent.py 原字不变，不能被 native reverse 调用来替代其结果。

原 216 个方向、960 个 raw-actor 坐标、24 个原值检查及 abs=2^-32 / rel=2^-10 全保留；增加的只有清楚计费的 native F64 policy 系数、少量梯度诊断、以及16个完整前向容器与原运行 SHA 的比较。原 F32 作业的13失败仍为失败。即使新 F64 方案通过，也只说明新的固定连续 lift 功能验证通过。

运行入口：

```text
<固定模型venv>/bin/python -B <新task>/source/run_joint_functional.py \
  --input <新task>/INPUT.json --input-sha256 <ROOT具体INPUT的完整SHA256>
```

这里的路径由具体 INPUT 绑定；不用 shell 执行拼接输入，也不在源中启动子进程。全部105源/数据针共19,484,358 B，11份源237,678 B；八个ZIP本身8,829,309 B，不能套旧8MiB私有云输入合同。新 namespace 是 ndu-actual-joint-f64-adjoint-functional-v2。原旧 task 和所有原件不动。

预算保持 work180CPU/240wall、出版总188CPU/250wall、单CPU、nice15、真实1GiB cgroup、swap0；所有计时含冷导入，超限保留正常失败前缀而不自动延长。完整前向产物58,365,696 B，单文件4MiB，总报告72MiB，另一次完整读取原字比较以及最终封存都计费。

三种正常可辨的出口：完整通过 exit0；完整功能不符 exit1，保留全部数值/字节不符；异常/限额 exit1，保留实际已存在的前缀。模板不是运行凭证，不填写新分数、通过项或梯度。原 half 仍79/96，θF=null，无训练臂、更新或新候选。
