'use strict'
const cash=require('./cash.js'),solver=require('./optimize.js')
const result={transitions:require('./check.js')(cash),optimal:require('./verify.js')(cash,solver)}
process.stdout.write(JSON.stringify(result,null,1)+'\n')
