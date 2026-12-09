"""Generate the reproducible Node-RED flow from the small dashboard widget."""
import json
from pathlib import Path
root = Path(__file__).resolve().parent
def node(id, type, **kw): return dict(id=id, type=type, **kw)
def flow(id,type,**kw): return node(id,type,z="warehouse",**kw)
nodes = [
    node("warehouse","tab",label="Warehouse read-only supervision",disabled=False,info="MQTT subscription only; no command or publishing nodes."),
    node("broker","mqtt-broker",name="Local simulation broker",broker="127.0.0.1",port="1883",clientid="warehouse-supervision-ui",autoConnect=True,usetls=False,protocolVersion="4",keepalive="10",cleansession=True,autoUnsubscribe=True),
    flow("mqtt-in","mqtt in",name="Three telemetry topics",topic="warehouse/telemetry/+",qos="1",datatype="utf8",broker="broker",nl=False,rap=True,rh=0,inputs=0,x=170,y=80,wires=[["accept"]]),
    flow("connection","status",name="Broker connection",scope=["mqtt-in"],x=170,y=140,wires=[["accept"]]),
    flow("accept","function",name="Validate and accumulate observations",func="const m = global.get('supervision'); const s = flow.get('observations') || m.initial(); flow.set('observations', m.accept(s, msg)); return null;",outputs=0,noerr=0,x=480,y=100,wires=[]),
    flow("tick","inject",name="Freshness and UI refresh",props=[{"p":"payload"}],repeat="0.5",crontab="",once=True,onceDelay=.1,topic="",payload="",payloadType="date",x=180,y=220,wires=[["snapshot"]]),
    flow("snapshot","function",name="Current snapshot",func="const m=global.get('supervision'); msg.payload=m.snapshot(flow.get('observations') || m.initial()); return msg;",outputs=1,noerr=0,x=460,y=220,wires=[["monitor"]]),
    flow("api","http in",name="Read-only evidence endpoint",url="/api/snapshot",method="get",upload=False,swaggerDoc="",x=180,y=300,wires=[["api-snapshot"]]),
    flow("api-snapshot","function",name="Read snapshot only",func="const m=global.get('supervision'); msg.payload=m.snapshot(flow.get('observations') || m.initial()); msg.headers={'Cache-Control':'no-store','Content-Type':'application/json'}; return msg;",outputs=1,noerr=0,x=450,y=300,wires=[["response"]]),
    flow("response","http response",name="JSON",statusCode="",headers={},x=650,y=300,wires=[]),
    node("ui","ui-base",name="Ipar 4.0 · Raktárlogisztika",path="/dashboard",includeClientData=False,acceptsClientConfig=[],showPathInSidebar=False,headerContent="page",navigationStyle="none",titleBarStyle="default",showReconnectNotification=True,showDisconnectNotification=True,allowInstall=False),
    node("page","ui-page",name="Raktárrobot · ipari felügyelet",ui="ui",path="/overview",icon="factory",layout="grid",theme="theme",breakpoints=[dict(name="Default",px=0,cols=3),dict(name="Tablet",px=576,cols=6),dict(name="Small Desktop",px=768,cols=9),dict(name="Desktop",px=1024,cols=12)],order=1,className="",visible="true",disabled="false"),
    node("group","ui-group",name="Élő megfigyelés",page="page",width=12,height=1,order=1,showTitle=False,className="",visible=True,disabled=False,groupType="default"),
    node("theme","ui-theme",name="Warehouse",colors=dict(surface="#ffffff",primary="#177d90",bgPage="#f0f3f7",groupBg="#ffffff",groupOutline="#d6dfe8"),sizes=dict(density="default",pagePadding="16px",groupGap="12px",groupBorderRadius="10px",widgetGap="8px")),
    flow("monitor","ui-template",name="Read-only status and trajectory",group="group",page="",ui="",order=1,width=12,height=0,format=(root/"widget.vue").read_text(),storeOutMessages=False,passthru=False,resendOnRefresh=False,templateScope="local",className="",x=710,y=220,wires=[[]]),
]
# Node-RED treats string values matching configuration node IDs as dependencies.
# Stable opaque IDs prevent values such as headerContent="page" from accidentally
# referring to a configuration node, which otherwise creates a dependency cycle.
import hashlib
ids = {n["id"]: hashlib.sha256(("warehouse-supervision:" + n["id"]).encode()).hexdigest()[:16] for n in nodes}
for n in nodes:
    for key in ("id", "z", "broker", "ui", "page", "theme", "group"):
        if n.get(key) in ids:
            n[key] = ids[n[key]]
    if "scope" in n:
        n["scope"] = [ids[x] for x in n["scope"]]
    if "wires" in n:
        n["wires"] = [[ids[x] for x in wire] for wire in n["wires"]]
(root/"flows.json").write_text(json.dumps(nodes,indent=2,ensure_ascii=False)+"\n")
