# R349 V2：有限外部校准实验的执行冻结

V2 修复了 owner 已登记首错以后，摘要写入或清理记录再失败时可能丢失首错身份的问题。四个运行文件改变；11 个运行模块及全部 5 个父 Python 源保持原字，科学方案、训练与校准随机流、critic/policy 冻结顺序、C8/C9/C10 和阈值均保留。

一次标准库故障回归的 10 个 case 全通过。真实 sampler、Work、Calibrator、inverse、reference、模型和子进程调用均为 0；mock_stage 为 5 次。故障路径源和结果全文保存于 COMPLETE_ORIGINAL.json。该有限回归支持首错、摘要和独立关闭的指定行为。

## 已绑定的正常 Colab 请求

- request_id：ndu-external-calibration-r349-282018-v2。
- provider/account：colab/sunfo；重新 readiness 和 plan 的检查通过。
- profile：private-ml-cpu600-as16g-art96m-v1。父合同 CPU 550/560 秒、单核、AS 16 GiB、wall 600 秒；实验内部进一步限制 AS 1 GiB、科学 480 秒和单 Work 2,000,000 显式操作。
- 计划摘要：76fd67e160df695fa8e950a6fad1d8864af4f3c4c1f4245ab6e78b4703fc252a。
- 已启动正常 execute 控制器 H 作业：rog/1a2c3f4cc0a-49c7-1ac2c。发布此冻结时，科学结果及完整产物仍待读取。

第一次 plan 由于 Root 显式传入运行时保留的 attestation 文件名，在任何计划持久化或科学调用之前被拒绝。核对已安装 hepta_compute_adoption.py 后，提交参数仅保留 --artifact R349_EVIDENCE.tar.gz；两个 attestation 文件由正常 planner 自动补齐，且已在接受的 plan 中逐项核对。原拒绝记录保留，运行时验证器未更改。

Root 自身曾以 JSON 对象键顺序作数组字符串比较，造成一次私有输入身份检查假阴性；随后改为严格字段集合与值比较，计划与输入没有变化。两次本地检查结果均保留。

## 科学范围

固定两 seed、6 个公共非终止状态、3 个动作与 STOP、n=64/4096，先冻全部 critic，再冻全部策略，再开完整真律参考。输入是合成的相关联合分数组件。阶段费用为事前固定的合成效用费用，实际采样和采用成本尚未校准，adoption=false。

完整 source-only 52 成员包及 16 个部署文件保存于 COMPLETE_ORIGINAL.json；ROOT_DISPATCH_BINDING.json 记录本次真实路径、身份和 H 作业。FAILURE_REVIEW_ZH.md 和 PROTOCOL.json 可独立阅读。
