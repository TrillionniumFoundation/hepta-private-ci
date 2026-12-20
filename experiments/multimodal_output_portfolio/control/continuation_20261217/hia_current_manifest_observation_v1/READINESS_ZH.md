# HIA 接入的实际入口与 NDU 工作范围

## 当前观察

本轮普通 `hia_describe(section="manifest", max_bytes=8192)` 返回 `HIA_OBSERVATION_UNAVAILABLE`，并指向原 durable job `1a1be0a6eb4-138b0-7f7`。随后对同一 host/job 的普通 process_status 返回正常终态：exit 127，配置指向的 Python 可执行文件不存在；普通 process_read 返回两个空日志。描述接口自身的 UNKNOWN 原响应和正常任务终态均完整保留在 ROOT_ORIGINALS.json，未用其中一个覆盖另一个。

这个结果没有取得可用的新 manifest。它也不证明任何 HIA NDU 数值内核运行过。原独立 Q16 作业 `1a2948b4485-d253-393` 的两次原身份读取仍返回 FileNotFoundError；该作业保持未观测，未退休、换键或重放。详见 Q16_ORIGINAL_REOBSERVATION.json。

## 已核对的源码联系

对 hepta-runtime 当前观察到的 main `818d86257d05f859e81ceff25f2f86e8f78e9d4c`，正常取得 `src/mcp/hia_provider.rs`，blob `014d520054efd613d07b7a90f9bfb79c4729856f`。这里只阅读全文中的相关调用块：prepare_request、ProcessStartParams 构造、原任务绑定及 observation_unavailable。该源码的 process_params 使用已配置的 `profile.python_executable`；readonly 请求仍绑定配置和请求身份。源码版本与当前安装二进制是否同一版本，尚未核实。此项阅读不计入 hepta-private-ci 全仓源码覆盖。

下一项部署修复应从安装清单、已选 worker/profile 与真实可执行文件的版本一致性着手，沿项目正常发布流程恢复入口及回滚记录。当前材料没有授权改变原 job 身份、跳过输出核验、替换已固定 profile 或将未知作业认作成功；本轮没有实施这些动作，也没有更改任何部署配置。

## 在多模态 NDU 方法中的职责

HIA 可承载明确数值语义的小型控制内核：有界概率分配、局部均值与方差、隐式标量逆解、固定点上下界、有限状态推进，以及已经支持的机器目标上的直接执行。数学部分已经分别记录了正值原区间和有号区间的条件；有号 Q16 中间整数范围必须按独立推导实现，不能沿用正值代码而假定不溢出。

全参数训练还需要张量运算、VJP/伴随、完整参数字节、实际 codec 反馈和共享参数约束。是否由 HIA 承担这些工作，应以可读的当前语言/后端契约、实际目标功能与同任务性能结果决定。当前实际全参数实验由已记录的 CPU/Torch 路径完成；没有 HIA 全参数训练或性能优势的实测结论。

HIA 执行语义与 NDU 优化目标各有验收条件。NDU 仍须证明所用状态、目标、动态约束与控制类对应；native 内核仍须在原输入、固定精度和真实部署版本上通过功能验证。本次入口观察补充了一个具体部署阻断，并未改变已完成实验的参数、媒体或采用结果。
