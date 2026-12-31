// Only execute the trusted, checked-in planner. No network or external HTML.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {runInNewContext} from 'node:vm';

const html = readFileSync(new URL('../docs/commercial/index.html', import.meta.url), 'utf8');
const block = [...html.matchAll(/<script id="study-data" type="application\/json">([\s\S]*?)<\/script>/g)];
const scripts = [...html.matchAll(/<script>\s*('use strict';[\s\S]*?)const params=/g)];
assert.equal(block.length, 1);
assert.equal(scripts.length, 1);
const textContent = block[0][1];
const {solve, data} = runInNewContext(scripts[0][1] + '\n({solve,data})', {
  document: {getElementById(id) { assert.equal(id,'study-data'); return {textContent}; }}
});
const {field, counts, mix} = data;
assert.deepEqual([counts.facilities, counts.hcps, counts.marketing, field.close], [720,1440,3120,156]);
assert.equal(mix.plans.length,11);
const dose = field.zero.dose;
assert(dose[2].rate < dose[3].rate && dose[3].rate < dose[4].rate);
const plans = [[40,40,15],[20,40,25],[16,32,30],[20,24,31]];
const flags = [false,true];
let tested = 0;
for(const [step,p] of mix.plans.entries()){
  assert.equal(p.step,step);
  assert.deepEqual([...p.spend],[30+step,25-step/2,20-step/2,5,20]);
  assert.equal(p.supported,p.distance<=mix.support_limit && !p.outside.length);
  assert(p.lo<=p.delta && p.delta<=p.hi);
  for(const [plan,[a,b,cap]] of plans.entries())
  for(const skew of flags) for(const slow of flags) for(const pool of flags){
    const z = solve({plan,step,skew,slow,pool});
    const need = 60 + step*(slow?3:6);
    const ids = z.rows.flatMap(r=>r.initial.concat(r.third,r.follow));
    assert.equal(ids.length,a+b+z.done);
    assert.equal(new Set(ids).size,ids.length);
    assert(z.rows.every((r,i)=>r.minutes<=1500 && r.done===r.follow.length &&
      Math.abs(r.want-need*(skew?[9,5,5,5][i]/24:.25))<1 &&
      r.minutes===a*15+b*11.25+(r.done+r.sent-r.received)*30 &&
      r.done<=r.want && r.want-r.done===r.unmet));
    assert.equal(z.rows.reduce((n,r)=>n+r.received,0),z.moved);
    assert.equal(z.rows.reduce((n,r)=>n+r.want,0),need);
    const local = z.rows.reduce((n,r)=>n+Math.min(cap,r.want),0);
    const done = pool?Math.min(cap*4,need):local;
    assert.deepEqual([z.initial,z.third,z.below,z.need,z.done,z.left,z.moved,z.hours],
      [a,b,a<20,need,done,need-done,done-local,a+b*.75+done*.5]);
    tested++;
  }
}
for(const [plan,skew,pool,left,hours] of [
  [0,false,false,60,100],[1,false,false,20,100],[2,false,false,0,100],
  [3,false,false,0,98],[3,true,false,14,91],[3,true,true,0,98]]){
  const z = solve({plan,step:10,slow:false,skew,pool});
  assert.deepEqual([z.left,z.hours],[left,hours]);
}
console.log(tested,'plans checked. Snapshot SHA-256',createHash('sha256').update(textContent).digest('hex'));
