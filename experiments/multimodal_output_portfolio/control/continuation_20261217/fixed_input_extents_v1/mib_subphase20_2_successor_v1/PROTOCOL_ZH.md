# EPIC20/2 显式后继：固定 40 个 1 MiB 范围
状态：PREPARED_FOR_ROOT_REVIEW。0 H 启动/写入、0 HTTP、0 候选 AST/导入/执行，尚未产生成功收件。
本包独立于旧正常请求；旧 key、旧输出及全部 unknown 历史原字保留。

## 已知历史与权限边界
旧 job 为 1a28bcea57c-774e-6ac3，digest 151e3f8e180aa6ea366b3bb79ad7df24828843206ea7fc4bb248f50c9ef633a0。
原 start 为 launch_unknown；同 key reconciliation reused=true、retried_launch=false、status_unavailable，未形成业务终态。
正常 process_status 返回原 job 目录不存在；原业务目录观察不存在。
system/user 两个精确 unit scope 均 not-found/inactive/MainPID0；本次原 service name 明确含 .service。
正式 retirement 已确认未来原 launch 被封存，原请求禁止重放，historical_execution_outcome=unknown。
current_process_quiescence_verified=false、business_effects_reverted=false、original_cost=null 继续保留。
这些是有限的启动前观察，不证明历史从未执行、全主机静止、未知成本为零或已回滚业务。
旧八份原文以完整 bytes/SHA256/Git 绑定；普通控制面真实性仍由 ROOT 实际 H 原记录保证。
候选先核所有八份原文和原 argv/stdin，再核当前旧业务目录不存在；原目录若存在就失败，绝不读取或清理它。
源码只由 ROOT 通过普通 H create-only 放置与核验，再独立冻结新请求，作者无 H mutation 权限。

## 精确工作量与新身份
固定 canonical 计划仍 8e79b282d38ca272c06632b23b1fc5e020213cd4，210097 B。
严格只处理 phase20/subphase2 的 e301、e302、e303、e304、e305；5 canonical、40 个连续 1 MiB 以内 GET。
body 合计 41100078 B，新的 part+canonical 存储计划 82200156 B；publisher URL/ETag/Last-Modified/总长不变。
不因本后继改变原 16 个视频、全部 publisher MD5 或最终完整文件准入。
新 source：/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-mib-subphase20-2-successor-20261218-v1.py
新输出：/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1/fragmented_phase_20_subphase_02_mib_v1_successor_01
新的 receipt schema 为 hepta.fixed-inputs.mib-subphase-successor.v1，明确 superseding_attempt_id 与未知父历史。
新 binding schema 为 hepta.fixed-inputs.mib-subphase-successor-binding.v1；包含原八正文，不能代填摘要。
原输出 fragmented_phase_20_subphase_02_mib_v1 不共享、不覆盖、不删、不复用 partial；新输出必须原子 create-only。
原 19/1、19/2、20/1 的完成事实不受此后继改变。后继仅证明自己的 5 canonical。

## 资源与 HTTP
每次普通 H 900 s、内部共享 840 s checkpoint、1 GiB、CPU 100%、nice5，不提高旧单次限额。
这是一次新明确业务尝试，增加一个 900 s 外层上限和 41100078 B 计划 body；不把旧未知尝试成本冲销。
网络最多两个线程、单 socket 最大 20 s；40 范围各至多一次，不 retry、不下一阶段、不额外 HEAD。
沿 urllib 默认正常路由；没有凭据、profile、代理、TLS 放宽或更换 origin。
严格 206/Content-Range/Content-Length/ETag/Last-Modified/identity；拒绝 200 回退、重定向或错误大小。
原 transfer_part、assemble_extent、expected_plan 与原 b6a3 源逐字相同。
成功 part 保存原 record，fsync 后完整独立盘 hash/stat；canonical 拼接后再完整盘核；已有 7 个函数逐字不动。
失败保留每个已完成块及 partial/原错误；rename 后即时 retained_path 的正确语义保持。
单 source/stdin 65536、单 receipt262144、原 metadata1MiB 门不变。
840 为检查点窗口，外层 900 要由实际普通 H 终态证明；未声明 Python 业务 exit0 自动证明 group_absent。
OS 强杀/磁盘故障可能没有末回执，原 bytes 和已有记录仍应保全。

## 来源闭包与后续接线
显式加载固定 c34e5632a15202da95986d1bd7819b5e8caa1271（19194 B）与其 fab5d10da45bc458e50031f3ff1cdae2b91c3bee（14150 B）helper；不调用旧 transport main。
全部旧科学源和模型不导入，网络仅固定原计划范围。无模型、encoder、训练、decoder 操作。
新完整实际 receipt/正常 terminal 尚不存在，all_epic16_verified/model_loaded/encoder_accepted 维持 false。
旧 v6 shared parser580296 仅接受 planned_mib_subphase，不能自动接收此 successor schema。
下游须独立加入精确 successor type、八原历史/新输出和实际 H 绑定后才准入，不把新 receipt 改写成旧成功。
当前 E/P 科学算法不改，P 的实际 metadata 预算仍待完整快照；本包不宣称自然数据已全部闭合。
