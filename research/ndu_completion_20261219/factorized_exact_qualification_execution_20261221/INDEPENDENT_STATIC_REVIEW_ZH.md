# 共享完整图资格执行外层独立静态审阅

结论：对候选清单 29b275d5bf354b2d77e6d24031fe254e7a7f9594e59bfbdbe381d2ccde6b7cd4 绑定的三个文件完成逐行静态审阅，未发现确定的功能或退出接线错误。只运行标准库 AST/字节身份检查；没有导入候选或支持模块，没有调用 Owner、Popen、wait、signal，也没有读取训练数组或运行资格。

## 固定入口和导入边界

contract.py 在支持或共享身份模块导入前，核对外层三源、七科学源、原支持 freeze b599ffb7…及四成员。外层 freeze 同时绑定完整科学 freeze，唯一被启动文件为相邻 qualify_shared.py；没有复用旧 evaluation 的 export/score 模式。动态导入均指定完整路径并核实际 __file__。shared_identity.capture 是已经审阅的纯标准库字节门，核 15 helper、原参考模型、七输入及解释器；本次静态审阅只核源码，未执行 capture 或读取输入。

新输出与 source、support、helpers、inputs、参考模型父目录、runtime 双向隔离且 exclusive 创建。固定 Python 3.14.4、原二进制 SHA 和禁止 -O 的要求与原 Owner 的 assert 前置一致。

## 所有权和失败顺序

原 ownership.py 的 7343 B / a242cbb4…字节未改。collector 只通过已验证路径导入此 Owner。其先确认 SIGCHLD/单线程/PID namespace/初始 ECHILD，再创建自身新会话 leader；WNOWAIT 保留未 reap 身份，组信号、真实 Popen.wait、adopted drain 顺序保持。成功还要求 reaped、complete、observed=[]，因此仅无当前终态消息或 live child 不会被写成 ECHILD 成功。

emit 对普通日志异常锁存内存，不向已拥有子进程的清理链传播。prepare 和 launch 后均检查锁存；最终 emit、journal.close 后再决定是否生成成功 receipt。首阶段异常仍逐个尝试 group termination/reap/drain；任一清理失败均保留失败，不启动后继。

预检/bootstrap 在创建 owned child 之前失败时可能没有完整结果目录，须保留上游真实工具失败。收尾文件写入或 fsync 失败也可能只有部分目录；collector 的内部 passed 或科学 driver 退出不能替代上游 collector 的真实 OS 退出及完整清单。

## 科学结果与计数接线

validate_inner 对原 schema、publication、PLAN、前后 capture、实际 driver 身份、三 seed attempted/completed/restored、导入来源、零更新/零类别抽样及没有验证/测试输入逐项检查。每 seed 108 梯度张量比较、72 差分/扰动 forward 的声明与科学 driver 接口一致；全体 324/216、9 anchor、72,386,880 forward MAC 仅是本候选将来必须满足的计数，当前没有执行结果。

seed artifact SHA、科学完整 manifest 与 fsync 后 manifest 均核对。DRIVER_WAIT 记录真正 Popen.wait 返回；成功 receipt 绑定两个 freeze、qualification manifest/result 和实际 wait，只声明所拥有的科学 driver。collector 自身终态须另由上游工具观察。

## 有界范围

900 秒是科学等待窗口；reap 与 adopted drain 各有 5 秒窗口，上游 wholejob 计划 1050 秒。它们不构成预检/哈希/fsync/远端服务全部 I/O 的绝对界。原 Owner 不保证终止任意脱组活后代；未知活后代或非空 adopted 记录导致不通过。没有修改原 Owner、七科学源或既有实验输出，没有新增测试或执行资格。
