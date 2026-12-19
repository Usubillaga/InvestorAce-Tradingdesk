const {readFileSync}=require('node:fs');
const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const source=readFileSync('dist/market.js','utf8');
const readPanel=(value,now=1_800_000_000_000)=>{
  const context={breadth:value,finite:Number.isFinite,day:x=>x,pct:x=>x.toFixed(2)+' %',Date:{now:()=>now,parse:Date.parse},esc:x=>x,n:x=>x.toFixed(2)};
  return vm.runInNewContext(source+'\nrspBreadthPanel(breadth)',context);
};
const data={schema:'rsp-spy-breadth-v1',status:'ok',expected_as_of:'2026-12-14',as_of:'2026-12-14',fresh_until:1_800_000_001,ratio:{1:0.3,20:1.75,63:-2},rsp20:-1,spy20:-2.7,
  chart:Array.from({length:64},(_,i)=>[new Date(Date.UTC(2026,9,12+i)).toISOString().slice(0,10),100+i/10])};
test('dated adjusted relative performance, basic backtest and chart',()=>{
  const text=readPanel(data);
  assert.match(text,/RSP \/ SPY/);
  assert.match(text,/1\.75 %/);
  assert.match(text,/2026-12-14/);
  assert.match(text,/kein (Kaufsignal|Handelssignal)/i);
  assert.match(text,/3 von 10/);
  assert.match(text,/<polyline/);
});
test('stale last verified result is marked, never called a fresh reading',()=>{
  const text=readPanel(data,1_800_000_002_000);
  assert.match(text,/Veraltet/);
  assert.match(text,/2026-12-14/);
});
test('unavailable or malformed feed never turns into a neutral 0 percent quote',()=>{
  for (const payload of [null,{...data,ratio:{20:null}}, {...data,chart:[[data.as_of,100]]}]) {
    const text=readPanel(payload);
    assert.match(text,/Nicht verfügbar/);
    assert.doesNotMatch(text,/0\.00 %|<polyline/);
  }
});

test('Market route provides an explicit German unavailable fallback with official OFR link',()=>{
  const ctx=vm.createContext({
    data:{scorecard:[],market:{moves:[]}},state:{},instrument:'SPY',chartMode:'archive',
    sessionData:null,esc:String,n:String,pct:String,badge:()=>'',button:()=>'',panelHead:()=>'',cells:()=>'',day:String,
  });
  vm.runInContext(source+'\nbreadthBlock=()=>""; marketPlot=()=>""; quoteState=()=>""; freshQuote=()=>false;',ctx);
  const html=vm.runInContext('marketPanel({creditRegime:true})',ctx);
  assert.match(html,/data-credit-regime\b[^>]*data-lang="de"/);
  assert.match(html,/Nicht verfügbar/i);
  assert.match(html,/https:\/\/www\.financialresearch\.gov\/financial-stress-index\//);
  assert.doesNotMatch(vm.runInContext('marketPanel()',ctx),/data-credit-regime/);
});

test('native Market route hydrates only from the fixed same-origin script once and preserves the in-memory ICE form',()=>{
  const app=readFileSync('dist/app.js','utf8');
  const paint=app.slice(app.indexOf('function paint('),app.indexOf('function show('));
  const scripts=[], mounts=[], calls=[], input={value:'3.85',focus:()=>calls.push('focus')};
  let node=null;
  const makeNode=()=>({contains:x=>x===input,replaceWith(previous){node=previous;}});
  const main={
    set innerHTML(html){node=html.includes('data-credit-regime')?makeNode():null;},
    querySelector(selector){return selector==='[data-credit-regime]'?node:null;},
    focus(){},
  };
  const nav={children:[{}],querySelector:()=>({textContent:'Market',hasAttribute:()=>true})};
  const doc={
    activeElement:null,querySelector:selector=>selector==='#main'?main:null,
    createElement:()=>({addEventListener(e,f){this[e]=f;}}),
    getElementById:id=>scripts.find(s=>s.id===id),
    head:{append(s){scripts.push(s);}},
  };
  const window={};
  const ctx=vm.createContext({
    document:doc,window,main,DeskPanic:{label:()=>''},state:{page:'overview'},data:{scorecard:[],market:{moves:[]}},snapshotFailed:false,sessionData:null,
    header:()=>'',sessionBook:()=>'',overview:()=>'',scannerPage:()=>'',live:()=>'',paperPage:()=>'',evidencePage:()=>'',scorePage:()=>'',journal:()=>'',route:()=>{},
    icon:()=>'',notice:()=>'',esc:String,n:String,pct:String,badge:()=>'',button:()=>'',panelHead:()=>'',cells:()=>'',day:String,
    $:id=>id==='#nav'?nav:(id==='#main'?main:{classList:{toggle(){}}}),
  });
  vm.runInContext(source+'\nbreadthBlock=()=>""; marketPlot=()=>""; quoteState=()=>""; freshQuote=()=>false;\n'+paint,ctx);
  vm.runInContext('paint()',ctx);
  assert.equal(scripts.length,0);
  vm.runInContext('state.page="market"; paint()',ctx);
  assert.equal(scripts.length,1);
  assert.equal(scripts[0].src,'/InvestorAce/credit-regime/panel.js');
  const previous=node;
  node.input=input;
  doc.activeElement=input;
  window.InvestorAceCreditRegime={mount:root=>mounts.push(root)};
  scripts[0].load();
  vm.runInContext('paint()',ctx);
  assert.equal(scripts.length,1);
  assert.equal(node,previous);
  assert.equal(node.input.value,'3.85');
  assert.equal(mounts.at(-1),main);
  assert.deepEqual(calls,['focus']);
});

// Keep the Market-view macro contract in the existing CI panel test entry point.
require('./test_macro_pressure_panel.cjs');
