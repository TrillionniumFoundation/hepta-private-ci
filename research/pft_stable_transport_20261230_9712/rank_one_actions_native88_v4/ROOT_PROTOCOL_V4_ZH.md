# Native88 V4：固定供应标签集合修正与原科学实验

## 实际依据

V3 run53126076568 的全部52个对象哈希、3个类身份、packaging25.0依赖解析控制12项及前22个wheel元数据检查通过；第23个pydantic-core2.41.5在WHEEL_TAGS退出。随后只读诊断run53127314397取得原锁完整wheel与原WHEEL，实际标签为 `cp313-cp313-manylinux_2_17_x86_64.manylinux2014_x86_64`。其完整129B WHEEL的SHA为ed5c345919ed992bdefe25ebfeb439140cf7691b477ae8def52ee367d40956a2；旧检查只展开了文件名一侧。

V4修正该表示比较。文件名最后三轴和所有metadata Tag都交给相同、已锁定的packaging25.0 `parse_tag`，比较完整集合相等。没有删除平台标签、放松ABI、用当前系统兼容性筛掉差异、修改wheel锁或替换模型环境。metadata的原始文本、原始Tag、完整SHA和两侧展开集合在相等判断前保存；后续失败仍能读到实际差异。

官方依据：https://packaging.pypa.io/en/stable/tags.html 和 https://packaging.python.org/en/latest/specifications/binary-distribution-format/ 。实际固定wheel使用压缩metadata Tag，V4接受其展开后的有限集合语义，不把这一事实改写成逐条符合所有格式生产建议。

## 固定控制与执行范围

B继续使用66,469B、SHA29572ef2b1f17581046b3a2227d5c611fb25ec70ca1ba8554b24b0e69331a484的packaging25.0 wheel。完整wheel哈希先核，临时zipimport路径和所有packaging模块来源逐项绑定。旧12项依赖控制保留；新增12项标签控制为4个集合相等、4个不相等、4个有界输入拒绝。包括本次已观察到的压缩平台写法、三轴笛卡尔展开、interpreter/ABI/architecture变化、缺失平台、缺轴、空轴、非法字符和过大展开。

每条Tag最多512字符、32条原始Tag；三个轴各1至8个长度1至64的字词；单条笛卡尔规模不超过64、累计不同标签不超过256。只调用packaging25.0支持的单参数parse_tag，不调用较新版本才加入的参数。解析器属于实际执行的纯Python供应内容，因此large_file_content_executed=true；没有提前加载Torch或模型。B_GATE要求旧12控制和新12控制都通过。

本地准备仅作AST、YAML、源差异和完整SHA核对，没有执行新增解析控制或任何模型。新控制将在明确计入B成本的单次实际运行中执行。

## 科学合同保持

原16件science字节完全不变，原科学freeze SHA为3c4dbda3640d6d5d56f39fd243a32b5793e6fc197f524feda3df8e09d01aec46。24件owner供应输入中22件与V3相同。改变的是env_supply_worker的标签解析与失败前记录，以及actions_once的V4命名/身份和新增B_GATE。

仍是原12个分离rank-one补丁与原门控路由，88次forward、1136个正长度位置、6次完整76参数恢复、原7验收门，包含64条已曝光保留输入、4条实际3步递归输出。64条输入继续标为development，不能用它们产生新鲜总体泛化结论。原全局共享W1的0/64严格保留负结果照旧保留，不改变1/5000阈值。

原52对象335,617,260B、52正文GET/56HTTP-open上界、384MiB正文总cap、零owner自动重试与原始失败前缀留存合同不变。固定CPython3.13.18/Torch2.14.1+cpu/Transformers5.24.1、39个wheel和12个模型资产继续原锁。供应安装与600秒科学总预算分别计量。原subreaper/pidfd/wait4、单CPU、nice15、8GiB AS、磁盘观察、输出及ZIPcap保留。

## 新准入

只新namespace `pft971240-rankone-actions-native88-v4`，只新ADMISSION路径的一次push/run_attempt1。expected_before绑定30d4d4343b9307c660179ead34f2d846726d432a。原V1/V2/V3、原Colab/Kaggle/H的失败和UNKNOWN记录不重写、不重放。用户已授权实验和自动推送，此文件记录本轮具体执行范围。

目前是Root准入待执行；模型成功、完整科学成本和新原件完整性必须等实际终态才能登记。原始wheel诊断只关闭供应标签差异定位，不关闭权重编辑、真实多运营商去中心化效率或新鲜泛化等研究问题。
