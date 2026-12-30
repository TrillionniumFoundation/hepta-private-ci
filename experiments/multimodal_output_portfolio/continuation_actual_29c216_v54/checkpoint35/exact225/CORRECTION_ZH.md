# v1r1 序列化比较修复

原任务 1a2c4be12d6-49c7-1c1b0 的原 checker 实际返回 passed=true：44 anchors、1936 pairs、71762 assertions；外层最终 exit1。完整35成员ZIP及真实异常保留，原任务不改为成功。

唯一功能比较修复：RUN_FUNCTIONAL.py 原先将 JSON 读回的 dict/list 与含嵌套 tuple 的 Python return 直接相等比较。原 descriptor 的 weights_decimal、threshold_u64le_hex、atom_signs 使用 tuple；JSON 按规范保存为 array，读回为 list。现在两侧先经过相同的明确 JSON 数据模型再比较：H.parse(result_raw)==H.parse(H.encode(ret))。没有转换数值精度、丢弃字段或放松任何数学、来源、完整cases、资源和归档条件。

原 sampler 2dd38ba3890e711d9d4c2dbf7594394227b9b9f413e2bff7b9056b4d0a0e32ed、checker bdcad73dafe070337f6b74e6ebcfd99d4c1335d4c47f121b64b5fc37635ba842 原字保持。r1使用新的owned命名空间和唯一normal key，之后由根明确运行；这不是对旧key自动重试或改写旧原件。完整数学功能矩阵保持不变。

独立同行已静读确认该修复，并复核 saved_relations.normal/verify/cases 和 READ_SAVED 不存在同类 tuple/list 比较。实际重新执行结果和独立保存检查另行保留，本文不预填成功。
