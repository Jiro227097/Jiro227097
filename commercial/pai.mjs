/**
 * Read-only adapter for the synthetic Aomisaki board. Node.js 20+, no packages.
 *
 *   node commercial/pai.mjs                     # MCP over STDIO
 *   node commercial/pai.mjs --test              # protocol and board checks
 *   node commercial/pai.mjs --ask 'Web講演会を20%削減' ja
 *   node commercial/pai.mjs --ask 'Compare plans' en '{"staff":29}'
 *
 * Use the absolute path to this file in a local client's stdio configuration.
 * Only use the version-controlled board shipped with this script. Its engine
 * is trusted application code. Node's vm isolates globals, not hostile code.
 * The file path is fixed. Tool arguments cannot specify code, files or URLs.
 * No model call, credentials, web server, persistence or order placement.
 * A successful protocol test is NOT a live PAI inference or integration test.
 */
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {once} from 'node:events';
import {runInNewContext} from 'node:vm';

const FILE = new URL('../docs/commercial/board.html', import.meta.url);
const MAX_LINE = 65536;
const versions = ['2025-06-18', '2025-11-25', '2025-03-26', '2024-11-05'];
const serverInfo = {name: 'aomisaki-planning', version: '1.0.0'};
const own = (obj, key) => Object.hasOwn(obj, key);
const object = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const keys = (v, allowed) => object(v) && Object.keys(v).every(k => allowed.includes(k));
const requireThat = (ok, message) => { if (!ok) throw new TypeError(message); };
const validString = x => typeof x === 'string' && !/[\uD800-\uDFFF]/u.test(x);
const questionOK = q => validString(q) && q.trim().length > 0 && [...q].length <= 240 &&
  !/[\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/u.test(q);

// First validate grammar. A second pass checks for duplicate decoded keys
// (including escaped spellings), nesting and JSON numbers outside JS range.
function parse(text) {
  const value = JSON.parse(text);
  const stack = [];
  for (const [token] of text.matchAll(/"(?:[^"\\]|\\.)*"|[{}[\]]|-?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?|:/g)) {
    if (token === '{' || token === '[') {
      stack.push({seen: new Set()});
      requireThat(stack.length <= 32, 'JSON nesting limit');
    } else if (token === '}' || token === ']') {
      stack.pop();
    } else if (token === ':') {
      const {seen, last} = stack.at(-1);
      requireThat(!seen.has(last), 'Duplicate key');
      seen.add(last);
    } else if (token.startsWith('"')) {
      const s = JSON.parse(token);
      requireThat(validString(s), 'Invalid Unicode');
      if (stack.length) stack.at(-1).last = s;
    } else {
      requireThat(Number.isFinite(Number(token)), 'Invalid number');
    }
  }
  return value;
}

