const test=require('node:test'),assert=require('node:assert/strict'),C=require('../site/colors.js');test('identical color distance is zero',()=>assert.equal(C.distance('#FF0000','#ff0000'),0));test('nearest returns closest and empty safe',()=>{assert.equal(C.nearest('#FF0000',[{color:'#0000ff',code:'B'},{color:'#fe0000',code:'R'}]).code,'R');assert.equal(C.nearest('#FF0000',[]),null)});test('extracts dominant opaque colors',()=>assert.deepEqual(C.extract(Uint8Array.from([255,0,0,255,255,0,0,255,0,0,255,255,0,255,0,0])),['#FF0000','#0000FF']));test('valid generated palette',()=>{for(let i=0;i<100;i++)assert.ok(C.generate('random').every(h=>/^#[\dA-F]{6}$/.test(h)));assert.equal(C.generate('cozy').length,6)});test('rejects invalid color',()=>assert.throws(()=>C.lab('bad')));test('reroll keeps locked colors and changes each unlocked color even at RGB boundaries',()=>{
  const original=['#000000','#FFFFFF','#C59491'];
  const result=C.reroll(original,[false,true,false],()=>0);
  assert.deepEqual(result,['#0D0D0D','#FFFFFF','#B88784']);
  assert.deepEqual(original,['#000000','#FFFFFF','#C59491']);
  assert.deepEqual(C.reroll(['#FFFFFF'],[false],()=>.95),['#D5D5D5']);
});
test('an unknown prototype property falls back to a regular random palette',()=>{
  assert.equal(C.generate('constructor').length,6);
});
