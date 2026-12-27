"use strict";
// Source authoring only. This file constructs Core JSON; it never verifies,
// compiles, links, loads, or executes the candidate.
function exactJson(value, indent = 0) {
  if (typeof value === "bigint") return value.toString();
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  const pad = "  ".repeat(indent), next = "  ".repeat(indent + 1);
  if (Array.isArray(value)) {
    return value.length ? "[\n" + value.map(x => next + exactJson(x, indent + 1)).join(",\n") + "\n" + pad + "]" : "[]";
  }
  const keys = Object.keys(value);
  return keys.length ? "{\n" + keys.map(k => next + JSON.stringify(k) + ": " + exactJson(value[k], indent + 1)).join(",\n") + "\n" + pad + "}" : "{}";
}
function buildActorCore() {
  const Q = 1n << 24n, SIGN = 1n << 63n;
  const makeBlock = (id, fields) => ({
    id, params: fields.map(([name, type]) => ({name: id + "_" + name, type})),
    ops: [], term: null
  });
  const names = b => b.params.map(p => p.name);
  const vars = b => Object.fromEntries(b.params.map(p => [p.name.slice(b.id.length + 1), p.name]));
  function emit(b, code, args, types, tag, attrs = {}) {
    const ts = Array.isArray(types) ? types : [types];
    const out = ts.map((type, i) => ({name: b.id + "_" + tag + "_" + b.ops.length + "_" + i, type}));
    b.ops.push({op: code, args, out, attrs});
    return Array.isArray(types) ? out.map(p => p.name) : out[0].name;
  }
  const constant = (b, value, type = "u64") => emit(b, "const", [], type, "constant", {value});
  const calc = (b, code, a, d, type = "u64") => emit(b, code, [a, d], type, "value");
  const cmp = (b, relation, a, d) => calc(b, "compare." + relation, a, d, "bool");
  const choose = (b, condition, yes, no, type = "u64") => emit(b, "select", [condition, yes, no], type, "selected");
  const land = (b, a, d) => calc(b, "bool.and", a, d, "bool");
  const lor = (b, a, d) => calc(b, "bool.or", a, d, "bool");
  const all = (b, values) => values.reduce((a, d) => land(b, a, d));
  const edge = (target, args) => ({target: target.id, args});
  const jump = (b, target, args) => { b.term = {op: "jump", ...edge(target, args)}; };
  const branch = (b, condition, yes, yesArgs, no, noArgs) => {
    b.term = {op: "branch", cond: condition, then: edge(yes, yesArgs), else: edge(no, noArgs)};
  };
  const ret = (b, values) => { b.term = {op: "ret", values}; };
  const load = (b, view, offset) => emit(b, "buffer.load.u64.le", [view, offset], "u64", "word");
  function decode(b, word) {
    const zero = constant(b, 0), sign = constant(b, SIGN);
    const negative = cmp(b, "ge", word, sign);
    const negated = calc(b, "int.sub.wrap", zero, word);
    return {negative, magnitude: choose(b, negative, negated, word)};
  }
  function encode(b, magnitude, negative) {
    const negativeWord = calc(b, "int.sub.wrap", constant(b, 0), magnitude);
    return choose(b, negative, negativeWord, magnitude);
  }
  function roundDifference(b, positive, negative) {
    const isNegative = cmp(b, "lt", positive, negative);
    const high = choose(b, isNegative, negative, positive);
    const low = choose(b, isNegative, positive, negative);
    const magnitude = calc(b, "int.sub.checked", high, low);
    const quotient = calc(b, "int.shr.checked", magnitude, constant(b, 24));
    const remainder = calc(b, "bit.and", magnitude, constant(b, Q - 1n));
    const half = constant(b, Q / 2n), one = constant(b, 1), zero = constant(b, 0);
    const oddWord = calc(b, "bit.and", quotient, one);
    const odd = cmp(b, "ne", oddWord, zero);
    const above = cmp(b, "gt", remainder, half);
    const tiedOdd = land(b, cmp(b, "eq", remainder, half), odd);
    const increment = choose(b, lor(b, above, tiedOdd), one, zero);
    const rounded = calc(b, "int.add.checked", quotient, increment);
    return encode(b, rounded, isNegative);
  }

  const dotArgs = [["row","readbuf"],["coeff","readbuf"],["rp","usize"],["wp","usize"],["remaining","usize"],["limit","u64"],["bias","u64"]];
  const loopArgs = [["row","readbuf"],["coeff","readbuf"],["rp","usize"],["wp","usize"],["remaining","usize"],["limit","u64"],["l1","u64"],["positive","u64"],["negative","u64"]];
  const de = makeBlock("dot_entry", dotArgs);
  const di = makeBlock("dot_init", dotArgs.slice(0,6).concat([["biasmag","u64"],["biasneg","bool"]]));
  const dl = makeBlock("dot_loop", loopArgs);
  const db = makeBlock("dot_body", loopArgs);
  const da = makeBlock("dot_accumulate", loopArgs.concat([["xmag","u64"],["wmag","u64"],["productneg","bool"]]));
  const df = makeBlock("dot_finish", [["positive","u64"],["negative","u64"]]);
  const dx = makeBlock("dot_bad", []);
  {
    const v = vars(de), bias = decode(de, v.bias);
    const okay = cmp(de, "le", bias.magnitude, constant(de, Q / 8n));
    branch(de, okay, di, names(de).slice(0,6).concat([bias.magnitude,bias.negative]), dx, []);
  }
  {
    const v = vars(di), zero = constant(di, 0);
    const scaled = calc(di, "int.mul.checked", v.biasmag, constant(di, Q));
    const positive = choose(di, v.biasneg, zero, scaled);
    const negative = choose(di, v.biasneg, scaled, zero);
    jump(di, dl, names(di).slice(0,6).concat([zero,positive,negative]));
  }
  {
    const v = vars(dl);
    const more = cmp(dl, "gt", v.remaining, constant(dl, 0, "usize"));
    branch(dl, more, db, names(dl), df, [v.positive,v.negative]);
  }
  {
    const v = vars(db);
    const x = decode(db, load(db, v.row, v.rp));
    const w = decode(db, load(db, v.coeff, v.wp));
    const nextL1 = calc(db, "int.add.checked", v.l1, w.magnitude);
    const maximum = constant(db, Q);
    const okay = all(db, [
      cmp(db, "le", x.magnitude, maximum),
      cmp(db, "le", w.magnitude, maximum),
      cmp(db, "le", nextL1, v.limit)
    ]);
    const productNegative = cmp(db, "ne", x.negative, w.negative);
    branch(db, okay, da, names(db).slice(0,6).concat([
      nextL1,v.positive,v.negative,x.magnitude,w.magnitude,productNegative
    ]), dx, []);
  }

  {
    const v = vars(da), zero = constant(da, 0);
    const product = calc(da, "int.mul.checked", v.xmag, v.wmag);
    const positiveTerm = choose(da, v.productneg, zero, product);
    const negativeTerm = choose(da, v.productneg, product, zero);
    const positive = calc(da, "int.add.checked", v.positive, positiveTerm);
    const negative = calc(da, "int.add.checked", v.negative, negativeTerm);
    const stride = constant(da, 8, "usize"), one = constant(da, 1, "usize");
    const rp = calc(da, "int.add.checked", v.rp, stride, "usize");
    const wp = calc(da, "int.add.checked", v.wp, stride, "usize");
    const remaining = calc(da, "int.sub.checked", v.remaining, one, "usize");
    jump(da, dl, [v.row,v.coeff,rp,wp,remaining,v.limit,v.l1,positive,negative]);
  }
  {
    const v = vars(df), result = roundDifference(df, v.positive, v.negative);
    ret(df, [constant(df, 0, "u32"),result]);
    ret(dx, [constant(dx, 3, "u32"),constant(dx, 0)]);
  }
  const dot = {
    name: "ndu_dot_rne_q24_v1", params: de.params, returns: ["u32","u64"],
    effects: ["read","trap"], entry: de.id, blocks: [de,di,dl,db,da,df,dx]
  };

  const mainArgs = [["row","readbuf"],["coeff","readbuf"],["outbuf","mutbuf"]];
  const numericArgs = mainArgs.concat([["legal0","bool"],["legal1","bool"],["legal2","bool"],["legal3","bool"]]);
  const resultArgs = [["outbuf","mutbuf"],["score0","u64"],["score1","u64"],["score2","u64"],["score3","u64"],["legal0","bool"],["legal1","bool"],["legal2","bool"],["legal3","bool"]];
  const me = makeBlock("actor_entry", mainArgs);
  const ml = makeBlock("actor_legal", mainArgs);
  const mn = makeBlock("actor_numeric", numericArgs);
  const mg = makeBlock("actor_mixed_gate", resultArgs.concat([["mixed_ok","bool"]]));
  const mc = makeBlock("actor_commit", resultArgs);
  const mx1 = makeBlock("actor_bad_length", []);
  const mx2 = makeBlock("actor_bad_legal", []);
  const mx3 = makeBlock("actor_bad_numeric", []);
  const mx4 = makeBlock("actor_bad_mixed", []);
  {
    const v = vars(me);
    const okay = all(me, [[v.row,6432],[v.coeff,25632],[v.outbuf,40]].map(([view,size]) => {
      const n = emit(me, "buffer.len", [view], "usize", "length");
      return cmp(me, "eq", n, constant(me, size, "usize"));
    }));
    branch(me, okay, ml, names(me), mx1, []);
  }
  {
    const v = vars(ml), one = constant(ml, 1), words = [], legals = [], tests = [];
    for (let a = 0; a < 4; a++) {
      const word = load(ml, v.row, constant(ml, 6400 + 8*a, "usize"));
      words.push(word);
      tests.push(cmp(ml, "le", word, one));
      legals.push(cmp(ml, "eq", word, one));
    }
    tests.push(legals[3]);
    branch(ml, all(ml, tests), mn, names(ml).concat(legals), mx2, []);
  }
  {
    const v = vars(mn), scores = [], bounds = [];
    let status = constant(mn, 0, "u32");
    for (let a = 0; a < 4; a++) {
      const base = 6408 * a, bias = load(mn, v.coeff, constant(mn, base + 6400, "usize"));
      const parts = [];
      for (const [rowOffset,weightOffset,count,cap,biasWord] of [
        [0,base,384,3n*Q,constant(mn,0)],
        [3072,base+3072,384,3n*Q,constant(mn,0)],
        [6144,base+6144,32,Q/2n,bias]
      ]) {
        const [code,word] = emit(mn, "call", [
          v.row,v.coeff,constant(mn,rowOffset,"usize"),constant(mn,weightOffset,"usize"),
          constant(mn,count,"usize"),constant(mn,cap),biasWord
        ], ["u32","u64"], "dot", {function: dot.name});
        status = calc(mn, "bit.or", status, code, "u32");
        parts.push(word);
      }
      let positive = constant(mn,0), negative = constant(mn,0);
      for (const word of parts) {
        const d = decode(mn,word), zero = constant(mn,0);
        positive = calc(mn,"int.add.checked",positive,choose(mn,d.negative,zero,d.magnitude));
        negative = calc(mn,"int.add.checked",negative,choose(mn,d.negative,d.magnitude,zero));
      }
      const isNegative = cmp(mn,"lt",positive,negative);
      const high = choose(mn,isNegative,negative,positive), low = choose(mn,isNegative,positive,negative);
      const magnitude = calc(mn,"int.sub.checked",high,low);
      bounds.push(cmp(mn,"le",magnitude,constant(mn,53n*Q/8n)));
      const clip = constant(mn,Q/16n);
      const clipped = choose(mn,cmp(mn,"gt",magnitude,clip),clip,magnitude);
      const scaled = calc(mn,"int.mul.checked",clipped,constant(mn,16384));
      scores.push(encode(mn,scaled,isNegative));
    }
    const okay = cmp(mn,"eq",status,constant(mn,0,"u32"));
    branch(mn,okay,mg,[v.outbuf,...scores,v.legal0,v.legal1,v.legal2,v.legal3,all(mn,bounds)],mx3,[]);
  }

  {
    const v = vars(mg);
    branch(mg,v.mixed_ok,mc,names(mg).slice(0,9),mx4,[]);
  }
  {
    const v = vars(mc), zero = constant(mc,0), sign = constant(mc,SIGN);
    const legal = [v.legal0,v.legal1,v.legal2,v.legal3];
    const scores = [v.score0,v.score1,v.score2,v.score3];
    const orders = scores.map((word,a) => {
      const ordered = calc(mc,"bit.xor",word,sign);
      return choose(mc,legal[a],ordered,zero);
    });
    let maximum = zero;
    for (const order of orders) maximum = choose(mc,cmp(mc,"gt",order,maximum),order,maximum);
    let count = zero, chosen = constant(mc,3);
    for (let a = 0; a < 4; a++) {
      const matches = land(mc,legal[a],cmp(mc,"eq",orders[a],maximum));
      count = calc(mc,"int.add.checked",count,choose(mc,matches,constant(mc,1),zero));
      chosen = choose(mc,matches,constant(mc,a),chosen);
    }
    const selected = choose(mc,cmp(mc,"eq",count,constant(mc,1)),chosen,constant(mc,3));
    for (let a = 0; a < 4; a++) {
      emit(mc,"buffer.store.u64.le",[v.outbuf,constant(mc,8*a,"usize"),scores[a]],[],"write");
    }
    emit(mc,"buffer.store.u64.le",[v.outbuf,constant(mc,32,"usize"),selected],[],"write");
    ret(mc,[constant(mc,0,"u32")]);
  }
  for (const [block,code] of [[mx1,1],[mx2,2],[mx3,3],[mx4,4]]) {
    ret(block,[constant(block,code,"u32")]);
  }
  const actor = {
    name: "ndu_actor_q24_row_v1", params: me.params, returns: ["u32"],
    effects: ["read","write","trap"], entry: me.id,
    blocks: [me,ml,mn,mg,mc,mx1,mx2,mx3,mx4]
  };
  return {schema:"hepta.hia.program.v9",module:"ndu_q24_additive_actor_v1",functions:[dot,actor]};
}
function actorCoreText() { return exactJson(buildActorCore()) + "\n"; }
