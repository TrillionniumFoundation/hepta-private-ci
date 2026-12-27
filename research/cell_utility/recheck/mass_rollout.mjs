// Supply a local directory containing the two published qualification modules.
import {readFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const here = name => new URL(name,import.meta.url);
const moduleAt = name => pathToFileURL(join(resolve(process.argv[2]),name)).href;
const {qualify} = await import(moduleAt('rollout.mjs'));
const {audit} = await import(moduleAt('test_rollout.mjs'));
const rows = JSON.parse(readFileSync(here('mass_stats.json'),'utf8')).subsets;
const values = [null,...Array.from({length:15},(_,i)=>rows[i+1].language)];
const result = {visited:audit(values),free:qualify(values),nested:qualify(values,true)};
const expected = JSON.parse(readFileSync(here('mass_rollout.json'),'utf8'));
if (JSON.stringify(result)!==JSON.stringify(expected)) throw new Error('policy frontier');
console.log(JSON.stringify(result));
