function checkJemallocFixtures(fixtures, pythonSource, pinText) {
  const req = [["abort_conf","true"],["confirm_conf","true"],["narenas","1"],["retain","false"]];
  const conf = req.map(x=>x.join(":")).join(",");
  const labels = ["string specified via --with-malloc-conf",
    "string pointed to by the global variable malloc_conf",
    '"name" of the file referenced by the symbolic link named /etc/malloc.conf',
    "value of the environment variable MALLOC_CONF",
    "string pointed to by the global variable malloc_conf_2_conf_harder"];
  function parse(raw, isBytes=true) {
    if (!isBytes || raw.length>1048576 || raw.includes("\0")) throw Error("whole log bound/type");
    let source=0, next=1, blocks=0, sources=0, options=0, envIndex=0, effective={};
    const lines=raw.split("\n");
    for (let i=0;i<lines.length;i++) {
      let line=lines[i];
      if(i===lines.length-1 && line==="") continue;
      if(!line.includes("<jemalloc>:")) {
        if(source!==0) throw Error("interrupted startup");
        continue;
      }
      if(!line.startsWith("<jemalloc>:") || i===lines.length-1 ||
         [...line].some(c=>c.charCodeAt(0)<32 || c.charCodeAt(0)>126))
        throw Error("fixed printable complete diagnostic line");
      const header="<jemalloc>: malloc_conf #";
      if(line.startsWith(header)) {
        const tail=line.slice(header.length), ordinal=Number(tail[0]);
        if(!Number.isInteger(ordinal)||ordinal<1||ordinal>5||ordinal!==next)
          throw Error("five sequential sources");
        const prefix=header+ordinal+" ("+labels[ordinal-1]+'): "';
        if(!line.startsWith(prefix)||line.length<=prefix.length||!line.endsWith('"')) throw Error("source label");
        const value=line.slice(prefix.length,-1);
        if(ordinal===1) { effective={};envIndex=0; }
        if(ordinal===4&&value!==conf) throw Error("whole environment literal");
        sources++;
        if(ordinal===5) {
          if(value!==""||envIndex!==4||req.some(([k,v])=>effective[k]!==v))
            throw Error("empty final source and four settings");
          blocks++;source=0;next=1;
        } else { source=ordinal;next=ordinal+1; }
        continue;
      }
      const setter="<jemalloc>: -- Set conf value: ";
      if(!line.startsWith(setter)||source===0) throw Error("known in-block option line");
      const tail=line.slice(setter.length), colon=tail.indexOf(":");
      if(colon<1) throw Error("option separator");
      const key=tail.slice(0,colon), value=tail.slice(colon+1);
      if(!/^[A-Za-z_][A-Za-z0-9_]*$/.test(key)) throw Error("option key grammar");
      if(source===4) {
        if(envIndex>=4||req[envIndex][0]!==key||req[envIndex][1]!==value)
          throw Error("ordered fixed environment settings");
        envIndex++;
      }
      if(req.some(x=>x[0]===key)) effective[key]=value;
      options++;
    }
    if(source!==0||blocks===0) throw Error("complete nonempty block set");
    return {blocks,sources,options};
  }
  const checks=[];
  function check(name, ok, observed) {
    checks.push({name,pass:!!ok,...(observed===undefined?{}:{observed})});
    if(!ok) throw Error(name);
  }
  check("whole Python parser source pin",JSON.stringify(pinText(pythonSource))===
    JSON.stringify(fixtures.source_pin));
  check("literal environment string",fixtures.literal_MALLOC_CONF===conf);
  for(const f of fixtures.cases) {
    const raw=f.input_kind==="repeat_ascii"?f.character.repeat(f.repeat):f.raw_text;
    if(f.input_pin) check(f.name+": whole fixture identity",
      JSON.stringify(pinText(raw))===JSON.stringify(f.input_pin));
    let accepted=false, parsed=null, rejection=null;
    try { parsed=parse(raw,f.input_kind!=="python_str");accepted=true; }
    catch(e) { rejection=String(e.message); }
    check(f.name+": grammar decision",accepted===f.expected_pass,
      {accepted,parsed,rejection});
    if(accepted) {
      check(f.name+": exact block count",parsed.blocks===f.expected_blocks);
      check(f.name+": exact option count",parsed.options===f.expected_options);
      check(f.name+": all five sources each block",parsed.sources===5*parsed.blocks);
    }
  }
  check("declared case count",fixtures.case_count===fixtures.cases.length);
  check("declared positive count",fixtures.positive_count===fixtures.cases.filter(x=>x.expected_pass).length);
  check("declared negative count",fixtures.negative_count===fixtures.cases.filter(x=>!x.expected_pass).length);
  return {schema:"CE01.jemalloc-independent-JS-grammar-fixture-check.v1",
    scope:"Pure JavaScript independently tokenized confirmation grammar; not Python execution, compiler admission, CE method result or native success",
    python_source:pinText(pythonSource),fixture_payload:pinText(JSON.stringify(fixtures,null,2)+"\n"),
    checks:checks.length,all_passed:checks.every(x=>x.pass),case_count:fixtures.cases.length,
    positive_cases:fixtures.positive_count,negative_cases:fixtures.negative_count,rows:checks};
}