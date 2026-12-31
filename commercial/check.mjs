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

// Reconcile the W156 roster. A webinar alone counts as reach, not as a visit.
const {coverage, regions, sequence:q} = data;
const sum = values => values.reduce((a,b)=>a+b,0);
assert.deepEqual([data.product,data.cut,data.end,counts.contacts,counts.orders],
  ['AM-01',156,169,34818,44196]);
assert.equal(coverage.end,data.cut);
assert.equal(coverage.end-coverage.start+1,data.end-data.cut);
assert.deepEqual(Array.from(regions,r=>r.region),['R1','R2','R3','R4']);
assert.equal(coverage.rows.length,regions.length*2);
for(const {region,without_order} of regions){
  const rows=coverage.rows.filter(x=>x.region===region);
  assert.deepEqual(Array.from(rows,x=>x.kind).sort(),['clinic','hospital']);
  assert.equal(sum(rows.map(x=>x.eligible.n)),without_order);
  for(const {kind,all,eligible} of rows){
    assert.equal(all.n,kind==='clinic'?120:60);
    for(const group of [all,eligible]){
      assert.equal(group.visits.length,4);
      assert.equal(sum(group.visits),group.n);
      assert(group.visits.every((v,i)=>Number.isInteger(v) && v>=0 && v<=all.visits[i]));
      assert(group.n-group.visits[0]<=group.reachable && group.reachable<=group.n);
    }
    assert(eligible.reachable<=all.reachable);
  }
}
for(const [key,n,reach,noVisit] of [['all',counts.facilities,657,144],['eligible',248,212,77]]){
  const rows=coverage.rows.map(x=>x[key]);
  assert.deepEqual([sum(rows.map(x=>x.n)),sum(rows.map(x=>x.reachable)),
    sum(rows.map(x=>x.visits[0]))],[n,reach,noVisit]);
}

// Changing carryover must preserve plan identity and the reference fit.
assert.deepEqual(Array.from(mix.sensitivity,r=>r.decay),[.25,.5,.75]);
for(const run of mix.sensitivity){
  assert(Number.isFinite(run.mae) && run.mae>=0);
  assert.equal(run.plans.length,mix.plans.length);
  if(run.decay===.5)assert.equal(run.mae,mix.mae);
  for(const [i,p] of run.plans.entries()){
    assert.equal(p.step,i);
    assert(p.lo<=p.delta && p.delta<=p.hi);
    for(const k of ['delta','lo','hi']){
      assert(Number.isFinite(p[k]));
      if(!i)assert.equal(p[k],0);
      if(run.decay===.5)assert.equal(p[k],mix.plans[i][k]);
    }
  }
}

// Recompute the 13-week absorption probabilities from the rounded page data.
const near=(x,y)=>assert(Math.abs(x-y)<1e-6, `${x} differs from ${y}`);
const probability=x=>Number.isFinite(x) && x>=0 && x<=1;
assert.equal(q.states.join(''),'NVWFO');
assert.deepEqual([q.train_end,q.as_of,q.test_start,q.test_end,q.close,q.horizon],
  [109,113,114,152,data.cut,13]);
assert.equal(sum(q.n),q.train_n);
assert.equal(q.matrix.length,q.states.length);
assert.deepEqual([...q.matrix[4]],[0,0,0,0,1]);
const pairs=new Map(q.pairs.map(row=>[row.key,row]));
assert.equal(pairs.size,16);
assert.equal(q.pairs.length,16);
for(const [i,row] of q.matrix.entries()){
  assert.equal(row.length,q.states.length);
  assert(row.every(probability));
  near(sum(row),1);
  const parts=q.pairs.filter(p=>p.key[1]===q.states[i]);
  assert.equal(sum(q.counts[i]),q.n[i]);
  assert.equal(sum(parts.map(p=>p.n)),q.n[i]);
  for(const [j,n] of q.counts[i].entries()){
    assert.equal(sum(parts.map(p=>p.counts[j])),n);
    if(i!==4)near(row[j],(n+.5)/(q.n[i]+2.5));
  }
}
for(const pair of q.pairs){
  assert.equal(sum(pair.counts),pair.n);
  assert(pair.p.every(probability));
  near(sum(pair.p),1);
  const fallback=q.matrix[q.states.indexOf(pair.key[1])];
  pair.p.forEach((v,i)=>near(v,(pair.counts[i]+10*fallback[i])/(pair.n+10)));
}
let first=[0,0,0,0,1], second=new Map(q.pairs.map(p=>[p.key,0]));
for(let w=0;w<q.horizon;w++){
  first=q.matrix.map(row=>sum(row.map((p,i)=>p*first[i])));
  second=new Map(q.pairs.map(({key,p})=>[key,p[4]+sum(p.slice(0,4).map((v,i)=>
    v*second.get(key[1]+q.states[i])))]));
}
first.forEach((p,i)=>near(p,q.order13[i]));
for(const pair of q.pairs)near(second.get(pair.key),pair.order13);
assert.deepEqual([q.test_n,q.brier13.n,q.brier13.observed],[11015,881,73]);
const orderRate=(sum(q.counts.map(r=>r[4]))+.5)/(q.train_n+2.5);
const p13=1-(1-orderRate)**q.horizon, actual=q.brier13.observed/q.brier13.n;
near(q.brier13.base,actual*(1-p13)**2+(1-actual)*p13**2);
for(const model of ['base','first','second']){
  assert(Number.isFinite(q.loss[model]) && q.loss[model]>=0);
  assert(probability(q.brier13[model]));
}