const integer = (minimum, maximum) => ({type:'integer', minimum, maximum});
const number = (minimum, maximum) => ({type:'number', minimum, maximum});
const bool = {type:'boolean'};
const budget = {
  type:'array', items:integer(0,100), minItems:5, maxItems:5,
  description:'Integer JPY millions, total 90–100. Order: webinar, regional, media, email, on-demand.'
};
const scenario = {
  type:'object', additionalProperties:false,
  properties:{
    mode:{type:'string',enum:['fixed','opt'],description:'Fixed reference allocation or optimized staffing. Headcount or boundary changes trigger optimization.'},
    slow:{...bool,description:'Halve follow-up demand response to webinar spend.'},
    opportunity:{...number(0,200),description:'Displaced campaign visit margin in JPY thousands.'},
    staff:{...integer(18,40),description:'Field headcount.'}, budget,
    align:{...bool,description:'Allow territory boundary changes.'},
    entry:{...number(.4,.95),description:'Incentive eligibility threshold, as a ratio.'},
    slope:number(0,5), cap:number(1,3),
    pool:{...bool,description:'Allow remote help from another region.'},
    policy:{...integer(0,3),description:'Visit plan A=0, B=1, C=2, D=3.'},
    travel:{...number(.6,1.5),description:'Travel-time multiplier.'},
    freq:{...number(.6,1.5),description:'Requested visit frequency multiplier.'},
    fair:{...number(0,3),description:'Penalty for imbalanced workloads.'},
    value:{...number(0,200),description:'Assumed contribution per extra visit in JPY thousands.'},
    bias:{...number(-.2,.2),description:'Quota tilt in region 1, as a ratio.'},
    response:{...number(-.15,.15),description:'Hypothetical performance change, as a ratio.'},
    icBudget:{...number(0,40),description:'Incentive budget in JPY millions.'},
    price:{...number(1000,20000),description:'Selling price in yen per unit.'},
    margin:{...number(.1,.9),description:'Contribution margin fraction.'},
    skew:{...bool,description:'Concentrate campaign requests in region 1.'}
  }
};
function validate(input) {
  const specs = scenario.properties;
  requireThat(keys(input, Object.keys(specs)), 'Invalid scenario fields');
  for (const [key,value] of Object.entries(input)) {
    const {type, minimum, maximum} = specs[key];
    if (key === 'budget') {
      requireThat(Array.isArray(value) && value.length === 5 &&
        value.every(x => Number.isInteger(x) && x >= 0 && x <= 100), 'Invalid budget');
      const total = value.reduce((a,b) => a+b,0);
      requireThat(total >= 90 && total <= 100, 'Budget total outside 90–100');
    } else if (type === 'string') {
      requireThat(specs[key].enum.includes(value), 'Unknown allocation mode');
    } else if (type === 'boolean') {
      requireThat(typeof value === 'boolean', 'Expected boolean');
    } else {
      requireThat((type === 'integer' ? Number.isInteger(value) : Number.isFinite(value))
        && value >= minimum && value <= maximum, 'Invalid numeric input');
    }
  }
  return input;
}
const annotations = {readOnlyHint:true, destructiveHint:false, idempotentHint:true, openWorldHint:false};
const tools = [
  {name:'aomisaki_compare', annotations,
   description:'Calculate a synthetic planning scenario using the public Aomisaki board. Omitted fields use board defaults. Preserve assumptions and uncertainty when explaining results.',
   inputSchema:{type:'object', properties:{input:scenario}, additionalProperties:false}},
  {name:'aomisaki_ask', annotations,
   description:'Ask the board a supported planning question in Japanese or English. No LLM call. Examples: Web講演会を20%削減, Add 5 reps, Bonus risk. If ok is false, do not invent an answer.',
   inputSchema:{type:'object', additionalProperties:false, required:['question'],
     properties:{input:scenario, question:{type:'string', minLength:1, maxLength:240},
       lang:{type:'string',enum:['ja','en']}}}}
];
function script(page, id) {
  const candidates = [...page.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)]
    .filter(m => new RegExp('(?:^|\\s)id=["\\x27]'+id+'["\\x27](?:\\s|$)').test(m[1]));
  requireThat(candidates.length === 1 && candidates[0][2].trim(), 'Missing or duplicated board block');
  return candidates[0][2];
}
function board(page) {
  const payload = script(page,'board-data');
  const engine = script(page,'engine');
  requireThat(object(parse(payload)), 'Invalid snapshot');
  // A fresh context for every call. Data and arguments enter as JSON text,
  // not as host objects or executable fragments. No filesystem in the engine.
  return (input, ask) => {
    validate(input);
    const args = JSON.stringify({input,ask});
    const result = runInNewContext(`(() => {
      "use strict";
      const DATA = JSON.parse(__payload);
      ${engine}
      const req = JSON.parse(__args);
      const value = req.ask ? askPlan(req.ask.question,req.input,req.ask.lang) : runDecision(req.input);
      if (!value || typeof value !== "object" || Array.isArray(value) || typeof value.then === "function")
        throw new Error("Expected synchronous object");
      return JSON.stringify(value, (_,v) => {
        if (typeof v === "number" && !Number.isFinite(v)) throw new Error("Non-finite result");
        return v;
      });
    })()`, {__payload:payload, __args:args}, {
      timeout:5000, contextCodeGeneration:{strings:false,wasm:false}, microtaskMode:'afterEvaluate'
    });
    requireThat(typeof result === 'string' && Buffer.byteLength(result) <= 2**20, 'Invalid output');
    const value = parse(result);
    requireThat(object(value) && (!ask || (typeof value.ok === 'boolean' &&
      validString(value.answer) && value.answer.trim())), 'Invalid engine contract');
    return value;
  };
}
function callTool(params, run) {
  requireThat(keys(params,['name','arguments','_meta']) && tools.some(t=>t.name===params.name),
    'Unknown tool');
  const args = own(params,'arguments') ? params.arguments : {};
  const ask = params.name === 'aomisaki_ask';
  requireThat(keys(args,ask ? ['question','lang','input'] : ['input']), 'Invalid arguments');
  const input = validate(own(args,'input') ? args.input : {});
  const lang = own(args,'lang') ? args.lang : 'ja';
  if (ask) requireThat(questionOK(args.question) && ['ja','en'].includes(lang), 'Invalid question');
  try {
    const response = run(input, ask ? {question:args.question,lang} : null);
    return {content:[{type:'text', text:JSON.stringify(response)}],
            isError:ask && !response.ok};
  } catch {
    return {content:[{type:'text',text:'Board calculation failed. Verify the scenario and local board version.'}],
            isError:true};
  }
}
const failure = (code,message,id=null) => ({jsonrpc:'2.0',id,error:{code,message}});
const malformed = () => failure(-32700,'Parse error');

