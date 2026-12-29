function rustReviewTokens(source){
 const tokens=[];let i=0;
 while(i<source.length){
  if(/\s/.test(source[i])){i++;continue;}
  if(source.startsWith("//",i)){const j=source.indexOf("\n",i);i=j<0?source.length:j+1;continue;}
  if(source.startsWith("/*",i)){let level=1;i+=2;while(i<source.length&&level){if(source.startsWith("/*",i)){level++;i+=2;}else if(source.startsWith("*/",i)){level--;i+=2;}else i++;}if(level)throw Error("unclosed comment");continue;}
  const tail=source.slice(i);const raw=/^(?:br|cr|r)(#*)"/.exec(tail);
  if(raw){const end='"'+raw[1],j=source.indexOf(end,i+raw[0].length);if(j<0)throw Error("raw string");tokens.push(source.slice(i,j+end.length));i=j+end.length;continue;}
  const str=/^(?:b|c)?"/.exec(tail);
  if(str){const start=i;i+=str[0].length;let closed=false;while(i<source.length){if(source[i]==="\\"){i+=2;continue;}if(source[i++]==='"'){closed=true;break;}}if(!closed)throw Error("string");tokens.push(source.slice(start,i));continue;}
  const char=/^(?:b)?'(?:\\(?:u\{[0-9a-fA-F_]+\}|x[0-9a-fA-F]{2}|[^\r\n])|[^\\'\r\n])'/.exec(tail);
  if(char){tokens.push(char[0]);i+=char[0].length;continue;}
  const atom=/^(?:[A-Za-z_][A-Za-z_0-9]*|[0-9][0-9A-Za-z_]*(?:\.[0-9][0-9A-Za-z_]*)?)/.exec(tail);
  if(atom){tokens.push(atom[0]);i+=atom[0].length;continue;}
  tokens.push(source[i++]);
 }
 const uses=[],body=[];let depth=0;
 for(let n=0;n<tokens.length;n++){
  if(depth===0&&(tokens[n]==="use"||(tokens[n]==="pub"&&tokens[n+1]==="use"))){let k=n;while(k<tokens.length&&tokens[k]!==";")k++;if(k===tokens.length)throw Error("use");uses.push(JSON.stringify(tokens.slice(n,k+1)));n=k;continue;}
  const t=tokens[n];if(t===","&&[")","]","}"].includes(tokens[n+1]))continue;body.push(t);if(t==="{")depth++;if(t==="}")depth--;if(depth<0)throw Error("depth");
 }
 if(depth!==0)throw Error("depth end");
 return {uses:uses.sort(),body};
}
