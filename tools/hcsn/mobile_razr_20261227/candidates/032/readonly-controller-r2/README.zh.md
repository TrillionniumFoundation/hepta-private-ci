# 032 固定无线只读控制器（HOST 已验证，手机尚未执行）

此目录接到已签名的 568766032 / 0.568766032.0-hcsn-local-bg。它只允许在独立 Hepta 虚拟屏中选择工作资料应用、请求一次后台首页观察、停止/清理该原请求和释放外层 helper。它没有模型 Start，也不允许目标 App 输入；14 个 eligible 包仍全部是 NOT_RUN，不能视为购物、航班、备忘录业务通过。

## 执行前置

1. Root 先核验原 Calculator030 的实际最终 ARCHIVE-RESULT，完成并验收 030→032 安装。这里没有代替该回收 proof。
2. 固定无线 endpoint 是 192.168.0.3:45001；硬件 serial 必须为 ZY22LS7WZT，boot 必须为 bb5a93d4-42c9-4b5c-98fa-b56646967ade。没有自动 connect、pair、USB fallback 或新 boot 采纳。
3. 每个新目标使用 source-r2/sessions 下的新目录。不能载入 030/031 state，也不能复用已派发 Open 的 once。
4. 原全局 operation lock、NPU UNKNOWN-CLEANUP latch、实际 APK/UID、物理屏前后、busy/完整进程 census 和原截止时间仍逐次生效。原 notification typed-tail 分类器和 32768 上限逐字保留；历史应急 inline payload 通知仍在时，原拒绝必须保留。
5. 所有手机操作仅由 Root 执行。下面是供其审核的命令，不表示本包曾执行这些动作。

## Calculator 新会话

首次建立独立 helper（只在安装及新鲜 idle 验收后）：

~~~sh
python3 -B /home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/readonly_controller032.py create \
  --session /home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/sessions/readonly032-calculator-r1 \
  --dex /home/qq/hepta-razr-daf91a-20261231/release022/controller568766026-r1/controller/probe.dex \
  --target-package com.motorola.cn.calculator
~~~

查看该原 helper 的当前画面：

~~~sh
python3 -B /home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/readonly_controller032.py capture \
  --session /home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/sessions/readonly032-calculator-r1
~~~

选择、Open、停止或清理都必须用该次 capture 输出的真实 inspection 路径、frame SHA、可见精确按钮文本及坐标；不能填造示例 inspection 或复用旧画面。可用命令只有 create/capture/tap/scroll-main/scroll-apps/release。没有 --start-task、--owner-task-ui、--target-user 或绕过许可参数。内层原请求已被实际确认退出后，再调用相同 session 的 release。

## 无线修改的范围

硬件 serial 与 endpoint 分开固定。原 shell 字节保持，原 per-command serial/boot 守卫保持；原只读 cohort 使用其冻结的内嵌守卫。唯一非 shell 传输是已核 SHA 的 111940 B helper DEX push，前后身份核验与原单次 push 共用原来的 20 秒预算，超时或未知结果不重试。输入 ACK、1.5 秒最后输入门、helper 25 秒创建回执、90 秒内层只读 lease、外层 900 秒上限及清理门均未增加。

## 真实 HOST 资格

- 原只读状态、UI、继承守卫及恢复规则：190 checks /139 expected refusals。
- 实际旧 v2 二进制 scope/once/terminal parser：68/56。
- 固定无线 source、原 helper 字节及单次上传期限/失败行为：48/29。
- 合计 306 checks /224 expected refusals；phone/ADB/subprocess/production mutex 操作均 0。
- r1 在 HOST helper push 测试中发现 argv 长度/目的索引写错；r2 仅改这两个索引。r1 源及失败结果保留，未接触手机。

这些资格验证源与 fixture，不是手机能力或回收完成证明。严格 terminal 仍由生产 consumer 读取；032 新错误证据 sidecar 不授予任何输入/清理权限。

## 源码与复现依赖

首次生成脚本是 prepare_readonly032_r1.py，读取已冻结 030 factory/source index、027 cohort1 baseline、真实 032 functional gate/完整 build/sign 原件以及 030 只读入口和清单；之后 prepare_readonly_r2.py 应用两个精确 argv 修正。run_qualification_r2.py 只运行三份 HOST 资格。

所有生成器使用固定 canonical 路径并拒绝覆盖现有输出。归档含最终 runtime closure、source、实际 factory proof 和资格原件；SOURCE-DELIVERY*.json / runtime-base-r1/RESULT.json 给出全部外部输入 SHA。实际 APK、签名/ABI大原件、原 helper DEX、Android 工具链及 030 frozen source根不重复拷贝进这个源件包，必须按列明原路径/字节 pins 保留。不能把 relocation 后的不同字节冒充本次原件。
