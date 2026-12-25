# Robust96 endpoint 装配 revision_02 独立窄审

## 结论与范围

原 v1 的确定阻断 F1 已在本次源码修订中闭合。新路由仅接受本轮准确的 robust work-plan schema，随后仍调用原父端保存结果检查器，并只向其提供四个已绑定的数值原语。未发现本次修订引入其他确定阻断。

本次完整读取 revision_02 的 27 件、183497 字节；末次再次完整读取相同 27 件，逐件全文、长度与 SHA256 均相等。本文结合此前已完成的 v1 全调用链独审，仅复核此次差异及相关路由；没有执行、导入、AST 解析、装配、metadata、有限资格、模型、LP、H 或 Git。没有打开工具控制侧件。源码检查不能代替最终 110 件冻结源的实际发布、10 项状态资格、prelaunch 或科学终态。

候选根：/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_endpoint_assembly_review_v2
SOURCE_MANIFEST.json：3352 B；SHA256 98df23a00fcec96ed0b5b64edd12c05e734f7658fb86fc8a80969d5fed8a4460。
此前独审根：/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-independent-review-282018167c22-v1/numeric_endpoint_assembly_v1。
此前 REVIEW_ZH.md：9789 B；SHA256 a87030d882dce313188701bf7f6581b343d77c463999dcafa2d1496e09dd6fe3。原 v1 源、阻断证据与未执行状态均保留。

## F1 的精确修复

旧 external execution/e96_saved_outputs.py 为 585 B、SHA256 e8ed857ab1c0bdd574ffb3f6aa3d276e903bd7e7da3f0a26364933583b9a3d6e。其 guard 要求 hepta.e96.finite-backtrack-work.v1，而本轮 WORK_PLAN 为 hepta.e96.robust-vertex-finite-backtrack-work.v1；旧 collector 的实际调用路径会把新计划交给该旧 guard，因而发生确定误拒。

新 e96_saved_outputs.py：607 B、8 行；SHA256 ccc9a625f6e7e17638451babfed856a5e3714cc6e66f5a2186da6f245430eb94。
V1_TO_V2_CODE.patch：860 B、13 行；SHA256 a983bfcc5978ba08d1b0ce447b110dde9001e570491375a7e7ef2d625708efef。
将该 1 hunk、3 增/3 删补丁严格施加到已读旧源字符串，所得全文与新文件完全相等。修改只有模块用途说明、准确 schema 和相应拒绝标签；未同时允许旧 schema，没有关闭任何检查。

实际链保持 collect_once → 新 e96_saved_outputs.check → e96_backtrack_saved.check。新路由仍要求 phase == science，加载相同 execution/saved_outputs.py 的 fraction、interval、minus、over；没有调用旧 saved_outputs.check，也没有把旧 guard 的失败改写为成功。
原 collector 保留前后 gate.snapshot、完整身份相等、临时 sys.path 的 finally 恢复、模块位置检查及 parent checker。五门、逐行数组与角色恢复、实际工作量、owner/child 收尾仍由原闭包核验。

## 映射、来源与实际门

MATERIALIZATION_MAP.json：25211 B；SHA256 20b03474b2a9d132fa5c9178770b9172da23a13ca51c04baf9a0aaa2c19abd99。相对 v1 逐字段比较仅有：各位置迁移到新的 runtime-v2 owned 根，以及将 execution/e96_saved_outputs.py 从旧 external 来源移到本包 local 新文件。
现映射为 94 个 external 文件、709255 B；12 个 local 文件、74530 B；加两个生成小件，装配计划为 108 件，metadata 后为 110 件。没有把原 70 份外部 word/checkpoint 证据复制成新科学证据。

其余 10 个 Python 与 v1 逐字相同：assemble_strict_endpoint.py、bootstrap.py、prelaunch.py、run_once.py、collect_once.py、e96_prerequisites.py、gate.py、contract.py、prepare_identity.py、assemble_robust96.py。
既有 core/state/admission 和十项资格源码未改；原五门合取、每 seed 固定八槽、首个通过后明确 not_run_after_first_accept、零至三个实际 started 集合、完整 origin 后方可复用的缓存规则均未改变。

外部状态资格仍在最终 SOURCE_FREEZE 完成后执行；实际 publication receipt 必须绑定该 freeze 和 109 个 source_files，并携带十项准确案例与实际 H/RESULT。旧 115 与旧 mixed 20 的引用仅限原已声明未变部分，不能替代新十项资格，也不能替代新的模型运行。没有把未来实际结果写进冻结树而形成循环身份。

显式 libc10 恢复 profile、原 owner 权限和新 inode/nlink 规则保持；本修订未改变 runtime、账户、权限、时限或 provenance 条件。原历史 TRACE 缺失、旧失败 H 与未执行的旧最终门也不因本次路由修复而被消除。

## 请求与资源

REQUESTS_NOT_RUN.json：8255 B；SHA256 37e4b50ab9723bc967ecc8f5d0f95123da15b2699054393daa810e3030d5035b。
与 v1 比较，只有 source 根、runtime-v2 路径、相应外部 packet/receipt 路径和五个 stage 的 v2 key 改变；其余 argv、资源帽和待 Root 填入的真实身份字段保持。本文未发送其中任何请求。

BUDGET_BOUND.json：3489 B；SHA256 ec9557712d1402ed1681fa153c49824a962bb86ae4f101e4a4e8e2b1faba96eb。静态核对新计数为 395 次完整读、14253210 B 预约读、1570217 B 写入上界；固定 payload 783785 B，装配 108 件上界 914857 B，metadata 后 110 件上界 1242537 B。原 768 次读、32 MiB 读、8 MiB 写帽均未提高。
child/parent word 准入仍各 144 次读、29070898 B，受原 256 次/32 MiB 门限制。科学 child 2400 s、owner 2640 s、final 2990 s、外 H 3000 s，2 GiB/CPU200，4 GiB 输出、开始至少 6 GiB/保留 256 MiB 的既定条件未改。
这是源码上界与计划，不是本轮实际费用或成功回执。资源耗尽、close/identity 失败仍必须 incomplete，不能变成候选全部拒绝或数学不可行。

## 发布与剩余执行边界

GROUPS 的六组实际文本行数分别为 463、410、345、493、459、38，均与声明相等且小于 500；本审阅未推 Git。完整首次/末次读取身份见 READ_IDENTITIES.json。
ASSEMBLY_ZH 对 reserved_then_failure 仅覆盖 Search 的范围及合成 NPY 账范围继续明确，不把有限夹具说成执行真实 forward/NPZ。
Root 仍需据实际完成的装配、metadata、冻结源发布回读、十项资格和 prelaunch，独立决定唯一科学派发。原 schema 误拒的修复可进入这些实际步骤；本文不提供未发生的 qualification、parent/child 成功或实际五门通过声明。
