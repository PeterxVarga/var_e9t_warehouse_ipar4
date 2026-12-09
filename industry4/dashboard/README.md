# Ipari felügyelet

A [Node-RED](https://nodered.org/) és [FlowFuse Dashboard](https://dashboard.flowfuse.com/) kész OSS-komponensekre épülő, csak olvasó felület. A ROS 2/DDS → mqtt_client → Mosquitto adatút változatlan. Az MQTT-állapotjelzés, a becsült odometriai pozíció és a kiadott sebességparancs külön jelenik meg; nem minősülnek független fizikai mérésnek.

## Indítás

A repó gyökeréből, a commitolt változaton:

```bash
WAREHOUSE_DASHBOARD_OPEN=1 bash industry4/run_demo.sh --dashboard
```

A szimuláció ideje alatt nyisd meg a http://127.0.0.1:1880/dashboard/overview címet. A port csak a helyi gép loopback címén érhető el. A futtató a szimuláció végén leállítja a konténert. Az alapértelmezett módban nincs publikált port. Ne tedd ki nyilvános hálózatra; a broker és a dashboard laborcélú, nem éles konfiguráció.

A Node-RED MQTT-bemenete kizárólag megfigyelésre szolgál, nincs MQTT-kimenet és nincs robotvezérlő endpoint. Az adminisztrációs felület le van tiltva. A 2 másodperces frissességi küszöb a dashboard saját megjelenítési szabálya, nem robotbiztonsági határ. Az állapot eseményvezérelt, nem szívverés: csak élő MQTT-kapcsolat és friss telemetria mellett értelmezhető utolsó megfigyelt jelzésként. Újracsatlakozáskor a pillanatnyi értékek törlődnek; új állapotüzenetig az állapot ismeretlen. Az esemény- és pályaelőzmények korlátosak. A szimulátor fizikai validátora független marad.

## Bizonyítékok

- [Böngészős visszajátszás](browser-qualification-20261209.json): 1 297 korábban rögzített valódi MQTT-üzenet, 0 elutasítás, FAULT majd STALE állapot, 0 böngészőhiba; az admin endpoint HTTP 404. Ez visszajátszás, nem egyidejű fizikai próba.
- [FAULT képernyőkép](evidence/replayed-fault.png), [elavult adat képernyőkép](evidence/replayed-stale.png).

A futtató opcionális élő módja a valódi fizikai recovery_scan_loss eset mellett HTTP-állapotmintákat rögzít, ellenőrzi a megfigyelt állapotátmeneteket, a megállási parancsot és a broker leállását követő adatérvénytelenítést.

- [Élő integrációs kvalifikáció](live-qualification-20261209.json): 406 HTTP-állapotminta, 1 382 MQTT-üzenet (5 állapot, 635 odometria, 742 parancs), 1 940 fizikai minta, nulla mintavételezett ütközés, 5,015 szimulációs másodperc igazolt nyugalom. A FAULT állapotban a felület nulla parancsot figyelt meg; brokerleállás után az aktuális adatok törlődtek. A közvetlen izolált VPS-konténer Python-, Xvfb- és konténer-kilépési kódja egyaránt 0. Ez az élő adatút HTTP-elfogadása; a böngészős megjelenítés külön visszajátszásos teszt. A teljes új build/futtató és a két CPU-s hosted dashboard-kampány külön CI-kapu.

## Fejlesztői ellenőrzés

```bash
cd industry4/dashboard
npm ci --include=dev --ignore-scripts --no-audit --no-fund
npm test
python3 generate_flows.py
```

A böngészős ellenőrző teszt bemenete egy letöltött MQTT JSONL:

```bash
WAREHOUSE_CHROMIUM=/usr/bin/chromium-browser node test/replay.mjs /path/to/mqtt.jsonl /path/to/new-output
```

Az elkülönített visszajátszás csak szabad 1880 és 1883 loopback portok esetén indítható. Aedes csak tesztfüggőség, a valódi robot futtatásában Mosquitto az egyetlen broker.