// Render the checked-in templates. This catches wrong deep links and missing
// placeholders, not layout problems. The mock exposes no I/O or network APIs.
const landing=readFileSync(new URL('../docs/index.html',import.meta.url),'utf8');
const profile=readFileSync(new URL('../README.md',import.meta.url),'utf8');
const feature=landing.match(/function feature\(\)\s*\{[\s\S]*?^\}/m)[0];
const topics=landing.match(/const chapters=\[[\s\S]*?el\('paths'\).innerHTML=[^;]+;/)[0];
const app=html.match(/<script>\s*('use strict';[\s\S]*?)<\/script>/)[1];
function openCase(url){
  const nodes={};
  for(const [,id] of html.matchAll(/ id="([^"]+)"/g))
    nodes[id]={setAttribute(){},textContent:id==='study-data'?textContent:''};
  const document={documentElement:{},getElementById:id=>nodes[id]};
  const appState=runInNewContext(app+'\n({view,state,render})',{
    document,location:url,URLSearchParams,window:{addEventListener(){}}
  },{timeout:3000});
  assert.equal(document.documentElement.lang,url.searchParams.get('lang'));
  assert.equal(appState.view,url.hash.slice(1)||'plan');
  assert.equal(nodes.planView.hidden,appState.view!=='plan');
  assert.equal(nodes.reading.hidden,appState.view==='plan');
  return {...appState,nodes};
}
const base='https://jiro227097.github.io/Jiro227097/';
let views=0;
for(const lang of ['ja','en']){
  const links={plan:new URL('./commercial/?lang='+lang,base)};
  for(const help of flags){
    const slots={};
    const el=id=>slots[id]??={setAttribute(){}};
    const txt=(id,s)=>el(id).textContent=s;
    runInNewContext(feature+'\nfeature();\n'+topics,{
      document:{documentElement:{lang}},el,txt,help,l:(ja,en)=>lang==='ja'?ja:en
    },{timeout:1000});
    const z=solve({plan:3,step:10,skew:true,slow:false,pool:help});
    const numbers=str=>str.match(/\d+/g).map(Number);
    assert.deepEqual(numbers(el('capStatus').textContent),[z.done,100-z.hours]);
    const plot=[...el('capacityPlot').innerHTML.matchAll(/<b>([^<]+)<\/b>/g)];
    assert.deepEqual(plot.map(m=>numbers(m[1])),Array.from(z.rows,r=>[r.done,r.want]));
    const next=new URL(el('caseLink').href,base);
    assert.equal(next.origin+next.pathname,links.plan.origin+links.plan.pathname);
    assert.equal(next.searchParams.get('lang'),lang);
    const {state}=openCase(next);
    assert.deepEqual([state.plan,state.step,state.skew,state.pool,state.slow],[3,10,true,help,false]);
    for(const [,href] of el('paths').innerHTML.matchAll(/href="([^"]+)"/g)){
      const url=new URL(href,base);
      assert.equal(url.origin+url.pathname,links.plan.origin+links.plan.pathname);
      assert.equal(url.searchParams.get('lang'),lang);
      links[url.hash.slice(1)]=url;
    }
  }
  for(const chapter of ['coverage','visits','sequence','budget']){
    assert(links[chapter], 'Missing topic: '+chapter);
    if(lang==='en')assert(profile.includes(links[chapter].href));
  }
  links.audit=new URL('#audit',links.plan);
  const screens=new Set();
  for(const url of Object.values(links)){
    const {nodes,view,render,state}=openCase(url);
    const panel=view==='plan'?nodes.result:nodes.reading;
    assert(!screens.has(panel.innerHTML),'Duplicate view: '+view);
    screens.add(panel.innerHTML);
    if(view==='sequence'){
      const labels=lang==='ja'?['接触なし','面談','講演会','フォロー']:['No contact','Visit','Webinar','Follow-up'];
      for(const [prior,a] of labels.entries())for(const [now,b] of labels.entries()){
        Object.assign(state,{prior,now});
        render();
        assert(nodes.title.textContent.startsWith(a+' → '+b+' → '), 'Stale sequence heading');
        const record=q.pairs.find(r=>r.key===q.states[prior]+q.states[now]);
        const values=[...panel.innerHTML.matchAll(/--share:([0-9.]+)%/g)].map(v=>v[1]);
        const expected=q.matrix[now].flatMap((p,i)=>record.n?[p,record.p[i]]:[p]);
        assert.deepEqual(values,Array.from(expected,p=>(100*p).toFixed(2)));
      }
    }
    for(const step of [0,5,10])for(const zero of flags){
      Object.assign(state,{step,zero});
      render();
      const content=panel.innerHTML;
      assert(content && content.includes('<h2'), 'Missing view: '+view);
      assert.doesNotMatch(content,/undefined|NaN|Infinity/);
      views++;
    }
  }
}
console.log(views,'bilingual view states, landing hand-offs and case metrics checked.');
