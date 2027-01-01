class HiaTextFunction {
  constructor(name, types, returns, effects) {
    this.name = name;
    this.next = 0;
    this.rows = [];
    this.formals = types.map(type => this.value(type));
    this.rows.push("fn " + name + "(" + this.typed(this.formals) + ") -> (" + returns + ") effects(" + effects.join(",") + ") entry(entry)");
    this.rows.push("block entry(" + this.typed(this.formals) + ")");
  }
  value(type) { return {name: "v" + this.next++, type}; }
  typed(xs) { return xs.map(x => x.name + ":" + x.type).join(","); }
  names(xs) { return xs.map(x => x.name).join(","); }
  op(type, name, args, attrs) {
    const v = this.value(type);
    this.rows.push("  " + v.name + ":" + type + " = " + name + "(" + this.names(args) + ")" + (attrs === undefined ? "" : " " + JSON.stringify(attrs)));
    return v;
  }
  effect(name, args, attrs) {
    this.rows.push("  _ = " + name + "(" + this.names(args) + ")" + (attrs === undefined ? "" : " " + JSON.stringify(attrs)));
  }
  constant(type, value) { return this.op(type, "const", [], {value}); }
  cast(type, v) { return this.op(type, "int.cast", [v], {mode: "checked"}); }
  call(type, name, args) { return this.op(type, "call", args, {function: name}); }
  block(name, types) {
    const vs = types.map(type => this.value(type));
    this.rows.push("block " + name + "(" + this.typed(vs) + ")");
    return vs;
  }
  jump(label, args) { this.rows.push("  jump " + label + "(" + this.names(args) + ")"); }
  branch(cond, yes, yesArgs, no, noArgs) {
    this.rows.push("  branch " + cond.name + " " + yes + "(" + this.names(yesArgs) + ") " + no + "(" + this.names(noArgs) + ")");
  }
  ret(v) { this.rows.push("  ret(" + v.name + ")"); }
  finish() { return this.rows.join("\n") + "\nend\n"; }
}
function makeFunction(name, types, returns, effects, emit) {
  const f = new HiaTextFunction(name, types, returns, effects);
  emit(f, ...f.formals);
  return f.finish();
}
