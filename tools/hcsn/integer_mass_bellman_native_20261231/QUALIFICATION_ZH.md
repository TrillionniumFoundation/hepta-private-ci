# 执行后资格状态

## 2026-12-31 输入校验修订

当前 raw.py 已采用独立完成的19项有限输入校验修复；具体变化、固定结果、旧/新源码身份见 [INPUT_GUARD_ADOPTION_20261231_ZH.md](INPUT_GUARD_ADOPTION_20261231_ZH.md)。以下526次结果仍属于原冻结runtime；其原raw.py保留于79313c58a6dddcc25b03d75fa4f9ce24b2ecb639不可变提交，未把19项资格改写成新native部署资格。

## 原526次冻结资格记录

本目录的 12 个冻结源码文件按实际资格字节发布，包含其历史 README/ABI 中编写时的未执行状态。源码没有在执行后改写。新增本页不参与原 runtime 身份。

固定协议 `6f9cbda08551089936c88dc579a9102af936d7647f341fe6a3fc23a1793934a8` 已完成一次真实 HIA 执行：6 次构建准入、480 次保留条件比较、8 次宽整数闭式输入、32 次原子拒绝，共 526 次。独立复核只读全部原件，核对 520 份回执、1,968 个节点和 1,480 条质量更新通过，未重跑数值调用。

完整身份、范围、失败历史、公开衍生证据及独立审阅位于：

- `research/integer_mass_bellman_native_qualification_20261231/`
- `research/integer_mass_bellman_native_root_review_20261231/`

范围为 K=1、两个终止动作、h≤3 的精确未量化整数 Bellman。它没有取得一般多状态、任意长 horizon、F32 量化表等价、真实任务质量或生产采纳资格。
