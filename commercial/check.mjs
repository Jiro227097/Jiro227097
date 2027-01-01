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

// Check the integrated decision board against the original experiment and
// independent accounting identities. Only evaluate trusted repository code.
{
  const page = readFileSync(new URL('../docs/commercial/board.html',import.meta.url),'utf8');
  const blocks = [...page.matchAll(/<script id="board-data" type="application\/json">([\s\S]*?)<\/script>/g)];
  const engines = [...page.matchAll(/<script id="engine">([\s\S]*?)<\/script>/g)];
  assert.equal(blocks.length,1);
  assert.equal(engines.length,1);
  const frame = JSON.parse(blocks[0][1]);
  for (const lang of ['ja','en']) for (const help of [false,true]) {
    const slots={},el=id=>slots[id]??={setAttribute(){}};
    runInNewContext(feature+'\nfeature()', {el,txt(){},l:(j,e)=>lang==='ja'?j:e,help,document:{documentElement:{lang}}});
    const toBoard=new URL(el('roomLink').href,base);
    assert.equal(toBoard.pathname,'/Jiro227097/commercial/board.html');
    assert.deepEqual(['lang','case','help'].map(k=>toBoard.searchParams.get(k)),[lang,'gap',help?'1':null]);
    const legacy=openCase(new URL(el('caseLink').href,base));
    const next=new URL(legacy.nodes.toBoard.href,new URL(el('caseLink').href,base));
    assert.equal(next.pathname,toBoard.pathname);
    assert.deepEqual(JSON.parse(next.searchParams.get('plan')),{budget:[40,20,15,5,20],policy:3,skew:true,slow:false,pool:help});
  }
  const before = JSON.stringify(frame);
  const api = runInNewContext(engines[0][1] +
    '\n({campaign,configure,marketCalc,marketBest,marketLoss,resourceCheck,runDecision,askPlan})',
    {DATA:frame},{timeout:5000});
  const {crm,pools,market,resources,journey} = frame;
  const {campaign,configure,marketCalc,marketLoss,marketBest,runDecision,askPlan} = api;
  const sum = a=>a.reduce((x,y)=>x+y,0);
  const eq = (a,b,tol=1e-6)=>assert(Math.abs(a-b)<=tol, a+' != '+b);
  const plain = x=>JSON.parse(JSON.stringify(x));
  const prob = x=>Number.isFinite(x)&&x>=0&&x<=1;
  const flags = [false,true];

  // These are the *same* roster and campaign quotas, not a new sample.
  assert.deepEqual([frame.product,frame.cut,frame.seed],['AM-01',156,2027]);
  assert.equal(crm.length,720);
  assert.deepEqual(pools,plain(data.regions));
  for (const [i,[id,h,b,v,c]] of crm.entries()) {
    assert.equal(id,i+1);
    assert.equal(h,Number(i%60<20));
    assert([0,1].includes(b)&&Number.isInteger(v)&&Number.isInteger(c)&&v>=0&&v<=c);
  }
  for (const [i,p] of pools.entries()) {
    const group=crm.slice(i*180,i*180+180);
    assert.equal(group.filter(row=>!row[2]).length,p.without_order);
    const ids=[...p.new,...p.third,...p.follow];
    assert.equal(new Set(ids).size,65);
    assert(ids.every(k=>Math.floor((Number(k.slice(1))-1)/180)===i));
    for (const [keys,v] of [[p.new,0],[p.third,2]]) {
      assert(keys.every(k=>crm[Number(k.slice(1))-1][3]===v));
    }
  }
  for (const [key,old] of [['base',data.field.main],['zero',data.field.zero]]) {
    const rows=journey.dose[key].all.all.all;
    assert.deepEqual(rows.map(([n,y])=>[n,y]),Array.from(old.dose,d=>[d.n,d.first]));
  }
  const byKey = Object.fromEntries(journey.audit.map(a=>[a.key,a]));
  eq(byKey.All.first,data.sequence.loss.first);
  eq(byKey.All.second,data.sequence.loss.second);
  assert.deepEqual([byKey.All.wins,byKey.VW.n,byKey.VW.wins,byKey.WN.wins],[20,236,3,20]);
  for (const a of journey.audit) {
    eq(a.gain,a.first-a.second);
    eq(a.share,(a.gain*a.n)/(byKey.All.gain*byKey.All.n));
  }
  let remaining = journey.wait[0].risk;
  for (const row of journey.wait) {
    assert.equal(row.risk,remaining);
    remaining -= row.follow+row.order+row.repeat;
    eq(row.survival,remaining/journey.wait[0].risk);
    eq(row.survival+row.cifFollow+row.cifRepeat+row.cifOrder,1);
  }
  const t=journey.trial;
  assert.equal(t.n,crm.filter(row=>!row[2]).length);
  for (const g of [t,...t.segments]) {
    assert.equal(g.n,g.nt+g.nc);
    eq(g.itt,g.treated-g.control);
    assert(g.lo<=g.itt&&g.itt<=g.hi);
  }
  assert(t.policies.every(p=>p.k===60&&p.lo<=p.gain&&p.gain<=p.hi));

  // Reconcile 352 legacy plans plus tests beyond the old range. Odd steps
  // round the two funding channels in opposite directions to preserve ¥100m.
  let overlaps=0, extras=0;
  for (const w of [0,18,24,...Array.from({length:11},(_,i)=>30+i),52,100])
  for (const policy of [0,1,2,3]) for (const skew of flags)
  for (const pool of flags) for (const slow of flags) {
    const budget=w===100?[100,0,0,0,0]:[w,25-Math.floor((w-30)/2),20-Math.ceil((w-30)/2),5,20];
    assert.equal(sum(budget),100);
    const x=campaign(configure({policy,budget,skew,pool,slow}));
    const ids=x.rows.flatMap(r=>[...r.initial,...r.third,...r.follow]);
    assert.equal(new Set(ids).size,x.initial+x.third+x.done);
    assert.equal(sum(x.rows.map(r=>r.asked)),x.need);
    assert.equal(sum(x.rows.map(r=>r.sent)),x.moved);
    assert.equal(sum(x.rows.map(r=>r.helped)),x.moved);
    assert.equal(x.need,x.done+x.left);
    assert.equal(x.need,Math.max(0,60+(w-30)*(slow?3:6)));
    assert(x.spare>=0&&x.spare<=100);
    eq(x.spare,100-x.initial-.75*x.third-.5*x.done);
    for (const [i,r] of x.rows.entries()) {
      assert(r.minutes<=1500&&r.done<=r.asked&&r.done<=pools[i].follow.length);
      assert.equal(r.done,r.own+r.helped);
      assert.equal(r.minutes,60*r.initial.length+45*r.third.length+30*(r.own+r.sent));
      assert.equal(r.remote.length,r.helped);
      assert.equal(r.unconfirmed,Math.max(0,r.asked-pools[i].follow.length));
    }
    if (w>=30&&w<=40) {
      const z=solve({step:w-30,plan:policy,skew,pool,slow});
      assert.deepEqual([x.initial,x.third,x.floor,x.need,x.done,x.moved,x.spare],
        [z.initial,z.third,!z.below,z.need,z.done,z.moved,100-z.hours]);
      const projection=r=>[r.minutes,...r.initial,...r.third,...r.follow];
      assert.deepEqual(Array.from(x.rows,projection),Array.from(z.rows,projection));
      overlaps++;
    } else extras++;
  }
  assert.equal(overlaps,352);
  const resourceTests=api.resourceCheck(resources);
  assert(resourceTests>=100);

  // Compare on allocations shared by both models. The original page uses
  // Monte Carlo quantiles. The new analytic t limits need not be identical.
  const value = b=>marketCalc(market,b);
  const cdf = (m,y)=>marketLoss(market,m,y);
  for (const p of data.mix.plans) if (p.spend.every(Number.isInteger)) {
    const m=value([...p.spend]);
    eq(m.delta,p.delta,.00501);
    eq(m.distance,p.distance,.000051);
    assert.equal(m.supported,p.supported);
    if (p.step) {
      eq(cdf(m,m.lo),.05); eq(cdf(m,m.delta),.5); eq(cdf(m,m.hi),.95);
    } else assert.deepEqual([m.delta,m.sd,m.loss,m.hi,m.lo],[0,0,0,0,0]);
  }
  // Independent closed-form adstock response and a finite difference for
  // every channel. Never treat a derivative as a causal return on investment.
  function contribution(b) {
    let y=0;
    for (let k=0;k<5;k++) for (let r=0;r<4;r++) for (let week=1;week<=13;week++) {
      const a=market.decay**week;
      const z=market.stock[r][k]*a+b[k]*1e6/52*(1-a)/(1-market.decay);
      y+=market.beta[k]/market.scale[k]*z/(z+market.half[k]);
    }
    return y;
  }
  const baseline=contribution(market.base);
  for (const b of [market.base,[24,25,20,5,20],[30,25,15,5,15],[100,0,0,0,0]]) {
    const m=value(b);
    eq(m.delta,contribution(b)-baseline);
    for (let i=0;i<5;i++) {
      const bump=h=>contribution(b.map((v,j)=>v+(i===j?h:0)));
      eq(m.marginal[i],(bump(.0001)-bump(-.0001))/.0002,.0001);
    }
  }
  // Independently enumerate the complete supported budget lattice. Check
  // the mean and 5th-percentile objectives, floors and infeasibility.
  const best=marketBest(market,'mean'),guard=marketBest(market,'guard');
  const floor=[16,13,10,1,10];
  const low=floor.map((x,i)=>Math.max(x,...market.lower.map(r=>Math.ceil(r[i]/1e6))));
  const high=floor.map((_,i)=>Math.min(...market.upper.map(r=>Math.floor(r[i]/1e6))));
  let tested=0,feasible=0,maxMean=-Infinity,maxLower=-Infinity;
  for(let a=low[0];a<=high[0];a++) for(let b=low[1];b<=high[1];b++)
  for(let c=low[2];c<=high[2];c++) for(let d=low[3];d<=high[3];d++) {
    const e=100-a-b-c-d;
    if(e<low[4]||e>high[4])continue;
    const pred=value([a,b,c,d,e]);
    tested++;
    if(!pred.supported)continue;
    feasible++;
    maxMean=Math.max(maxMean,contribution(pred.budget)-baseline);
    maxLower=Math.max(maxLower,pred.lo);
  }
  for(const x of [best,guard]) {
    assert.deepEqual([sum(x.budget),x.supported,x.examined,x.feasible],[100,true,tested,feasible]);
    assert(x.budget.every((v,i)=>Number.isInteger(v)&&v>=floor[i]));
    eq(x.delta,value(x.budget).delta);
  }
  eq(best.delta,maxMean); eq(guard.lo,maxLower);
  const onlyBase=marketBest(market,'mean',[...market.base]);
  assert.deepEqual([...onlyBase.budget],market.base);
  assert.equal(marketBest(market,'mean',[100,1,1,1,1]),null);
  assert.throws(()=>marketBest(market,'invalid'));
  for (const bad of [null,[],[30,25,20,5,21],[30,25,20,5,9],[30,25,20,5,19.5],
    [30,25,25,-1,20],[30,25,20,5,'20'],[30,25,20,5,NaN]]) assert.throws(()=>value(bad));

  // Recreate the board's accounting without trusting a displayed subtotal.
  function checkPlan(input) {
    const z=runDecision(input);
    const {marketing:m,field:f,inputs:s,finance:r,incentive:pay}=z;
    assert.equal(z.synthetic,true);
    assert.equal(z.asOfWeek,156);
    assert.deepEqual([...z.weeks],[157,169]);
    assert.deepEqual([f.sites,f.hoursReserved,sum(f.repAllocation)],[720,100,f.staff]);
    eq(f.extraSalary,(s.staff-24)*resources.salary);
    eq(r.savings,100-sum(m.spend));
    eq(m.salesDelta,m.unitDelta*s.price/1e6);
    eq(m.marginDeltaAfterSpend,m.salesDelta*s.margin+r.savings);
    eq(r.compensationDelta,f.extraSalary+pay.mean-pay.baselineMean);
    const cost=(80-f.firstVisits-f.thirdVisits)*s.displacedValueK/1000;
    const net=m.marginDeltaAfterSpend-r.compensationDelta-cost;
    eq(r.displacedCostAssumption,cost);
    eq(r.changeBeforeExtraRoutineVisits,net);
    eq(r.optionalNonoverlapSensitivity,net+f.extraRoutineVisits*s.visitValueK/1000);
    assert([r.modelRiskAtMeanPay,m.lossProbability,pay.overBudget].every(prob));
    const prediction=value(m.spend);
    eq(r.modelRiskAtMeanPay,cdf(prediction,
      (r.compensationDelta+cost-r.savings)*1e6/(s.price*s.margin)));
    eq(m.lossProbability,cdf(prediction,-r.savings*1e6/(s.price*s.margin)));
    assert.equal(pay.draws,resources.icTrials);
    return z;
  }
  const ref=checkPlan({});
  assert.deepEqual([ref.field.firstVisits,ref.field.thirdVisits,ref.field.followupDone,
    ref.finance.changeBeforeExtraRoutineVisits],[40,40,60,0]);
  const gap={budget:[40,20,15,5,20],policy:3,pool:false,skew:true};
  const local=checkPlan(gap), shared=checkPlan({...gap,pool:true,opportunity:20});
  assert.deepEqual([local.field.followupDone,local.field.spareHours,local.decision],[106,9,'capacity']);
  assert.deepEqual([shared.field.followupDone,shared.field.spareHours,shared.decision],[120,2,'outside']);
  eq(shared.finance.displacedCostAssumption,.72);
  eq(shared.marketing.unitDelta,local.marketing.unitDelta);
  const hire={staff:29,align:true,budget:[24,25,20,5,20]};
  const funded=checkPlan(hire);
  assert.deepEqual([funded.finance.savings,funded.field.extraSalary],[6,12.5]);
  assert(funded.finance.compensationDelta>funded.finance.savings);
  assert.equal(funded.field.hoursReserved,ref.field.hoursReserved);
  assert.equal(checkPlan({staff:18,value:200}).decision,'service');
  assert.equal(checkPlan({response:-.15}).decision,'behavior');
  assert.deepEqual(plain(runDecision(shared.replay)),plain(shared));
  const changed=checkPlan({...hire,value:0,bias:.14,entry:.8,slope:3,cap:1.5,icBudget:0});
  eq(changed.marketing.unitDelta,funded.marketing.unitDelta);
  eq(changed.finance.changeBeforeExtraRoutineVisits,changed.finance.optionalNonoverlapSensitivity);
  assert.equal(changed.incentive.overBudget,1);
  // No marketing pilot for a reduction in pay alone or a staffing-only change.
  const payCut=checkPlan({slope:0,cap:1});
  eq(payCut.marketing.unitDelta,0);
  assert(payCut.finance.changeBeforeExtraRoutineVisits>1.70);
  assert.equal(payCut.decision,'terms');
  assert.deepEqual([...payCut.reasons],['terms']);
  const moving=checkPlan({freq:1.5,mode:'opt',travel:1.2,fair:0});
  assert(moving.finance.changeBeforeExtraRoutineVisits>0);
  assert.equal(moving.decision,'allocation');
  assert.equal(ref.decision,'hold');
  assert.deepEqual([...local.reasons],['capacity','outside','campaign']);
  for(const x of [local,shared]){
    assert.deepEqual([x.field.localOnly,x.field.withRemoteHelp,x.field.remoteGain,
      x.field.displacedCampaignVisits],[106,120,14,36]);
  }
  assert.deepEqual([...funded.reasons],['outside','funding','incentive','campaign']);
  eq(funded.finance.fundingGap,funded.finance.compensationDelta-6);
  eq(funded.incentive.overBudget,.6235);
  const simultaneous=checkPlan({...gap,policy:2});
  assert(simultaneous.reasons.includes('capacity')&&simultaneous.reasons.includes('floor'));
  const pass=checkPlan({budget:[...best.budget]});
  assert(pass.marketing.inSupport && pass.marketingChanged && pass.finance.campaignBeforePayroll>0);
  assert.equal(pass.decision,'pilot');
  assert.equal(pass.reasons.length,0);
  const mixed=checkPlan({budget:[...best.budget],cap:1});
  assert(mixed.finance.changeBeforeExtraRoutineVisits>0);
  assert.equal(mixed.decision,'terms');
  const badMix=checkPlan({budget:[30,26,19,5,20],cap:1,slope:0});
  assert(badMix.finance.campaignBeforePayroll<0&&badMix.finance.changeBeforeExtraRoutineVisits>0);
  assert(badMix.reasons.includes('campaign')&&badMix.decision!=='pilot');
  assert.deepEqual([...askPlan('Fund five hires',{},'en').comparison.reasons],[...funded.reasons]);
  console.log('Decision regressions passed, including a positive control and overlapping objections.');
  for(const bad of [{staff:41},{policy:4},{pool:1},{skew:'yes'},{price:0},{margin:1},
    {entry:0},{cap:0},{bias:-.21},{response:.16},{opportunity:-1}])
    assert.throws(()=>runDecision(bad));
  const trim=askPlan('Web講演会を20%削減',{},'ja');
  assert.deepEqual([...trim.comparison.marketing.spend],[24,28,23,5,20]);
  eq(trim.comparison.finance.savings,0);
  const hires=askPlan('Fund five hires',{},'en');
  assert.deepEqual(plain(hires.comparison),plain(funded));
  const activity=askPlan('Visit then webinar',{},'en');
  assert(activity.answer.includes('236')&&activity.answer.includes('3 of 20'));
  for (const q of ['Cut webinars by 21%','Add 8 reps','営業を15人増やす','',null])
    assert.equal(askPlan(q).ok,false);
  assert.equal(JSON.stringify(frame),before,'Mutated source data');
  console.log('Decision board:',overlaps,'matching plans,',extras,'capacity boundary plans,',
    resourceTests,'resource checks,',feasible,'supported budgets of',tested,'and integrated accounting verified.');
}

