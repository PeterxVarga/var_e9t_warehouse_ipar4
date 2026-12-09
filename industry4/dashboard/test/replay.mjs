/** Browser/transport acceptance using captured, historical physical-trial MQTT messages.
 * The broker is a disposable local test broker, not the live simulation.
 */
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import net from 'node:net';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { setTimeout as sleep } from 'node:timers/promises';
import { Aedes } from 'aedes';
import { chromium } from 'playwright';
import mqtt from 'mqtt';

const [input, output] = process.argv.slice(2);
if (!input || !output) throw Error('Usage: node test/replay.mjs <mqtt.jsonl> <new output directory>');
await fs.mkdir(output);
const source = path.resolve(import.meta.dirname, '..');
const rows = (await fs.readFile(input, 'utf8')).trim().split('\n').map(JSON.parse);
assert(rows.length > 10);
const root = await fs.mkdtemp(path.join(os.tmpdir(), 'warehouse-node-red-replay-'));
let broker, server, publisher, runtime, browser, page;
let logs = '';
const port = 1880;
const url = 'http://127.0.0.1:' + port;
const poll = async (predicate, label, timeout=15000) => {
 const end=Date.now()+timeout;
 while(Date.now()<end) { try { const r=await predicate(); if(r) return r } catch(_) {} await sleep(100); }
 throw Error('Timeout: '+label+'\n'+logs.slice(-4000));
};
const snapshot=async()=>{const r=await fetch(url+'/api/snapshot');if(!r.ok)throw Error(r.status);return r.json()};
try {
 broker=await Aedes.createBroker();
 server=net.createServer(broker.handle);
 server.listen(1883,'127.0.0.1');
 await once(server,'listening');
 for (const f of ['flows.json','settings.js','supervision.js','package.json']) await fs.copyFile(path.join(source,f),path.join(root,f));
 await fs.symlink(path.join(source,'node_modules'),path.join(root,'node_modules'));
 runtime=spawn(process.execPath,[path.join(source,'node_modules/node-red/red.js'),'--userDir',root,'--settings',path.join(root,'settings.js')],{cwd:root,env:{...process.env,WAREHOUSE_DASHBOARD_BIND:'127.0.0.1',WAREHOUSE_DASHBOARD_PORT:String(port)},stdio:['ignore','pipe','pipe']});
 runtime.stdout.on('data',d=>logs+=d);runtime.stderr.on('data',d=>logs+=d);
 const initial=await poll(async()=>{let s=await snapshot();return s.connected && s},'Node-RED broker connected',30000);
 assert.equal(initial.state,null);
 await sleep(300);
 publisher=mqtt.connect('mqtt://127.0.0.1:1883',{clientId:'warehouse-test-replay',clean:true,reconnectPeriod:0,protocolVersion:4});
 await once(publisher,'connect');
 browser=await chromium.launch({executablePath:process.env.WAREHOUSE_CHROMIUM || '/usr/bin/chromium-browser',headless:true,chromiumSandbox:true});
 page=await browser.newPage({viewport:{width:1440,height:950}});
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.goto(url+'/dashboard/overview');
 await page.locator('.warehouse-monitor').waitFor({timeout:20000});
 const sent={state:0,odometry:0,command:0};
 for(const row of rows) {
   const kind=row.topic.split('/').at(-1);assert(kind in sent);assert.equal(row.retained,false);
   await publisher.publishAsync(row.topic,row.payload,{qos:row.qos,retain:false});
   sent[kind]++;
   // Keep the final live snapshot observable, but compress the historical timing.
   if(kind==='state')await sleep(100);
 }
 const live=await poll(async()=>{let s=await snapshot();return s.counts.state===sent.state && s.counts.odometry===sent.odometry && s.counts.command===sent.command && s.state?.startsWith('FAULT:') && s.position && s.command?.linear===0 && s.command?.angular===0 && s},'all replayed messages and current fault',5000);
 assert.equal(live.rejected,0);
 const expected=rows.filter(r=>r.topic.endsWith('/state')).map(r=>r.payload).filter((v,i,a)=>i===0||v!==a[i-1]);
 assert.deepEqual(live.events.map(e=>e.state),expected);
 await page.locator('.wm-cards section').first().getByText(/FAULT:/).waitFor({timeout:1000});
 await page.screenshot({path:path.join(output,'live-replayed-fault.png'),fullPage:true});
 await sleep(2300);
 const stale=await snapshot();assert.equal(stale.state,null);assert.equal(stale.position,null);assert.equal(stale.command,null);
 assert.equal(stale.freshness,'STALE');assert.deepEqual(stale.events,live.events);
 await page.getByText('ISMERETLEN',{exact:true}).waitFor({timeout:3000});
 await page.screenshot({path:path.join(output,'stale-replayed-fault.png'),fullPage:true});
 assert.equal(errors.length,0,errors.join('\n'));
 const admin=await fetch(url+'/flows');assert.equal(admin.status,404);
 await fs.writeFile(path.join(output,'result.json'),JSON.stringify({scope:'Historical real MQTT capture replay through disposable Aedes broker, actual Node-RED/FlowFuse/browser; not concurrent robot simulation',source:input,sent,live,stale,adminStatus:admin.status,browserErrors:errors,passed:true},null,2)+'\n');
 console.log('REPLAY_BROWSER_PASS',JSON.stringify({sent,live:live.freshness,stale:stale.freshness,events:live.events.map(e=>e.state),rejected:live.rejected,adminStatus:admin.status}));
} finally {
 if(browser) await browser.close();
 if(publisher) await publisher.endAsync(true).catch(()=>{});
 if(runtime && runtime.exitCode===null){runtime.kill('SIGTERM');await Promise.race([once(runtime,'exit'),sleep(3000)]);if(runtime.exitCode===null)runtime.kill('SIGKILL')}
 if(broker)await new Promise(resolve=>broker.close(resolve));
 if(server)server.close();
 await fs.writeFile(path.join(output,'node-red.log'),logs);
 await fs.rm(root,{recursive:true,force:true});
}
