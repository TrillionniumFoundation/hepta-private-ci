# F52 gate_v2：正常锁维护后的静态续行

## 结论与边界

本包可以交 ROOT 独立审阅和实际调度。T 是新入口作者，不把自己的检查称为独立 peer；对 ROOT 实际锁修复和 P 格式差分的比较则为独立静态核对。完成 950 项锁/配置元数据核对、120 项完整格式差分回拼、142 项控制字节/JSON/正反差分核对。没有 Python AST/import/compile、H、Cargo、Bazel、项目测试、工作树或 ref 操作。

本次不把实际锁维护或此前 fmt 成功视为编译/测试通过。四个主要控制先冻结，ROOT 的后续实际调度与结果另存；本包不反写旧失败，也不按运行结果改变超时、源码或菜单。

## 真实前置

旧 RESULT 3b746f0a2717826f94f83be6777b5327ffeefb17 记录 fmt=0、随后原 --locked check=101、0 测试。实际两个格式化后像为 2bdf71bd9c431ed5f66960319b25d5018bc07ee1 与 c7113f7bc431b1e1b51e5dfad6a4dd6d920a98c2；新准入逐字绑定这两个文件和旧 RESULT 全部 postimages。

正常锁维护 job 1a2990bbfa3-d253-402e 的 RESULT e3436f9cdeaf8303c8ba2f24672b0cdd952e98d5 共 4,856 字节，实际路径为本任务 lock_repair_v1/RESULT.json。exit 5558e436b23f77aa6da9c8e8e7726d421c7008c5、witness 3d2650692b296f2bef22e8a426816d4409ad8772 的完整原字内嵌 INPUT，核 SHA/字节和 job/nonce/终态协议；没有猜测 witness 的远端文件名。RESULT 自身与 native stdout 的打印换行不混称同字节对象。

## 24 旧身份与 21 新依赖

旧 standalone lock 0bca7785bf1abdbf3f9011f8d7ab411a6119ee64 的全部 24 个 name/version/source/checksum 四元组，在实际新锁 06c8b7eee1c0115573b1d1901dc9fbde0893b2a4 中逐项保留。新锁 10,023 字节，SHA256 1512b6a2438dedba8385f0a4a940ef04c8176b500bbcf588a1618a944c20204a；新增 21 项与 ROOT 原 RESULT 完整列表相同，没有移除。

所有依赖字符串含版本限定均唯一解析，45 包从 reference 根全部可达。旧包已解析边不删除；唯一新增旧包出边是 cognitive-types 到其原 manifest 已声明的 ed25519-dalek 3.0.0。其余旧依赖行的变化是同名不同版本的消歧限定。这里仅审包身份和依赖连通性，没有密码算法、安全强度或数学基础研究，也没有重新运行 resolver。

## 配置与格式保持

原 nextest b4d157a15341bce7a32d6a1eb7003787d3ede138 的 10 个正 package 合取 override，针对全部 45 包复核仍指向不存在的包。仅删这 10 块即逐字重建 114e7fc2df83e6c48ce98f3759cd25c2b649cc88；其余四个通用 override、default/local、组、deadline、retry、JUnit 与完整选择保持。

P 的 8 个格式 hunk 全文已读并正反回拼：lib 仅 import 展开，余正文逐字相同；新测试为布局/逗号调整，值与断言保持。14 个既有函数及 5 个新增测试函数仍在。19 是静态期望，不预填实际 nextest 的 run/pass/skip/retry 数。

## Bazel 与后续六门

AGENTS faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 要求 Cargo 依赖变更后运行 just bazel-lock-update。原 justfile a215a76cf407ace9715bca39c20497014e7dd4dc 的 repo-root recipe 实际调用 bazel mod deps --lockfile_mode=update。MODULE.bazel 3a58f4bb2bf370113a6e44b1c77b79b9df07e617 当前两个 crate.from_cargo 不含 reference lock，不据此省略真实门或预填 MODULE 无变化。

新顺序是 bazel-lock-update、check、fix、clippy、完整 reference tests、registry self-test、registry verify。已实际 fmt=0 作为历史前置；后六个 command 对象与旧 INPUT 完整相同，所有 --locked、四线程、Clippy 等级与原豁免保留。

入口固定旧 MODULE 的 1,750,757 字节与 SHA 0e69d65397445cb33f2b811d46d221099452059e76433598586d646f7d8e6f29。Bazel 前保存全文件，之后保存全后像与完整 unified diff，支持无末尾换行标记。changed 由真实字节比较产生；空差分也只在实际相等时记录。后六门核对该实际新身份。

Bazel 不能修改两源码；只有原 fix 可调整这两源码并保留后像。standalone Cargo.lock、固定 config/context 及其他路径不可任意变化。记录 MODULE 生成结果不等于已独立审阅其语义，ROOT 在发布前接收全部差分。

## 载体与失败

新 gate_v2 排他创建，仍用本 F52 的 target_v1；F49 V6 repo/target/27 pins 完全不在此入口范围。REQUEST 仅换 args[3]、stdin 和唯一新 key；原 desktop、Python -I -B -c、Cargo jobs 4、CPU 400%、4 GiB、nice 15、外层 1200 秒和子命令 1170 秒剩余墙钟公式均不改。

准入保留原 stage/终态，并新增旧失败、实际 fmt、正常 repair 及完整 terminal/witness。实际命令返回码和日志在 MODULE/状态核验之前登记。一般异常与最后状态核验失败分开记录，任何后一失败强制 normal=false。准入失败、native 硬杀或超时只按真实前缀接收，不合成完整完成记录；Python 单子进程 timeout 不保证整个子树静止。原 git 子进程 30 秒也未更改。

## 最终身份

SOURCE f6c8d5762b0f285dd4bd40a0893a6f59be967323，132 行；INPUT 38e11941777f7e0d8020187e2e8292cba05f57f5；REQUEST 370706bdab9d6dae4e902a57edba6e1d9b1b0481；三文件完整 CONTROL_DELTA e40536035e0468911bfe3808605738e365edc728。source 为 3 hunk、70 增/13 删；INPUT 为 4 hunk；REQUEST 为 2 hunk。正反完整文本均相同。

pin/check/embedded/git/state/module_copy/module_change 的模块级名称与调用逐行核查，未见同名数组或变量覆盖；此项仍为静态阅读，不替代解释器执行。所有实际项目结论由 ROOT 原始终态、日志及回执给出。
