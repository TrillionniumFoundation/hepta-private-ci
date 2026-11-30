'use strict';
const {finiteResponse, Phi, phi} = require('./prospective_wall.js');

function fitIntensity(flipProbability, duration) {
  if (!(duration > 0 && flipProbability >= 0 && flipProbability < 0.5)) {
    throw Error('A finite symmetric switching intensity requires 0 <= flip probability < 0.5 and positive duration.');
  }
  return -Math.log1p(-2 * flipProbability) / (2 * duration);
}

function bracketRoot(fn, left, right) {
  const leftSign = Math.sign(fn(left));
  if (leftSign === Math.sign(fn(right))) throw Error('Root needs opposite endpoint signs.');
  for (let i = 0; i < 48; i++) {
    const middle = (left + right) / 2;
    if (Math.sign(fn(middle)) === leftSign) left = middle;
    else right = middle;
  }
  return (left + right) / 2;
}

function verify() {
  const sigma = 0.23, mu = 0.08 - 0.02 - sigma * sigma / 2;
  const J = 2 * phi(mu / sigma) / sigma + 2 * mu / (sigma * sigma) * Phi(mu / sigma);
  const endpoints = [0.72,1.28].map(scale => {
    const p = 61.68 * scale;
    const baseline = finiteResponse(0,4096,0,{P:p});
    const R = 0.60 * baseline.baseWall;
    const slopeSlack = Math.exp(-0.09) * (p-R) * J - R;
    return { scale, b:baseline.baseWall, R, slopeSlack, staticDenominator:baseline.denominator };
  });
  const bad = {r:0.05,delta:0.01,sigma:0.15,tax:0.25,alpha:0.60,m:0.5,C:4,P:60,q:0.25};
  const badRow = rate => finiteResponse(rate,4096,0,bad);
  const root = bracketRoot(rate => badRow(rate).denominator,0.1,1);
  const badCase = { contract:bad, static: badRow(0), atOneTenth:badRow(0.1), atOne:badRow(1), singularRate:root };
  const calibrated = [0.025,0.25,2].map(rate => {
    const dt = 0.5;
    // Population identification identities under a known observation model.
    const flipProbability = -Math.expm1(-2 * rate * dt) / 2;
    const H = finiteResponse(rate,2048).assetGain;
    const recoveredFromWall = bracketRoot(candidate => finiteResponse(candidate,2048).assetGain - H,0,3);
    const recoveredFromTransitions = fitIntensity(flipProbability,dt);
    const h = 0.0001;
    const derivative = (finiteResponse(rate+h,2048).assetGain - finiteResponse(rate-h,2048).assetGain) / (2*h);
    return {rate,dt,flipProbability,wallGain:H,recoveredFromWall,recoveredFromTransitions,sensitivityToRate:derivative};
  });
  if (!endpoints.every(row => row.slopeSlack > 31 && row.staticDenominator > 316)) throw Error('Endpoint slack.');
  if (!(badCase.atOneTenth.denominator > 0 && badCase.atOne.denominator < 0)) throw Error('Signed denominator.');
  if (!calibrated.every(row => Math.abs(row.rate-row.recoveredFromWall)<1e-10
    && Math.abs(row.rate-row.recoveredFromTransitions)<1e-12 && row.sensitivityToRate<0)) throw Error('Identification.');
  return {endpoints,badCase,calibrated};
}
console.log(JSON.stringify(verify(),null,2));
