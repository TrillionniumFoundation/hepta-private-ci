'use strict'
// Keep the frozen recognizer as-is. When the caller is not extract(), enforce strict ordering here.
const scan=require('./scan.js')
function checked(source,lines){
 if(typeof source!=='string'||!Array.isArray(lines))throw Error('input')
 for(let i=0;i<lines.length;i++)if(!Number.isInteger(lines[i])||lines[i]<1||(i&&lines[i]<=lines[i-1]))throw Error('line order')
 return scan(source,lines)
}
module.exports=checked
