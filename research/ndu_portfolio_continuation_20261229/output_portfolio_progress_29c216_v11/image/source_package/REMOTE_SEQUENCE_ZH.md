# 正式 sunfo CPU600 操作合同（尚未执行）

固定 TASK 为 ndu-natural-image-two-action-colab-29c21622-v1，ROG_ROOT 为 /home/qian-qi/HeptaRuntimeTasks/ 加该 TASK。所有安装、计划、云分配、模型执行和 Git 发布由 root 唯一负责；本包作者只做源码、AST 与字节元数据。

## 原件与安装

根先完整审源和独立 peer，再执行外部 INSTALL normal。安装只建立新 source_package、SOURCE_ORIGINALS.zip、upload_staging 和安装原件，不覆盖已有任务。根填写 ROOT_PLAN.ready.template.json 的 approved 与四 flags；它们初始 false，future_actual 始终 null。其余已固定 source/MF/entry/资产 pin 不可任意改动。parent_source_archive_reference 只保留历史163772来源，不表示旧29成员源ZIP已恢复。

向 upload_staging 上传完整 IMAGE_PRIVATE.part00、IMAGE_PRIVATE.part01、IMAGE_PUBLIC.zip、ROOT_PLAN.json。H provider locks 只在该临时目录受界保留；PREPARE 拒绝未知额外对象，只接受四件已登记文件及至多32个空 .hepta-lock-*。不得直接上传 canonical files。

PREPARE normal 只待根填实际 ROOT_PLAN 原字 SHA256。它核 installed source、完整资产和唯一CLI后，独占建立 prepared_inputs/files 的五件原件（增加 CARRIER_SOURCE.zip），完整 PRIVATE_INPUT_MANIFEST 及五份 normal；没有调用 CLI。manifest 是 hepta-private-input-manifest-v1，owning_task 固定本TASK，is_private=true；每件≤4MiB，合计≤8MiB。

## 真实 CLI 接口

固定 /home/qian-qi/.local/bin/hepta-compute，470 B / 26bb41693eac8fafa188d1eb737efb6bedc63b1a3b9e11af7e43ce4f95a73dd8。PLAN 精确使用 plan --request-id TASK --source 已安装COLAB_ENTRY.py --provider colab --account sunfo --accelerator cpu --timeout 600 --colab-resource-profile private-ml-cpu600-as16g-art96m-v1 --colab-private-inputs-cpu600-v1 --private-input-manifest canonical manifest；27个自有artifact逐项登记，2个平台attestation由官方生成。

随后 execute --request-id TASK；inspect --request-id TASK；collect --request-id TASK --max-bytes 100663296。实际normal由PREPARE原字生成。UNKNOWN或busy不能换key伪装重试、借用其他任务runtime或重发create。根保存原normal/start/status/full logs以及原始工具response text，不能有损重序列化u64。owned release由根按官方证据另核，不由本包伪称完成。

## 云机械绑定与完整回收

官方HEPTA_PRIVATE_INPUT_ROOT和/content work路径只从实际环境读取并记录。bootstrap核sourceZIP/MF/entry全字后只AST解包；版本先留原件再验新云能力门，不冒认ROG精确版本。producer与reader为独立新进程；只有实际reaped exit0、两流完整、完整分片ZIP/所有成员/source/input关系通过，owner才按已预批规则建立MECHANICAL_BINDING并启动reader。不虚构未来root逐次观察。

4.94MiB私有ZIP仅内存重组；完整逻辑原件直接写producer7片和reader4片，每片≤3MiB，无第三份ZIP。失败保留已写分片、journal、全流及状态；超帽不退款。缺失角色明确NOT_STARTED/INCOMPLETE，不填成功。不可捕获OS终止可能仅留下prefix；IC-L01窄修使hard close timer保留至解释器实际退出。

官方输出store按SHA256(TASK)派生，PREPARE生成READ_COLLECTED normal。其核29artifact、全CRC/SHA/EOF、SOURCE/input before-after、role lifecycle、机械绑定及两attestation，保存router-receipt与外层全流。该collector不重跑算术或模型、不资格化H scheduler/allocation/release。跨位置收集用全字pin；历史inode不能冒作当前inode。

## 解释范围

只执行8个固定样本、6phase、36个Linear调用。14→28表示处理同一已知完整图像的剩余行，是计算进度，不是新物理观测。固定whole28控制与全部MLP/零/常数及负质量结果保留。单策略HOLD/CONTINUE为185600/312832 MAC，双分支审计371200是实验成本。后续先完整encoder得到Z0再做输出/refinement allocation须另立合同；本轮没有推理策略训练、泛化或完整多输出架构资格。