function session(run) {
  let state = 'new';
  return line => {
    let msg;
    try { msg = parse(line); } catch { return malformed(); }
    if (!keys(msg,['id','jsonrpc','method','params']) || msg.jsonrpc !== '2.0' ||
        !validString(msg.method) || !msg.method) return failure(-32600,'Invalid request');
    const {id,method,params={}} = msg;
    if (!own(msg,'id')) {
      if (method === 'notifications/initialized' && state === 'starting' && object(params))
        state = 'ready';
      return;
    }
    if (!Number.isSafeInteger(id) && !validString(id))
      return failure(-32600,'Invalid request');
    const ok = result => ({jsonrpc:'2.0',id,result});
    if (!object(params) || (own(params,'_meta') && !object(params._meta)))
      return failure(-32602,'Invalid params',id);
    if (method === 'ping') return ok({});
    if (method === 'initialize' && state === 'new') {
      const {protocolVersion,capabilities,clientInfo} = params;
      if (!validString(protocolVersion) || !protocolVersion || !object(capabilities) ||
          !object(clientInfo) || !validString(clientInfo.name) || !validString(clientInfo.version))
        return failure(-32602,'Invalid params',id);
      state = 'starting';
      return ok({protocolVersion:versions.includes(protocolVersion) ? protocolVersion : versions[0],
                 capabilities:{tools:{listChanged:false}},serverInfo});
    }
    if (state !== 'ready') return failure(-32002,'Not initialized',id);
    if (method === 'tools/list' && keys(params,['_meta'])) return ok({tools});
    if (method === 'tools/call') {
      try { return ok(callTool(params,run)); }
      catch { return failure(-32602,'Invalid params',id); }
    }
    return method === 'tools/list' ? failure(-32602,'Invalid params',id)
      : failure(-32601,'Method not found',id);
  };
}
async function serve(dispatch) {
  const pref = Buffer.alloc(MAX_LINE);
  const decode = new TextDecoder('utf-8',{fatal:true});
  let length = 0;
  for await (const chunk of process.stdin) {
    for (const octet of chunk) {
      if (octet !== 10) {
        if (length < MAX_LINE) pref[length] = octet;
        if (length <= MAX_LINE) length++;
        continue;
      }
      let response;
      try {
        response = length > MAX_LINE ? malformed() : dispatch(decode.decode(pref.subarray(0,length)));
      } catch { response = malformed(); }
      length = 0;
      if (response && !process.stdout.write(JSON.stringify(response)+'\n'))
        await once(process.stdout,'drain');
    }
  }
}
const questions = {
  ja:['Web講演会を20%削減','営業を5人増やす','今の案','超過確率','面談と講演会'],
  en:['Cut webinars by 20%','Add 5 reps','Compare plans','Bonus risk','Visit then webinar']
};

