# Root 单次交接

1. 核定新 fixed recovery 的真实成功外层终态。只使用新恢复的两个384B原 payload，分别命中 FIELD_ROLE_IDENTITIES 的旧哈希。旧运行记录缺失状态不变。
2. 六 inputs：原 StageA ZIP、旧 actual48 ZIP、两 payload、新恢复 RESULT 与外层回执。两个 ZIP 已存在/可从私有 Library 正常取回，禁止公开 Git 上传。输入描述由 Root 对实际文件填写；前四固定哈希已硬编码，后两由最终 review 完整原字绑定。
3. 把 source/stage_package_once.py 原字 create-only 写在独立 helper 路径。用正常 H 仅一次运行 STAGING_ROOT_ONLY；stdin 只包含公开源ZIP与私有输入描述符，不内嵌私有数据。源码 ZIP 所有成员必须为 S_IFREG|0600，精确等于 SOURCE_FREEZE files 加 freeze 本身。
4. stage 输出 package/INPUT_FREEZE.json。按 RUNTIME_METADATA_ROOT_ONLY 唯一核当前已固定原 ROG Python/NumPy；只哈希原3503运行时文件、元数据与源 AST，不加载数组。缺失/变化如实失败，不自动换环境或放宽版本。
5. Root 核实际 metadata 后，把 ENVIRONMENT.json 按原 runtime 全字段复制为 RUNTIME_ADMISSION.json，仅新 schema/qualified/Root资格声明，绑定其最终SHA。独立 source review 与 Root 最终 FINAL_SOURCE_REVIEW 同时绑定 SF、IF、runtime 和新恢复成功证据；执行配置指定这些 exactSHA。模板 false 不能用于科学。
6. Root 只派一次 SCIENCE_ROOT_ONLY。worker 只调用 original C.score，不调用原 C.summarize/load_schedule、任何过滤器、训练或生成器。失败/UNKNOWN 只观察原身份，不重试。
7. 返回完整 private namespace/全输入/源/metadata/实际table/terminal/外层provider回执。完整包的最终上传/Library保管属于随后 byte-only custody，原 owner 不凭内部0声称外部成功。公开只 source、hash、curated totals，不能公开逐行 label/feature/candidate 数组。

已审云路由 NumPy 与本原 NumPy2.3.5 不同；这次按原环境 ROG 回退，不改 profile，不把私有输入伪装 public source。若未来另做云版本，须独立新环境协议，不与本轮原字 parity 混用。

统计界限：8字段/5632读取；TRAIN384按各354/30和原roles，64旧流每族16独立pair。全部score先seal，标签后评价。所有负差异、不满足保护的实际动作、bit-parity不一致均原样保存；没有候选选择反馈。
