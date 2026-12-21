function lines(s) {
  if (!s.endsWith("\n")) throw Error("all fixed source postimages require final newline");
  return s.slice(0, -1).split("\n");
}
function operations(oldText, newText) {
  const a = lines(oldText), b = lines(newText);
  let prefix = 0, suffix = 0;
  while (prefix < a.length && prefix < b.length && a[prefix] === b[prefix]) prefix++;
  while (suffix < a.length - prefix && suffix < b.length - prefix &&
         a[a.length - suffix - 1] === b[b.length - suffix - 1]) suffix++;
  const x = a.slice(prefix, a.length - suffix), y = b.slice(prefix, b.length - suffix);
  if ((x.length + 1) * (y.length + 1) > 1000000) throw Error("metadata diff bound");
  const dp = Array.from({length:x.length + 1}, () => new Uint32Array(y.length + 1));
  for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--)
    dp[i][j] = x[i] === y[j] ? 1 + dp[i + 1][j + 1] : Math.max(dp[i + 1][j], dp[i][j + 1]);
  const ops = a.slice(0, prefix).map(line => [" ", line]);
  let i = 0, j = 0;
  while (i < x.length || j < y.length) {
    if (i < x.length && j < y.length && x[i] === y[j]) { ops.push([" ", x[i]]); i++; j++; }
    else if (j < y.length && (i === x.length || dp[i][j + 1] > dp[i + 1][j])) { ops.push(["+", y[j++]]); }
    else { ops.push(["-", x[i++]]); }
  }
  for (const line of a.slice(a.length - suffix)) ops.push([" ", line]);
  return ops;
}
function makePatch(path, oldText, newText) {
  if (oldText === null) {
    const b = lines(newText);
    return "diff --git a/" + path + " b/" + path + "\nnew file mode 100644\n--- /dev/null\n+++ b/" + path +
      "\n@@ -0,0 +1," + b.length + " @@\n" + b.map(line => "+" + line + "\n").join("");
  }
  const ops = operations(oldText, newText), ranges = [];
  for (let i = 0; i < ops.length; i++) if (ops[i][0] !== " ") {
    const start = Math.max(0, i - 3), end = Math.min(ops.length, i + 4);
    if (ranges.length && start <= ranges[ranges.length - 1][1]) ranges[ranges.length - 1][1] = end;
    else ranges.push([start, end]);
  }
  const positions = [];
  let oldPos = 1, newPos = 1;
  for (const [kind] of ops) {
    positions.push([oldPos, newPos]);
    if (kind !== "+") oldPos++;
    if (kind !== "-") newPos++;
  }
  let text = "diff --git a/" + path + " b/" + path + "\n--- a/" + path + "\n+++ b/" + path + "\n";
  for (const [start, end] of ranges) {
    const sub = ops.slice(start, end);
    const oldCount = sub.filter(([kind]) => kind !== "+").length;
    const newCount = sub.filter(([kind]) => kind !== "-").length;
    const [oldAt, newAt] = positions[start];
    text += "@@ -" + (oldCount ? oldAt : oldAt - 1) + "," + oldCount +
      " +" + (newCount ? newAt : newAt - 1) + "," + newCount + " @@\n";
    text += sub.map(([kind, line]) => kind + line + "\n").join("");
  }
  return text;
}
return {makePatch};
