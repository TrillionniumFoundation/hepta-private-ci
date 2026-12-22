function checkScanPublishSource(changes,test,oldFunction,newFunction,pairs,pinText){
 let checks=0;const need=(c,m)=>{checks++;if(!c)throw Error(m);};
 need(changes.length===6,"six actual source sites");
 const prefix="research/wsp_scan_backprop_comparison_20261221_a467/";
 for(const r of changes){
  need(pinText(r.before).git_blob===r.before_sha,"original source identity");
  need(r.before.split(oldFunction).length===2,"one original save definition");
  need(r.before.replace(oldFunction,newFunction)===r.after,"only save changes");
  need(r.after.split(newFunction).length===2&&!r.after.includes(oldFunction),"one replacement");
 }
 for(const[b,bs,g,gs]of pairs){
  const body=changes.find(r=>r.path===prefix+b),entry=changes.find(r=>r.path===prefix+g);
  need(body.before_sha===bs&&entry.before_sha===gs,"pair original pins");
  need(entry.before.endsWith(body.before)&&entry.after.endsWith(body.after),"actual generated suffix");
  need(entry.before.slice(0,-body.before.length)===entry.after.slice(0,-body.after.length),"frozen literal prefix unchanged");
 }
 need(newFunction.indexOf("stream.flush()")<newFunction.indexOf("os.fsync("),"flush before fsync");
 need(newFunction.indexOf("os.fsync(")<newFunction.indexOf("os.link(temporary, path)"),"complete synchronized temporary before publication");
 need(newFunction.indexOf("os.link(temporary, path)")<newFunction.indexOf("temporary.unlink()"),"unlink after link");
 need(!newFunction.includes(".replace(")&&!newFunction.includes("os.rename("),"no overwrite publication primitive");
 need(test.includes('exec(compile(selected, "<pinned actual writer definitions>", "exec"), namespace)'),"actual writer AST compiled");
 need(test.includes('exec(compile(wrapper, "<pinned actual reader prefix>", "exec"), namespace)'),"actual reader AST compiled");
 need(test.includes('ast.dump(actual, include_attributes=False) != ast.dump(expected, include_attributes=False)'),"exact reader prefix bound");
 need(test.includes('writer_release.set()')&&test.includes('writer_thread.join(5.0)')&&test.includes('reader_thread.join(5.0)'),"bounded unit thread cleanup");
 need(test.includes('not isinstance(error, json.JSONDecodeError) or early != b"" or not early_exists'),"specific old semantic witness");
 need(test.includes('self.assertRaises(FileExistsError)')&&test.includes('self.assertEqual(path.read_bytes(), original)'),"no overwrite test");
 need(test.includes("read_pinned(row)")&&test.includes('read_pinned(manifest["reader"])'),"whole actual source pins");
 const ids=[...test.matchAll(/^    def (test_[a-z_]+)\(self\):$/gm)].map(x=>x[1]);
 need(JSON.stringify(ids)===JSON.stringify(["test_serial_roundtrip","test_existing_target_is_never_replaced","test_reader_never_observes_unpublished_json"]),"three behavior methods");
 return{schema:"hepta.R21.SCAN-PUBLISH-01.source-check.v1",checks,changed_actual_sources:6,unchanged_generated_prefixes:3,behavior_test_methods:ids,
  native_tests:0,Python_compile_executed:false,models_executed:0,refs_changed:false,
  scope:"Source integrity and protocol ordering only; source tests await real native execution."};
}
