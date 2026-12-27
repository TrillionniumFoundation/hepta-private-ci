import {replay, chosen} from './mass_transfer.mjs';
import {readFileSync} from 'node:fs';
import {deepStrictEqual} from 'node:assert';
const f=new URL('mass_transfer.json',import.meta.url);
const a=chosen(replay());
deepStrictEqual(a,JSON.parse(readFileSync(f,'utf8')));
console.log(JSON.stringify(a.result));
