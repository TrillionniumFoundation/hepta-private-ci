# Ordered F64 冻结与字节迁移候选

本组三件仅为待审源码：prepare_freeze.py、stage_sources.py 与本协议。没有执行这两个程序，没有导入任何科学候选、生成用例、解压旧 records、解码 profile 权重、构造 Core、编译、FFI 或 native 调用。此前 ROG 主机只读元数据 job 的真实 exit 0 只证明该次元数据读取完成。

## 固定版本与输入

prepare_freeze 以六个完整阶段清单 SHA 为入口，D 使用新增环境拒绝门的 STAGE_D_V2_MANIFEST（4308f079…），保留旧 D 清单/源码。它逐字节核对科学16件、外层3件、原 kernel3件与恢复 compiler52件；任何多余、缺失、链接或不同字节都拒绝。PLAN 仅从 AST 的字面 dict 参数取值，既不 import 科学模块也不构造科学对象。

52 编译器源仅将原身份文件中历史绝对路径转换为已知根下的相对名，仍要求同52件/695781B；implementation SHA 不是 Git commit。host 从完整已封存13件元数据包读出，验证原 H job 终态、9工具/2头文件身份和 Python 3.14.4，不运行 gcc/ld 或测 fenv。原 Owner 7343B/a242cbb4… 不改。

旧资格包只核压缩字节与21/9/3三层 manifest，profile 只核三份完整原 JSON 字节；冻结科学程序后续仍会独立核真实旧退出链并进行既定300条保存记录解码。准备阶段不提前执行该科学门。

## 两份 freeze 和 private locations

科学 freeze 绑定16源、3 kernel、52 compiler、实际 host、原 PLAN，以及三层旧 manifest。外层 freeze 绑定3源、科学 freeze 完整身份和原 Owner。文件输出在全新 preparation 目录，不写回/覆盖原科学目录；由根代理先实际 Git 发布并逐字回读后，另行批准迁移/运行。

目标固定为 ROG 的任务独立 fixed 目录：science、execution、kernel、compiler、ownership、retained、profiles、control。control/LOCATIONS.json 只定位固定字节，不改变身份。最终 qualification_v1 输出在 fixed 之外，也不能与任何受保护旧输入互相包含。

106 个迁移文件为：16科学+3外层+3kernel+52compiler+22旧资格包+3profile+1Owner+2freeze+1locations+1原compiler pin+2host原证据。payload 使用严格 base64，仅作为完整文件字节；不是任意地址或可执行输入。各传输 part 最大1MiB，通常以512KiB分段；index完整绑定各part与所有106目标身份。

## 迁移程序的范围

stage_sources 仅接受固定新任务根、全新 fixed 与 staging_v1 两目录，不覆盖、不续传、不清理部分失败。它先验证自身SHA、实际固定Python、index/parts/全部文件字节、两个freeze与host，随后才 create-only 写入；再完整读回106件及源parts、实际host身份。没有子进程、动态导入、模型、编译或科学调用。

准备执行必须使用 -I -B，传入 --index、--index-sha256、--self-sha256。预定迁移资源为60秒、256MiB、CPU100%、nice10；真实 H 终态和完整 streams 另由调用方保存，内部 RESULT 不能替代实际退出。任何 setup 在 try 之前失败可能只有外层 streams；任一后续失败保留已写部分和错误，不自动修改或重试。

迁移不安装 publication receipt，也不授予科学执行权限。根代理完成实际 Git 内容/blob 与真实 ls-remote exit0 后提供单独 receipt；最终 collect 仍核对该原件。不得用“准备成功”替代构建、532次实际返回、ECHILD 或真实外层退出。

## 后续唯一资格仍待授权

科学调用预算仍为58微例×4环境=232，加240旧vector+54旧route决策+6旧fallback=300，共532。build/worker leader wait各180秒，whole job600秒，原Owner收尾语义不变。新 D 门拒绝所有继承 HEPTA_HIA_ 键并只记录键名，不清理变量后伪装通过。

当前没有发布结果、参数改动、重训或新生成路径。新的串行 binary64 定义不等于 NumPy/BLAS 的求和顺序；旧动作/分数差异和全部负结果继续完整保留。

