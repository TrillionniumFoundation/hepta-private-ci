# 独立保存值准入协议 v1：当前只冻结源码

## 唯一消费对象

固定读取 INPUT_PINS.json 中六组 INPUT.json/RESULT.json，共十二个原件，以及 producer 的 SOURCE_MANIFEST.json 和根 RESULT.json。
每个文件按完整字节数与 SHA 核对，且与根 artifacts registry 一致；JSON 重复键与非有限常量拒绝。
完整原件已在准备阶段只读取得；本目录不会复制、重写或重新生成这些原件。
新的 gate 复用已冻结 admission.py 的原字节，SHA 66ee81f8244e9f08bee31931cdc592db7a0bbdff31f2f303ef70d93f7a8b8807。
新的 menu_contract.py 独立核对固定 profile、全部合法动作、联合 count 法律、严格 rank、可达闭包及结构工作完成；它不复刻 Native state-id 实现。
新的 saved_values.py 只接收 optimal_trace 的每状态完整 Q* 表；确认共同分母 2^160、规范有界整数端点、完整节点与菜单，以及保存 V 区间等于 Q 区间端点的逐列最大值。
这最后一步只核对保存表的一致性，不是 Bellman 或 exp/log 重算。

## 固定操作顺序

1. 根发布完整 source manifest 后，才可创建 RUN_AUTHORIZATION.json 并授权唯一执行。
2. 核对本目录 source manifest、所有源码字节、原 producer 身份、十二个原件身份，写入持久化 ADMISSION.json。
3. 按 PLAN.json 固定六图顺序检查；按 rank、state_id 固定节点顺序，逐个完整菜单动作调用非严格门，保留全部通过与拒绝。
4. 对每个节点选完整菜单中第一个通过者；若没有通过者，保留 unresolved，不缩小区间、不改精度、不删除动作。
5. 保留 original_v1_argmax 并报告新增准入，绝不改写原 v1 文件。每图结果独占写入并 fsync/close。
6. 固定执行十一项小整数控制：两项精确平局、两项一般重叠、两项边界接触、一项单动作、缺动作拒绝、浮点端点拒绝、负零字符串拒绝、错误分母拒绝。
7. 保存完整 RESULT、逐项原件读回身份、实际整数工作次数与墙钟/CPU/RSS。检查不符与异常原样保留，不更换任务身份重跑。

## 预算与真实执行边界

唯一未来请求：host rog，executable /usr/bin/python3，args [-B, <本根>/source/run_saved.py]。
稳定 key ndu-nonstrict-saved-values-282018167c22-v1；H timeout 60 秒、内存 268435456 B、CPU quota 100%、nice 10。
程序墙钟 45 秒，累计输入 2 MiB，单输入 128 KiB，累计输出 4 MiB，单输出 1 MiB。
真实六图工作 cap：103 graph nodes、195 graph actions、199 graph atoms、103 trace nodes、195 gate attempts；控制另有 9 gate attempts 和 2 interval parses。
读取和校验采用标准库 JSON、SHA 与整数；不 import v1 模块或 interval_math，不调用 exp/log、模型、NPZ、Rust 或 Cargo。
原程序、Native 源码、原 tests、现有后台任务都不修改。当前 source-only 冻结只允许 AST/JSON 静态审阅，不执行新 runner 或 helper。
实际 H 被硬杀时，不能伪造完整 RESULT；以原 job 的终态与 stdout/stderr 双 EOF 为事实，并保留已完成子结果和未执行状态。

## 授权与失败记录

RUN_AUTHORIZATION.json 必要字段：schema=hepta.nonstrict.saved-values.run-authorization.v1；parent_authorized=true；published_source_commits=[根实际发布身份]；source_manifest_sha256=本目录实际 SOURCE_MANIFEST SHA。
run_v1 必须不存在；创建后不覆盖、不清空。UNKNOWN 保持原 job/key，不转成新键再执行。
每图预期来自固定合成图的结构分析；不是盲测，也不是实测成功。source-only 交付的所有执行数量都保持 0。
六图若出现异常，已完成结果保留，其余标明 not_run_after_failure；控制的正常拒绝是预定结果，不能抹掉。
只有实际新检查完成后才可讨论该有限图参考政策准入。Native 互操作、浮点误差、实际 selector 与真实 backend 各自单独记账。
