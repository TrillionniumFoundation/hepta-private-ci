# HIA 精确二进制 I/S 渲染器 V2

本目录保存已通过独立源码审阅与 ROOT 接受的 HIA V2 原件。当前状态是源码、数学与接口接受；本目录不声明 HIA 编译、VM、native 或有限运行资格已经通过。

## 原件与接线

原交付包含 18 件文件，共 200,278 字节。七个已审源码组逐字拼接为完整程序，单组最多 254 行。完整程序、拼接规则、V2 契约、独立审阅、ROOT 接受及 V1 历史均保持原字节。

- `program/groups/`：七个已审源码组。
- `program/exact_dyadic_is_renderer_v2.hia`：完整拼接结果。
- `ASSEMBLY_RECIPE_V2.json`：拼接次序、分隔符与身份。
- `CONTRACT_V2_ZH.md`：本版本接口与成功条件。
- `peer/` 与 `ROOT_SOURCE_ACCEPTANCE_V2.json`：独立源码审阅与 ROOT 接受。
- `history/`：保留的 V1 程序与契约。
- `SOURCE_PACKET_V2.json`：原始 18 件完整交付载体。
- `PUBLICATION_MAP_V1.json`：原件路径、长度与身份映射。

## 验证范围

源码接受记录说明了精确舍入、完整向量误差、缓冲区写入与静态 VM 计数的条件。后续有限验证仍须冻结具体输入、独立整数预期结果、完整返回字节、实际工具身份和资源预算；reference 与 native 的实际调用均须计费。详见 [ROOT 源码接受](ROOT_SOURCE_ACCEPTANCE_V2.json)。

已接受的 Python Renderer 原 6 项测试属于另一个已冻结实现，不能替代本 HIA 源码的实际验证。checked-release 不可用的历史观察与普通有限执行许可分别保留；本目录不声明生产采用、全局 native refinement、真实 bank 组合、自然多模态质量或 NDU 净收益已经闭合。

此次发布仅逐字保存原件和记录身份，没有执行编译器、候选、参考、模型或 native，也没有更改原 owner 配置。
