const {readFileSync}=require('node:fs');
const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');

const source=readFileSync('dist/market.js','utf8');
const app=readFileSync('dist/app.js','utf8');
const now=Date.parse('2026-12-22T18:00:00Z');
const fixture={schema:'macro-pressure-v1',status:'ok',as_of:'2026-12-22',
  valid_until:'2026-12-24T21:30:00Z',state:'pressure',last_event:{kind:'pressure',date:'2026-12-21'}};
const url='https://raw.githubusercontent.com/Usubillaga/InvestorAce/macro-pressure-data/latest.json';

function context(extra={}) {
  const ctx=vm.createContext({
    data:{scorecard:[],market:{moves:[]}},instrument:'SPY',chartMode:'archive',
    esc:String,n:String,pct:String,badge:()=>'',button:()=>'',panelHead:()=>'',cells:()=>'',day:String,
    AbortSignal, Date:class extends Date {static now(){return now;}},...extra,
  });
  vm.runInContext(source+'\nbreadthBlock=()=>""; marketPlot=()=>""; quoteState=()=>""; freshQuote=()=>false;',ctx);
  return ctx;
}

test('Market tab includes a separate German card; the Overview does not',()=>{
  const ctx=context();
  const html=vm.runInContext('marketPanel({creditRegime:true,macroPressure:true})',ctx);
  assert.match(html,/data-macro-pressure/);
  assert.match(html,/Makro-Stressalarm/);
  assert.match(html,/Nicht verfügbar/);
  assert.match(html,/Kein Handelssignal/);
  assert.match(html,/data-credit-regime/);
  assert.doesNotMatch(vm.runInContext('marketPanel()',ctx),/data-macro-pressure/);
  assert.match(app,/marketPanel\(\{creditRegime:true,macroPressure:true\}\)/);
  assert.match(app,/mountMarketMacroPressure\(main\)/);
});

test('Fresh payload states and last confirmed transition are distinct',()=>{
  const ctx=context({p:fixture,now});
  const get=payload=>{ ctx.p=payload; return vm.runInContext('macroPressureStatus(p, now)',ctx); };
  assert.match(get(fixture),/Druck bestätigt.*2026-12-22.*letzter Wechsel.*2026-12-21/i);
  assert.match(get({...fixture,state:'relief',last_event:{kind:'relief',date:'2026-12-21'}}),/Entlastung bestätigt/);
  assert.match(get({...fixture,state:'monitoring',last_event:null}),/Beobachtung/);
});

test('Stale or malformed payloads never indicate current pressure or relief',()=>{
  const ctx=context({p:fixture,now});
  for (const payload of [null,{...fixture,status:'unavailable'},{...fixture,valid_until:'2026-12-22T18:00:00Z'},
    {...fixture,valid_until:'2026-12-24'},{...fixture,valid_until:'2026-12-24T21:60:00Z'},
    {...fixture,as_of:'2026-11-31'},{...fixture,as_of:'2026-12-23'},{...fixture,state:'toString'},
    {...fixture,last_event:{kind:'relief',date:'2026-12-21'}},
    {...fixture,last_event:{kind:'pressure',date:'2026-12-23'}},{...fixture,last_event:{kind:'pressure',date:'<svg>'}}]){
    ctx.p=payload;
    const label=vm.runInContext('macroPressureStatus(p, now)',ctx);
    assert.match(label,/Nicht verfügbar|Veraltet/);
    assert.doesNotMatch(label,/Druck bestätigt|Entlastung bestätigt|<svg>/);
  }
});

test('Fresh network response hydrates the Market card; repeated mount reuses the result',async()=>{
  const node={textContent:'',isConnected:true};
  const calls=[];
  const root={querySelector:s=>s==='[data-macro-pressure-status]'?node:null};
  const ctx=context({root,fetch:async(href,options)=>{calls.push([href,options.credentials]);return {ok:true,json:async()=>fixture};}});
  await vm.runInContext('mountMarketMacroPressure(root)',ctx);
  assert.match(node.textContent,/Druck bestätigt/);
  await vm.runInContext('mountMarketMacroPressure(root)',ctx);
  assert.deepEqual(calls,[[url,'omit']]);
});
