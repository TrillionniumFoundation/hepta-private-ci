# 虚拟 Torch 模块来源修复：SOURCE ONLY 验收计划

## 固定范围

本候选只修改 loaded_closure.py，基于失败归档中的 SHA 33d5a85050ffc0f99b3bda2752d976d2fe2a26a9f05b6a78da824d82f16831d9。
旧源码、首次失败、模块快照和全部已付成本保留。未执行本候选、单元例、Torch 导入、ABI 或模型；不能据此宣称下一真实请求已可完成。
当前 official wheel 是 torch 2.14.1+cu130，完整 554620639 字节 SHA 3a78ea0a4d6605c1e351b33ab8aabe44ddb815239cec00cc6f85555d26c0a5a5，不能用仅版本号替代其身份。
只增加 torch.ops 与 torch.classes 两项虚拟对象合同。torch.ops.*、higher_order、任意别名或缺失路径不自动获准。

## 修复前置

- 原 preimport 全 RECORD、官方来源、source freeze、no-site、环境、GPU、时间和资源门全部保留。
- 真实 owner 必须是 torch._ops / torch._classes；对象必须同时是 sys.modules 对应项、torch 的对应属性及 owner 的导出实例。
- class 必须是 owner 的精确 _Ops / _Classes，直接继承 ModuleType；限定 class module、qualname、对象 name 和 sentinel。
- torch 入口及 owner 的绝对实际路径仍调用原 _loaded，必须在 known 中 owner=torch 且匹配本次全 wheel 与固定官方 Git 相同的三份字节。
- 重复 observation 必须保持同一实例与同一来源记录；记录写入现有 observation 容量门。实际 native 映射、device 与 close 哈希门不改。
- 不修改任何 __file__、sys.modules 或原包，不创建 sentinel 文件，不把相对路径改为 cwd 搜索；未知来源继续拒绝。
- 这仍是原可信解释器/进程内官方代码的来源检查，不构成对抗任意内存篡改的证明。

## 后继静态核对

核原 _loaded、distribution、preimport_native、native maps、_write_diagnostic、_record_module_rejection 的 AST 未变；候选修改仅限 import/constants、三个状态接线方法及新增专用方法。
全 worker、native_abi、torch_overlay、torch_wire、official_wheels、费用/期限配置保持原字节。新的部署 SOURCE_FREEZE/publication 必须绑定修订 loaded_closure，不覆盖旧冻结输入。
语法检查只用 ast.parse；本阶段没有候选 import。

## 预声明有限测试（尚未执行）

test_virtual_modules.py 固定 18 项：ops_valid、classes_valid、same_object_repeat；以及 sys_modules_collision、parent_attribute_collision、owner_attribute_collision、wrong_alias_type、wrong_class_module、wrong_instance_name、wrong_class_sentinel、wrong_observed_filename、relative_owner_file、owner_file_tampered、owner_not_official、replacement_between_observations、parent_file_tampered、owner_module_missing、unknown_missing_file。
预期 3 接受、15 拒绝。最后一项调用原 generic _loaded 并要求保留 FileNotFoundError。
测试使用原三份 pinned 官方源码字节作文件 fixture，但只创建合成 ModuleType 对象；AST 提取两个候选方法，普通文件来源验证器用有明确作用域的 stub。不会 import Torch、运行其源码、调用 native 或模型。
每项保存完整记录；首个非预期结果写 FIRST_FAILURE 和已完成记录，原阈值无浮点容差，不自动重跑。输出与源码分离；父调用者须保存真实退出和完整双流。
建议固定 stdlib Python 的单次 30 秒/256 MiB/CPU100/nice10，由根完成源码审阅发布后决定执行。此测试不能证明完整 LoadedClosure 观察通过，更不能替代新 worker 中真实依赖、ABI、checkpoint 与文本资格。
只有新的真实进程可验证实际 Torch 的对象关系；若它又拒绝，应保留其第一拒绝，不把本候选推测写成成功。