function test(run) {
  const send = session(run);
  const request = (method,params={}) => send(JSON.stringify({jsonrpc:'2.0',id:1,method,params}));
  const tool = (name,args) => request('tools/call',{name,arguments:args});
  const compare = input => tool(tools[0].name,{input});
  assert.equal(request('tools/list').error.code,-32002);
  assert.equal(send('{').error.code,-32700);
  assert.equal(send('{"id":0,"\\u0069d":1}').error.code,-32700);
  assert.equal(send('[]').error.code,-32600);
  assert.equal(send('{"id":null,"jsonrpc":"2.0","method":"ping"}').error.code,-32600);
  assert.equal(request('initialize').error.code,-32602);
  assert.equal(request('initialize',{protocolVersion:versions[0],clientInfo:{name:'self',version:'1'},
    capabilities:{}}).result.protocolVersion,versions[0]);
  assert.equal(request('tools/list').error.code,-32002);
  assert.equal(send('{"jsonrpc":"2.0","method":"notifications/initialized"}'),undefined);
  assert.equal(request('tools/list').result.tools.length,2);
  assert.equal(request('tools/list',{cursor:'abc'}).error.code,-32602);
  assert.equal(request('anything').error.code,-32601);
  assert.equal(request('ping').id,1);
  assert.equal(tool('unknown',{}).error.code,-32602);
  const good = {staff:29,budget:[24,25,20,5,20],align:true,entry:.8,slope:2,cap:1.5,pool:true,policy:0,
    travel:1,freq:1,fair:1,value:30,bias:0,response:0,icBudget:12,price:5000,margin:.5,skew:true};
  validate(good);
  validate({mode:'opt',slow:true,opportunity:20});
  for (const item of [null,[],{staff:29.5},{staff:true},{staff:17},{staff:41},{entry:.951},{pool:1},
    {align:'true'},{policy:4},{cap:4},{slope:-1},{staff:'24'},{unknown:1},{constructor:1},
    {freq:1.51},{travel:.59},{fair:3.01},{value:201},{bias:-.201},{response:.151},
    {icBudget:40.1},{mode:'bad'},{slow:1},{opportunity:201},{price:999},{margin:1},{skew:1},
    {budget:[24,25,20,5,19.5]},{budget:[30,25,20,5,21]},{budget:[10,25,20,5,20]},
    {budget:[30,25,20,5,20,0]},{budget:[30,-1,25,25,20]}])
    assert.equal(compare(item).error.code,-32602);
  for (const item of [{},{question:''},{question:' '},{question:'x'.repeat(241)},
    {question:'test',lang:'fr'},{question:'x',input:null},{question:'x',foo:true}])
    assert.equal(tool(tools[1].name,item).error.code,-32602);
  assert.equal(compare({}).result.isError,false);
  assert.equal(compare(good).result.isError,false);
  for (const [lang,samples] of Object.entries(questions)) for (const question of samples) {
    const result = tool(tools[1].name,{question,lang}).result;
    assert.equal(result.isError,false,question);
    assert.equal(parse(result.content[0].text).ok,true);
  }
  assert.equal(tool(tools[1].name,{question:'xyzzy',lang:'en'}).result.isError,true);
}

function mock() {
  const page = '<script id="board-data" type="application/json">{"v":3}</script>' +
    '<script id="engine">function runDecision(input){return {...input,v:DATA.v}}' +
    'function askPlan(q,x,l){return {ok:q!=="xyzzy",answer:l+q,input:x}}</script>';
  assert.throws(()=>board(page + page));
  assert.throws(()=>board(page.replace('{"v":3}', '{"v":3,"v":1}')));
  const run = board(page);
  assert.equal(run({staff:33},null).staff,33);
  assert.equal(run({},null).v,3);
  test(run);
}

const [mode,...args] = process.argv.slice(2);
if (mode === '--mock-test') {
  mock();
  console.log('MCP mock checks passed. No live board or model was tested.');
} else {
  const run = board(readFileSync(FILE,'utf8'));
  if (mode === '--test') {
    mock();
    test(run);
    console.log('MCP protocol, board comparison and 10 bilingual prompts passed. No live model tested.');
  } else if (mode === '--ask' && args.length >= 1 && args.length <= 3) {
    const [question, lang='ja', input='{}'] = args;
    const result = callTool({name:tools[1].name,arguments:{question,lang,input:parse(input)}},run);
    console.log(result.content[0].text);
    if (result.isError) process.exitCode = 2;
  } else if (mode === undefined) {
    await serve(session(run));
  } else {
    throw new Error('Usage: node commercial/pai.mjs [--test | --ask question [ja|en] [JSON]]');
  }
}
