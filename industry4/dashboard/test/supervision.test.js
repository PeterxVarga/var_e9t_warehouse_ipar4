'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { initial, accept, snapshot } = require('../supervision');
const connected = {status:{fill:'green',text:'node-red:common.status.connected'}};
const disconnected = {status:{fill:'red',text:'node-red:common.status.disconnected'}};
const msg = (kind,payload,qos=1,retain=false) => ({topic:'warehouse/telemetry/'+kind,payload,qos,retain});
const odom = (n=1,frame='odom') => msg('odometry',JSON.stringify({header:{frame_id:frame,stamp:{sec:n,nanosec:0}},pose:{pose:{position:{x:1,y:2}}}}),0);
const command = (v=0) => msg('command',JSON.stringify({linear:{x:v},angular:{z:0}}));
function live() {
 const s=initial(); accept(s,connected,0); accept(s,msg('state','TRACKING'),1);
 accept(s,odom(),2); accept(s,command(.1),3); return s;
}
test('live observation separates position, state and command',()=>{
 const r=snapshot(live(),4); assert.equal(r.freshness,'LIVE');assert.equal(r.state,'TRACKING');assert.equal(r.position.x,1);assert.equal(r.command.linear,.1);
});
test('stale telemetry cannot look current',()=>{
 const r=snapshot(live(),3000);assert.equal(r.freshness,'STALE');assert.equal(r.position,null);assert.equal(r.command,null);assert.equal(r.state,null);assert.equal(r.events.length,1);
});
test('reconnect discards live state and waits for a new state event',()=>{
 const s=live();accept(s,disconnected,4);assert.equal(snapshot(s,4).state,null);
 accept(s,connected,5);accept(s,odom(2),6);accept(s,command(),7);
 assert.equal(snapshot(s,7).freshness,'PARTIAL');assert.equal(snapshot(s,7).state,null);
 accept(s,msg('state','FAULT: stale'),8);assert.equal(snapshot(s,8).state,'FAULT: stale');
});
test('retained, invalid frame, and regressing timestamps are rejected',()=>{
 const s=live();accept(s,msg('state','TRACKING',1,true),4);assert.equal(snapshot(s,4).state,null);
 accept(s,odom(2,'world'),5);assert.equal(snapshot(s,5).position,null);
 accept(s,odom(0),6);assert.equal(snapshot(s,6).position,null);assert.equal(s.rejected,3);
});
test('invalid commands never replace current values',()=>{
 const s=live();accept(s,msg('command','{"linear":{"x":"0"},"angular":{"z":0}}'),4);
 assert.equal(snapshot(s,4).command,null);assert.equal(s.rejected,1);
});
test('QoS retransmission does not create duplicate state transition',()=>{
 const s=live();accept(s,msg('state','TRACKING'),4);assert.equal(s.events.length,1);
 assert.equal(s.counts.state,2);
});
test('unknown state and topic are rejected, histories stay bounded',()=>{
 const s=live();accept(s,msg('state','NOT_A_STATE'),4);
 accept(s,msg('other','foo'),5);assert.equal(s.rejected,2);assert.equal(snapshot(s,5).state,null);
 for(let i=0;i<200;i++)accept(s,msg('state',i%2?'TRACKING':'BLOCKED: edge'),6+i);
 assert.equal(s.events.length,16);
});
test('no mqtt output or control endpoints in the flow',()=>{
 const nodes=require('../flows.json');assert.equal(nodes.filter(n=>n.type==='mqtt in').length,1);
 assert.equal(nodes.filter(n=>n.type==='mqtt out').length,0);
 assert.deepEqual(nodes.filter(n=>n.type==='http in').map(n=>[n.method,n.url]),[['get','/api/snapshot']]);
 assert.equal(nodes.find(n=>n.type==='ui-template').passthru,false);
});
