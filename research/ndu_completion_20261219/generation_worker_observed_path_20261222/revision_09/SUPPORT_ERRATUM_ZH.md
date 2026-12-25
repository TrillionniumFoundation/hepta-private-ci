# v9 支持元数据勘误：SOURCE_SELECTION 文件身份与选中树计数分开

仅追加本勘误和 ACTUAL_INPUT_ORIGINS.corrected.json；原运行62件、SOURCE_FREEZE、MATERIALIZATION_MAP、REQUESTS、SOURCE_MANIFEST及DELIVERY_INDEX全部保留原字节。

原支持文件 ACTUAL_INPUT_ORIGINS.json：blob 9c4807f5875feeab3a3c84a916eda91fb2141e4b，6488 B，SHA256 47219f470fda46a6b71583116e75a5702915d5d4736b661761abdc65e7cb1d6d。
修正副本：blob 54ccbd56ba58e8e82546b2520ad58f5bf8bd9620，6524 B，SHA256 dbc1dc2629f3eca85e43d02f9b12f96ab9c925723a8e614c8b32232f70646cc5。

原 original_actual_source_selection.bytes 错写110200544，原因是同一对象中的选中树总字节数覆盖文件pin字节数。准确字段为 bytes=769，selected_files=10451，selected_bytes=110200544。原SHA256及Git blob指向的SOURCE_SELECTION内容未改变；helper、freeze、map、SOURCE_BINDINGS一直是正确769字节，没有运行接线替换。

冻结总索引仍为 f90f0d240b913df71d8b812ab66f3e721d78e942 / 33f776301a65e50f1438a08f765aded94dffb7c8d2177df3e6f1c834a21be575；其原错误支持文件身份继续保存，Root将两件勘误与原包共同发表。冻结MF仍37164920fcbd52cd8f59800094c69289a1ba3cde；freeze仍215b762d22652db680646bed6c6cda97ef6111a8 / 2feb29a192de951df3e9d71d637cd369cf6e4eeb011d48e3d48be40f86512e54。

下列零模糊补丁已正向/反向逐字核同，只生成本修正副本，不应用覆盖原件。实际执行、主机/ref写入均为0；v8仍6/40失败，v9仍未执行。

```diff
--- a/ACTUAL_INPUT_ORIGINS.json
+++ b/ACTUAL_INPUT_ORIGINS.corrected.json
@@ -21,7 +21,7 @@
   },
   "original_actual_source_selection": {
     "native_path": "/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/source_v1/SOURCE_SELECTION.json",
+    "bytes": 769,
-    "bytes": 110200544,
     "sha256": "7507375948b2bcf04070ae77599ec71c0b5748bc251bb1599bbc73c8d5ca40a4",
     "blob": "902b593c80b8ef1af2df7946adce9b16caa6ef63",
     "prior_source_before_join_required": true,
@@ -29,7 +29,8 @@
       ".cargo",
       "codex-rs"
     ],
+    "selected_files": 10451,
+    "selected_bytes": 110200544
-    "files": 10451
   },
   "retained_actual": {
     "root": "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v8",
```
