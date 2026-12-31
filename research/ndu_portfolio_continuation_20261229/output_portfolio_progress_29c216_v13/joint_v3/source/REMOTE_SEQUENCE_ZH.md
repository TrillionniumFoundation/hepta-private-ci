# 固定 qiqian 官方路由与本地备用

远端 task 根：/home/qian-qi/HeptaRuntimeTasks/ndu-q4-joint-policy-parameter-29c21622-v3。安装器是独立纯元数据程序，只创建新 source_package 和原 CARRIER_SOURCE.zip，解析 AST 但不 import 数学。本包不调用 H、云 API 或任何候选。

1. root 审全文源/差分/资源后，用 delivery 的 SOURCE_INSTALL.normal.template.json 和完整 packet 安装。源、原数学ZIP、三个输入、安装原回执必须全文读回。
2. root 将 ROOT_PLAN.template.json 的四 flags/approved 显式置 true，填写本包真实 MF/whole ZIP pin/entry pin，其余固定字段不变。实际 root 方案写 review_staging/ROOT_PLAN.json，owner 不自签。
3. 按 PREPARE.normal.template.json 调 PREPARE_INPUTS.py --review-sha256 ACTUAL --source-manifest-sha256 FINAL --source-zip-sha256 FINAL --account qiqian。它创建 prepared_inputs（create-only），保全当前源码/原review，只生成私有manifest和五normal。
4. 正式 plan 命令是 hepta-compute plan --request-id TASK --source SOURCE/COLAB_ENTRY.py --provider colab --account qiqian --accelerator cpu --timeout 600 --colab-resource-profile private-ml-cpu600-as16g-art96m-v1 --colab-private-inputs-cpu600-v1 --private-input-manifest MANIFEST，逐项声明24片、manifest、STATE。平台补两个attestation。execute/inspect/collect使用同一 TASK；unknown不换key重跑。
5. 收全28产物与原router/full stdout/stderr后，执行 READ_COLLECTED.py；它不调producer或数值函数，完整重组/解压/串联原件，并要求 owned release 成功。root审实际外层H封套后另立actual admission。

云正式原normal由 PREPARE 生成，模板只留真实review SHA为空。所有 future actual 为空。当前固定账户是 qiqian，不能自动改用 qiqian/tomas。

本地备用入口 RUN_OWNER.py --out R/q4_joint_policy_parameter_local_v3/actual_v1 --source-sha FINAL --source-zip ABS --review R/q4_joint_policy_parameter_local_v3/ROOT_PLAN.json --review-sha ACTUAL，R为 /workspace/library-files/hepta_private_ci_29c216_restored。LOCAL_ROOT_PLAN.template使用root_local_process且provider/account/profile均null；外层 timeout TERM590s+5s，完整stdout/stderr/exit由root保存，不把本地结果伪称官方云资格。READ_COLLECTED仅验正式云链；本地两角色独立数学reader仍由同owner完整执行，最终外层本地准入另由root作。
