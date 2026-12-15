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
