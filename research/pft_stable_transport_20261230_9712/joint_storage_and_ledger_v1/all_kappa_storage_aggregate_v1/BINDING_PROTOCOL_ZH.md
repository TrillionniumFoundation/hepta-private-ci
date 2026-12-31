# 任意可行 κ 存储界：公开聚合输入协议 V2

状态：源码、绑定资格、operator V2 修复及实际请求已准备；本交付尚未执行实际 aggregate core。日期：2026-12-30（America/New_York）。

## 输入与结论范围

只读取三份公开 JSON：原 uniform 结果（SHA 9921cd4933d1c6078b28798e2eb15994d4d54f5f84fd6657098ecc00e55ff75f）、原 κ domination 结果（SHA 4232482833d6dce91fc0ba373821d9e0798f4a561cdec231e4bcaf0bcb3fe20d）、新全域收益修正结果（SHA b52c0b825526eb32be953212bdc7dc62976281c6007b583aaa7c9761b1e486de）。三者共 148510 字节。

实际调用要求 feature=768、selected=764、constraints=42、违反列数 201。gain 文档中的 g 是 ||v||²，V 是违反列数，不是存储理论中的向量范数 V。旧 domination=false、旧原样迁移=false 保持；新 L_all 来自单独证明的全域加性修正。

范围是固定 basis、parent、a0/a1/v/w/C/D 和固定有限 RN64/RN32 流水线中全部 κ≥h(u)、0<u≤1。不是任意 F32 权重或完整 LLM 的最优性。实际候选可行证据继承同源 strict/witness 绑定；本过程不读取私有数组，也不重算模型。

## 身份与数学接线

1. 输入原字节、大小、schema、完成状态及前后来源检查必须匹配。实际模式固定三份原公开结果 SHA，不能仅改协议换入别的 audit。
2. uniform 和 domination 必须有同一父、完整十 artifact 身份和 provenance coverage=90；逐项检查 164 个共同 source-ledger alias 的字节数/SHA及 pre/post 身份。analytic/coefficients/global/strict 档案身份固定 basis、C/D、完整 Gram 和候选来源。
3. 六个 exact squared norms 同时与 uniform、gain、冻结协议一致。父 body/head 存储范数语义必须明确，有效 F64 w 的平方范数还与 domination 的 c 一致，不替代父 head。
4. 候选 U、u 的 exact 记录一致；旧 selector 下界在三处一致。规范 Fraction 使用小写十六进制、正分母、互素表示和 16384-bit 上限；显示小数不参与计算。
5. domination 必须覆盖精确 [0,1]，全部 764 列、201 个违反见证与临界点工作完成，global slack 为负。只覆盖截断域或仅有范围字符串均拒绝。
6. gain 绑定同一两份输入、g/s/V/L_h、六范数、U/u、父和十 artifact。calculation/theory/independent_review 三个 source before/after 身份均匹配读取的冻结字节。
7. 重新做五个精确有理运算，核对 deficit=-s、Δbar=g·201·deficit²、L_all=max(0,L_h−Δbar) 的完整 exact 记录。不会把字符串 scope 当作证明；数学证明及独立接受记录通过固定源码/文档继承，JSON 验证不是重新证明。
8. 所有前提通过后才一次调用已审 all_kappa_bounds.bound_all_kappa。随后做原字节后检查；后检查失败则保留已发生 core 计数，但结果不可用于结论。

## 稳健入口与实际成本

aggregate_operator_v2.py 先验证协议/runner，将 runner 字节快照交给独立受限 Python child。正确 TextIOWrapper(BytesIO) 提供 sys.stdin.buffer；binding/core 从校验后的字节快照编译。只使用标准库，无 NumPy/Torch。

child 限制：1 CPU affinity、线程环境 1、512 MiB address-space、30 s CPU、40 s wall、64 MiB file-size。child 回读 affinity/rlimit/thread 环境。operator 在 finally 统一确认终态：未退出时仅停止自己的进程组，随后最多 5 s wait/reap；ProcessLookupError 不跳过回收。已退出不重杀。通信异常后 subprocess_completed 不虚增；终态确认单独记录。

若 poll/kill/wait 失败且不能确认终态，保留 terminal_unknown=true，完整 child CPU/RSS 为 null；只保留已回收子进程的观测用量作不完整证据。不会将 unknown 变成 completed 或重新执行科学任务。输出目录须独占新建，已有目录不能覆盖。

V2 计划 child 前后各读取协议、8 份源码/证明、3 份公开输入，共 24 次、462090 Python 字节；operator bootstrap 另读 protocol/runner 共 18913 字节。字节 hash 复核不是数组解码。目标为 1 core call、5 gain 公式复核操作、0 NPZ/数组解码/model/new candidate/optimizer。

检查保留 attempted/completed 和实际已读字节；core 失败保留其 trace。完整 child wall/CPU/RSS 由 operator 收取，inner main时间嵌套，不能相加。异常原文/路径仅入 private witness/receipt，公开结果使用别名、SHA和受控错误。

## 已执行资格及保留历史

第一轮 bounded qualification 一次 23/23：19 个 metadata validator 调用（1 成功、18 预期拒绝）、strict-JSON 与读取失败计数、完整 operator→buffer→runner 的成功/语义拒绝各 1。仅成功的合成 CLI 调用一次真实 core；真实输入/NPZ/model/candidate 均为 0。old 22 数学控制没有重跑。

覆盖父、十 artifact、六范数、U/u、全域、违反计数、g/s、gain 原输入、证明源、精确 Δ/L 算式、共同来源、旧下界、canonical Fraction、source-after 与非法旧迁移。第一轮 whole child wall=1.325963674000377 s、CPU user=0.8637779999999999 s/system=0.37622099999999997 s、RSS=15232 KiB。

Root 静态审阅随后发现 V1 operator 的 generic exception 路径未统一清理活 child，超时 kill race 也可能跳过 reap。V1 所有源码、23 控制及协议原件保留；V1 actual=0。该发现不是假称某次实际科学运行失败。

V2 只改 operator 异常收尾，binding/runner/core 不变。新增一次 6/6 full-main mock 控制：Popen失败、livechild通信异常、已退出不重杀、TimeoutExpired+ProcessLookupError仍reap、cleanup失败unknown/null成本、正常完成不重杀。被测 Popen/process/killpg 均为 mock，未启动真实被测 child、未调 core。运行资格脚本本身的受限子进程为 1 个，成本完整收取：wall=0.6947761449991958 s、CPU user=0.5059699999999999 s/system=0.131792 s、RSS=22948 KiB。

资格 union 为 23+6=29 distinct/29 attempts；没有把旧23项冒称在V2全部重跑，也没有重跑旧数学资格。所有源码前后 SHA 不变。参见 QUALIFICATION_UNION_V2.json 和 OPERATOR_V1_STATIC_BLOCKER.json。

## 待最终审阅的 V2 请求

ACTUAL_PROTOCOL_V2.private.json：7140 B，SHA 2d731bd8aa014e0ba857c71b597c3afe222029b528afdfff67a1a5b5a5b19813。

ACTUAL_REQUEST_V2.private.json：413 B，SHA 022e5c693c64afaf6c354477e71c47f15c3805726deac5115ec2a4f353faa7ca。

实际逻辑 request key/output 仍是原未提交身份；V2 只替换 operator source alias，增加明确的补充资格与 cleanup 元数据，其余7源/3输入/expected不变。root 最终审阅后唯一执行。PUBLIC_PROTOCOL_V2.json 去除绝对路径及原请求身份，保留数学/字节绑定，并标明它是投影而非私有原协议字节。
