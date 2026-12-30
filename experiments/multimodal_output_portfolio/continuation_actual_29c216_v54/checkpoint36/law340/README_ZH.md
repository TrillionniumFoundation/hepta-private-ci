# 四模态 exact 340-bit law：有限 owned-ROG functional 与独立保存消费

本包调用原 `root_four_modal_joint_law_v1` 的 `check_four_modal_law.run` 一次；七个原文件完整存于 `provenance/reference`，原 manifest 是 1,130 B / `39dc0208ec7db964b9ae900bc1b5dd6ed64642dcb06af51006abce7e8a20f467`。不修改其 law、case 序列、FD 校验、负例、阈值分类或输出格式。源码冻结期间没有调用它们。

新 namespace 为 `/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-law-29c21622-v1`；carrier 在 `source_package`，原七文件在其 `provenance/reference`。它与 225 的 runtime、root、key、source 和 actual 结果身份完全分开。复用的是已经闭合的 225 R1 的 I/O 函数源码，而不是复用其运行资格来替代本次执行。

## 执行接口

`RUN_FUNCTIONAL.py --source-sha <new manifest>` 接根审核过的 stdin，核自己的完整源与七件原源，保存 before、请求、资源与原 root review，才把唯一原目录加入 import path 并加载原 checker/law。载体在一份新的进程里调用原 checker.run 一次，没有 RNG、模型、native、codec 或 HIA。

原 return 用 JSON 规范化后和原 RESULT 完整比较，沿用已闭合225 R1的 tuple/list 修正；不拿 Python tuple 与 JSON list 作错误的直接相等测试。成功须原 checker 返回、原两文件完整、返回值与 RESULT 同义、case 全长 SHA/EOF 一致、source before/after 不变、归档保全无错误。真实 host exit/stdout/日志仍由后续 consumer 与根核验。

`READ_SAVED.py --source-sha <same manifest>` 只读本次实际原 ZIP、gzip、report、receipt 与四份正式 REQUEST/START/STATUS/LOGS 原字。它完整核每个成员及来源，核精确 normal、job、真实 exit、完整 durable 日志、stdout receipt，再调用本包 `saved_relations`。不导入原 checker 或 law，不构造新概率端点，不运行 FD、分类候选、优化、模型或 HIA。

保存核消费原16个权重，核零至四阶全部16中心矩；四行保存导数各核16个导数矩。这个可逆基唯一确定整张保存 law 和导数表，证明见 `SAVED_MOMENT_PROOF_ZH.md`。另核4个边际、6个完整pair边际、15条六limb阈值、47条边界、原114输入覆盖和tuple-of-bytes排序、near-minimum worst 的所有奇数权重及全部负例报告。它不再生成原16项概率多项式，也不重新调用原invalid-input函数；实际负例调用通过绑定原完整checker执行及原报告取得。

## 固定预算与资源

原functional工作期限120秒；outer work180秒、close最多60秒、绝对240秒。关闭期限是 min(start+240, close_start+60)，工作异常不能重置关闭窗口；close alarm直接 `os._exit(124)`。独立saved过程也有自己的180/60/240预算，不把两次进程说成同一次240秒任务。

CPU soft/hard180/210秒，AS256MiB，FSIZE64MiB、NOFILE64、CORE0，单allowed CPU、nice≥15；正式normal300秒、整棵进程树memory512MiB。每行≤32,768 B，全部114行≤3,735,552 B；不分片、不删case，ROG原完整流不受云单件传输流程的影响。run原字总帽40MiB、ZIP/gzip各48MiB、磁盘预留192MiB。

失败时原functional可能只留下case前缀。外层关闭阶段将已存在的文件fsync、保存失败原因、source-after和PROCESS并尽力归档；硬关闭仅保证已经耐久的前缀，不承诺完整ZIP/receipt。失败绝不重分类为完整功能资格。无自动重试，未知效果不再派发同一科学调用。

## 来源与未决状态

`host_io`的所有函数/类正文沿225 R1逐字复用；只改变本任务常量、原源位置和case帽。RUN/READ入口保留原保存控制结构，变更清单在delivery的完整patch中。新semantic consumer单独审阅，不能借父reader的实际通过冒认已通过本轮114行。

根此前云资源检查的原件由根review中给出完整描述符，作为其选择owned-ROG的依据；本进程没有重新读取那些云原件或声称Colab attestation。saved normal四原件必须是完整JSON原字，工具字段从content.text解析，不经会舍入u64的JavaScript结构化重建。

安装normal仅源码/ZIP/AST。producer、saved模板审批均false、actual均null。只有根审阅、安装准入并填入真实当前材料后可派发。此参考实验只资格化精确四模态联合律与有限功能检查，不证明真实四模态物理演化、encoder、actor、采样熵源、HIA或全局训练优化。
