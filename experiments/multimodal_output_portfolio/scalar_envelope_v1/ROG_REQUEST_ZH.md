# 七参数 envelope：紧凑 ROG 单次请求

状态为 SOURCE_ONLY_UNDISPATCHED。Root 是唯一派发者；本 agent 没有运行 launcher、候选、数值参考、Torch 或 H。

## 原件与请求

科学源包 Git blob 926d8420a7404734ce93a9fa4f22a0219b10fd26，139496 B / SHA256 9993502f40f8c00c8baa14f7e0c53f1a4aacaab5f97821b818f0c18bf5dd542e，26 成员；冻结文件 blob 15fda58ad7134d70c4ddb0acf3421056e442c432，SHA256 23cbbc8de16370a55cdbee3ebd4cb395b403171973c552bb13a2a40f470bba97。ROG_REQUEST.json 是可直接交 process_start 的完整参数对象，不需要替换未来 SHA。

完整请求 81083 B，stdin payload 66199 B；各自低于 262144 B。payload 仅含 8 个 Python、协议、资源计划和 SOURCE_FREEZE，共 11 文件。原 core、菜单、阈值与 102 solve / 14 envelope / custom 3F 3B / encoder 1F 2B / 0 update 均不变。

请求 executable 为 /home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python；启动参数 -I -B -c 后接完整小 launcher，cwd=/home/qian-qi。root=/home/qian-qi/ndu-scalar-envelope-282018-v1，key=ndu-scalar-envelope-282018-v1，timeout=600s、CPU100、MemoryMax=2147483648 B、nice=15。数值线程请求均为 1。stdlib launcher 只部署一次并 runpy 一次，无子进程、warmup 或安装。

## 准入与保存

root 必须不存在；create-only 文件写入后 fsync、全字 hash/metadata 核验。8 源文件在任何 candidate import 前 AST；source 目录只读。启动 -B 早于任何包 import；部署后 invalidate_caches 再 runpy，避免不存在路径的负缓存。实际每个 profile 由自己的 driver 求解。

运行源及 SOURCE_FREEZE 前后身份全部保存。现有 Python executable 与 Torch init 的前后 metadata/hash 实际记录；候选另保存版本、模块路径、线程。没有猜测历史环境 hash；Root 需与自己保留的资格原件接合。

科学成功产物为 output/PLAN.json、TRACE.jsonl、RESULT.json；launcher 另写 LAUNCH_RESULT.json 和最后 stdout 的自身 pin。全部科学文件均记完整物理 index。成功要求 inner rc0、complete/all_passed、102 checks、23 项精确工作计数、源与 runtime 前后相等。runpy_attempts 不是科学调用计数；科学计数读取原 RESULT。Root 回收 H 状态和 stdout/stderr 全日志至双 EOF，不用摘要替代失败原件。

首因先登记再清理 diagnostics；已有 primary 的 close 错误只能进入带位置的 cleanup。任何异常停止或负检查均保留前缀，不改菜单重试。120s 仅是内部合作观察门，600s 平台硬帽包含部署、import、失败收口；超时被杀时没有完整结果就是未完成，不推断通过。目录已存在时不写入旧目录。报告自身最终写失败必须以非零退出。

## 路由与语义范围

Colab busy / Kaggle HTTP_ERROR 仅由 Root 本轮报告，本 agent 没有另取原响应，也没有复派；原失败保留为 fallback 依据。旧 forward 的 SciPy 缺件不影响本新 Torch-only 资格，也不改变旧 80-case。

七参数导数验证不允许通过调低模型自报价格、预算成本或风险偏好宣称生成优势。encoder 是固定标签校准和共享参数链的数值 fixture，0 更新；真实价格、law、时钟等仍须固定或受独立观测约束。所有检查仍是拟执行的有限 F64 资格，不是形式梯度证书。

源码阶段实际完成 38 项部署身份/AST/请求接合检查；详见 DEPLOYMENT_STATIC.actual.json。科学数值结果尚不存在。
