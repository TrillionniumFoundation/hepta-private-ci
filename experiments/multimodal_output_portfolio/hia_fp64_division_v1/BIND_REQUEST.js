// Pure text binding only. sha256 accepts UTF-8 bytes; utf8 returns those bytes.
// No tool, file, compiler, oracle or native operation occurs here.
function bindFp64DivisionRequest(files, sha256, utf8) {
  function fail(message) { throw new Error(message); }
  function get(name) {
    const value=files[name];
    if(typeof value!=="string") fail("missing source: "+name);
    return value;
  }
  function stable(value) {
    if(Array.isArray(value)) return value.map(stable);
    if(value && typeof value==="object") {
      const result={};
      for(const key of Object.keys(value).sort()) result[key]=stable(value[key]);
      return result;
    }
    return value;
  }
  function wire(value) { return JSON.stringify(stable(value))+"\n"; }
  function pin(text) { const bytes=utf8(text); return {bytes:bytes.length,sha256:sha256(bytes)}; }
  function same(actual,expected) {
    if(actual.bytes!==expected.bytes || actual.sha256!==expected.sha256) fail("wire pin mismatch");
  }
  const sourceText=get("SOURCE_FREEZE.json"), freeze=JSON.parse(sourceText);
  if(freeze.files.length!==68) fail("source count changed");
  const seen=new Set();
  const inputs=freeze.files.map(row=>{
    if(seen.has(row.filename)) fail("duplicate source");
    seen.add(row.filename);
    const content=get(row.filename); same(pin(content),row);
    return {filename:row.filename,content};
  });
  const payload=wire({schema:"ndu.hia-fp64-division.payload.v1",
                      source_freeze_text:sourceText,files:inputs});
  const expected=JSON.parse(get("EXACT_REQUEST_PINS.json"));
  same(pin(sourceText),expected.source_freeze);
  same(pin(get("BOOTSTRAP.py")),expected.bootstrap);
  same(pin(payload),expected.payload);
  if(utf8(payload).length>1048576) fail("stdin limit");
  const request=JSON.parse(get("REQUEST_TEMPLATE.json"));
  if(request.stdin!==null || request.args[4]!==null) fail("template already bound");
  request.stdin=payload;
  request.args[4]=get("BOOTSTRAP.py");
  const requestText=wire(request);
  same(pin(requestText),expected.request);
  return {request,request_json:requestText,payload_json:payload,pins:expected};
}
