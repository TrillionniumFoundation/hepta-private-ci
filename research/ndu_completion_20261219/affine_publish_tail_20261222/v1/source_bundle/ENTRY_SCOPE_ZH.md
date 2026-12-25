# 同 image 的 publish-tail：薄入口合同

## 本片结果是什么

本片把原 actual flat image 的 f0/bPublish 后 163 字节接到已完成的 f3 buffer-word 证据。
它给可执行的有限条件组合检查；当前全部新查询和资格结果均未运行。
A/B/C manifest 的 execution_ready=false 等字段保留各批交付时的历史阶段，最终执行源集合以本次 SOURCE_FREEZE 为准；它们不被改写成实际通过。
原 A/B/C 已停写；本入口只接来源、旧证据、同一 solver、案例与结果保存。没有新 owner、编译器或运行时。

固定代码范围为 [8160,8323)，CALL 位于 8264，目标 10329，机器返回地址为 code_base+8269。
最终外部可见字节规范是先在 work+24 写 u64 1，再在外部返回槽写 u64 256；完整 caller-private stack 被投影掉。
caller 必须已到达这一入口，提供原 28 个 frame/非回绕/分离条件。此片不证明此前 copy 已发生，也不证明完整仿射循环。
已完成的 copy-window 资格不被重跑，不被拿来填新 tail 的任何证明结果。
保留 full-image 不可变和与 writable bytes 物理分离等 loader 前提；源 SHA 不是实际页权限或映射证据。

## 实际消费顺序

1. 完整读取原 IO 19,058 字节并核固定 SHA；加载时不执行其 main。
2. 完整读取本包 SOURCE_FREEZE 及其每一成员；读取 11 件原 checker/IO；读取原 selection。
3. 完整核原六实际输入、1080 个 compiler 来源；只从已核字节加载 6 个 leaf、4 个 retained extension 和 6 个本次 checker。
4. 从固定原 buffer root 完整读取 39 件结果，逐 query/result 与完整 manifest、source/solver、两个主体和十例相接。
5. 形成 4 个固定尾段模型，按 CASE_PLAN 执行 9 个查询；再完整读旧 39 件及 source/solver 身份。
6. 独立重读新 18 个 query/result，检查 receipt；三项 byte-template 反例只改变内存中副本。
7. 保存 proof、保留失败费用并复查所有外层来源，保存 RESULT/MANIFEST 后全文库存和 stdout 后期限门。

这不是仅信任旧 passed 字段：消费原 18 条实际 query/独立 result，以及原 source/Core/image/solver 身份。
旧 buffer proof 的 caller 前提仍须在本次正常模型中证明。非正常 f3 输入不得用回滚摘要代替；此片的正常域在独立目标中检查。
callee-private 投影成立需本次五个后续读地址均与该 private 区间分离。任一目标不通过，不给组合结论。

## 文件与解释器

唯一计划解释器是原 /usr/bin/python3.14，参数 -I -S -B；不安装或探测新 Z3。
SOURCE_BINDINGS 固定原 d3 checkout、原 Z3 site/完整 binding-library SHA、原 selection SHA。
新的源根与输出根独立 create-only，旧 source、旧结果和已冻结 A/B/C 均保留。
REQUEST 由 Root 物化源并审阅后单独派发；这里不填写新的 job_id、request_digest、退出码或 passed。

## 有限反例

T07/T08/T09 各要求同一原 28 假设下存在正常、无访问错的 observable countermodel，分别改变完成槽偏移、完成值和返回字。
这些 SAT 不是正确程序反例；它们证明本次错误模型会被主等价目标区分。
T11/T12/T13 只检查 exact decoder 的短输入、CALL rel32 和完成字变化拒绝；不重编、不调用 Native。
SAT model 文本是诊断 printer，可能含 Z3 自身省略；manual_length_truncated 只说明手动 16 KiB 裁剪，不称完整 valuation。

## 范围不提升

成功也只表示固定源/solver 模型内、给定 caller/loader 条件下的局部尾段组合。
whole_f0_lowering_refinement、whole_affine_lowering_refinement、caller_reachability_proved、
machine_checked_hardware_ISA_refinement、atomic_publication_proved、production_adoption_authority、
serialized_receipt_authorizes_execution 均保持 false。
当前 Native backend 并未因为此份局部证据就消费 HIA image/proof 身份；不能改称四模态生产闭环。
