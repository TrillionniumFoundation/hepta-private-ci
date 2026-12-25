# R2R1：兼容缺失包探测，保留目标框架禁止门

R2 的 33 件完整冻结包保持原样，且没有远端派发。V93 第一次准备仍是真实 failed/exit 2；它在下载阶段结束，尚未进入 pip 或 tokenizer。本修订不会把任何旧失败覆盖为成功。

## 静态发现

原 `NoTargetFrameworks.find_spec` 遇到 `accelerate` 等五个根名称，无条件抛出 ImportError。官方 Transformers `v4.57.3` 的 `import_utils.py` 在模块初始化阶段查询 accelerate 可用性；查询内部使用 `importlib.util.find_spec`，该位置不捕获保护器抛出的 ImportError。禁用 Torch/TF/Flax 的环境变量不跳过这条 accelerate 查询。因此，在固定的无框架环境中，原保护器也会把正常的“包不存在”探测变成导入失败。

本次只读来源是 [官方固定版本源码](https://github.com/huggingface/transformers/blob/v4.57.3/src/transformers/utils/import_utils.py)，完整文件 Git blob 为 `2bf0464dbf42d134a5b404e527c94364f62eca80`，实际保留前 220 行共 10,773 B，SHA-256 `a61316691edaad5c3fad444352d9f4c8041140e163f73885b6a271e8e37c1bda`。原 GitHub API 回执与节选私有保存。没有导入或执行该第三方文件，也尚未把节选与下载中的精确 wheel 成员作逐字比较。

## 唯一子程序改动

保留原五个禁止根：torch、tensorflow、jax、flax、accelerate。增加显式标准库 `importlib.machinery` 引用，并将 finder 改为：

1. 该根或其子模块已经在 `sys.modules`：拒绝。
2. 直接请求该根下的嵌套名称：拒绝，不解析或导入父包。
3. 标准 `PathFinder` 发现真实文件系统包：拒绝，loader 不执行。
4. 固定隔离环境里确实不存在的根包：返回 `None`，让正常可用性查询得到不存在。

main 函数 AST 完全相同：执行前后的 `sys.modules` 检查、严格19包安装身份、禁用 Torch/TF/Flax 环境、462 次固定 tokenizer 调用、完整输出和资源门均未改变。本保护器用于该固定隔离环境及正常标准导入链，不宣称对任意恶意第三方自定义导入器提供硬安全隔离。

八件 H 科学 worker、国家/别名、六格式、parent/E3/C82 参数、评分和 tokenizer_contract 原字不改。恢复 manager 也与最终 R2 的 `8dfd22fd…75b18` 逐字相同。新 spec/request 明确使用 R2R1 source 目录、环境目录和正常控制 key；R2 未执行不会计为环境尝试。若批准，累计只有一次已失败准备加一次新恢复，最多第一次 tokenizer 资格。

## 有限接口资格，尚未执行

`qualify_import_guard_once.py` 从上述新 worker AST 提取同一 class 和原两条 loaded-module 谓词，不执行 worker.main、不导入 Transformers/tokenizers 或任何目标框架。它只创建临时的惰性 Python 文件；这些文件的代码禁止执行。

八项固定测试覆盖：缺失五框架的真实 `find_spec` 查询正常返回 None；真实文件存在时拒绝；嵌套名拒绝；模拟已加载根和子模块拒绝；原前置、后置 loaded-module 门都拒绝五类根与嵌套；普通模块发现保持正常。模拟加载表从不写入真实 `sys.modules`。

该小资格约束为 CPU 2/3 秒、地址空间256 MiB、5秒 alarm、单输出256 KiB，读取新子程序前后两次共12,586 B。必须真实 exit 0、八项全部通过、完整原输出和源码前后身份一致；失败保留，不自动修复重跑。通过也不等于19包安装、真实 New32 分词或任何模型质量通过。

## 与运输恢复的关系

运输仍为 R2 固定两个后缀：23完整对象、8,388,608 B前缀、6,381,688 B缺失；最多2HEAD、2条件Range GET、两对象并发，没有全量回退或重试。570秒正常外层、540秒准备合作门、300秒网络合作门、240秒对象合作门、90秒socket不变。原失败成本继续累计；GPU H 仍需独立审阅，不随本修订自动获得执行授权。

旧 `bind_actual_tokenizer_admission.py` 绑定第一次失败 controller，继续保留且不执行。R2R1若真实成功，后继新 binder 将明确绑定 R2R1实际controller、spec、request、root review 和累计成本。