import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const mainFolder=fileURLToPath(new URL('../',import.meta.url));
// Refit the independent seed panels. Compare the full numeric result used by
// the UI and MCP against the new computation, including sign and denominator.
const python=process.platform==='win32'?'python':'python3';
const replay=JSON.parse(execFileSync(python,['-B','commercial/replication.py','--check'],
  {cwd:mainFolder,encoding:'utf8',timeout:120000}));
const published=readFileSync(new URL('../docs/commercial/board.html',import.meta.url),'utf8');
const reports=[...published.matchAll(/^const replication=(.+);$/gm)];
assert.equal(reports.length,1);
assert.deepEqual(JSON.parse(reports[0][1]),replay);
const brief=readFileSync(new URL('../commercial/README.md',import.meta.url),'utf8');
for(const [key,label] of [['all','All transitions'],['VW','Visit → webinar']]){
  const r=replay[key], m=r.log.means.map(v=>v.toFixed(5));
  const row='| '+[label,r.n.toLocaleString('en-US'),...m,r.log.two_vs_one.wins+'/20'].join(' | ')+' |';
  assert.equal(brief.split(row).length,2,'Incorrect replication result in the technical README');
}
assert(profile.includes('in '+replay.VW.log.two_vs_one.wins+' of 20 new simulations'));
console.log('Fresh-seed log loss, Brier scores, calibration and displayed study results verified.');
for (const [command,args] of [
  [process.execPath,['commercial/pai.mjs','--test']],
  [process.platform==='win32'?'python':'python3',['-B','commercial/board.py']]
]) execFileSync(command,args,{cwd:mainFolder,stdio:'inherit',timeout:210000});
