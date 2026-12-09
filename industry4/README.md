# Ipari telemetria: ROS 2 → MQTT

A külön adatgyűjtési réteg a meglévő ROS 2 Humble / Gazebo Fortress CPS-t egészíti ki. A robotvezérlő forrása és az eredeti validátor változatlan. Az adatút megfigyelési célú: nincs MQTT → ROS konfiguráció, és nem teszünk ki hálózati portot.

## Választás

- [RWTH Aachen mqtt_client](https://github.com/ika-rwth-aachen/mqtt_client): natív Humble-csomag, MIT-licenc, konfigurálható ROS és MQTT QoS, primitív és JSON adatok. Nem implementálunk új általános bridge-et.
- [Eclipse Mosquitto](https://mosquitto.org/): szabványos broker (2.0.11).
- [Eclipse Paho Python](https://eclipse.dev/paho/clients/python/): ROS-független fogyasztó (1.5.1).
- A régebbi [mqtt_bridge](https://github.com/groove-x/mqtt_bridge) nem igazolt natív Humble-alternatíva. Az egyedi általános bridge, OPC UA és több broker nem indokolt ehhez a kísérlethez.

Az overlay az apt-ban ténylegesen elérhető mqtt_client 2.5.2-es Humble-verziót használja. Az apt-verziók rögzítése nem garantálja a későbbi csomagtár-elérhetőséget.

## Adatút

```mermaid
flowchart LR
  C[ROS 2 küldetésvezérlő] -->|autonomy_state, cmd_vel| B[mqtt_client]
  O[IMU-odometria] -->|imu_odom| B
  B -->|MQTT| M[Lokális Mosquitto]
  M --> P[ROS-független Paho fogyasztó]
  P --> J[Élő MQTT JSONL]
  G[Gazebo független fizikai validátora] --> V[Validált fizikai JSON]
  J --> K[Kiértékelő]
  V --> K
```

| ROS-topic | MQTT-topic | MQTT QoS | Tartalom |
| --- | --- | ---: | --- |
| /warehouse/autonomy_state | warehouse/telemetry/state | 1 | Állapot szövegként |
| /warehouse/imu_odom | warehouse/telemetry/odometry | 0 | Odometry JSON, eredeti forrás-időbélyeg |
| /warehouse/cmd_vel | warehouse/telemetry/command | 1 | Twist JSON, csak megfigyelés |

A ROS QoS a meglévő végpontokhoz igazodik. MQTT-n nincs retained üzenet, nincs offline buffer; a fogadási idő a fogyasztó monotón órája. QoS 1 megengedhet ismétlést, QoS 0 elveszhet. A megfigyelés nem ígér teljes üzenetkézbesítést vagy precíz hálózati késleltetésmérést.

## Reprodukció

A kísérlet izolált konténerben, rootless Podman vagy Docker alatt fut. Ne indítsd a brokerkonfigurációt megosztott vagy éles hálózaton: a lokális, eldobható laborban engedélyezett anonim hozzáférés nem éles biztonsági konfiguráció.

A repo gyökeréből:

```bash
bash industry4/run_demo.sh
```

A futtató felépíti az alapképet és a telemetria-overlayt, majd friss forrásmásolatból fordítja a ROS-csomagokat. A meglévő recovery_scan_loss esetben a robot ténylegesen megindul visszafelé, a LiDAR-bridge átmeneti kiesése hibát okoz, a scan helyreáll, a robot azonban állva marad. A fogyasztó ugyanazon kísérlet MQTT-üzeneteit tárolja. Az eredmény csak akkor elfogadható, ha a független fizikai validátor is sikeres, a megfigyelt állapotok egyeznek, van odometria, látható a visszatérési mozgás és a megállás után nincs új mozgásparancs.

A naplóban szereplő command üzenetek nem tényleges keréksebességek. A fizikai nyugalom bizonyítékát a független Gazebo-validátor adja. A megfigyelő kiesése esetén nem következtetünk a robot állapotára hiányzó adatokból. Ez egyetlen fault-forgatókönyv integrációs kvalifikációja, nem teljes üzemi telemetria vagy WMS.

## Ellenőrzés

```bash
python3 industry4/test_telemetry_summary.py
```

A tesztek szintetikus negatív kontrollok. A live integráció mérési eredményét külön JSON-ban, forráslenyomatokkal dokumentáljuk.

## Élő kvalifikáció – 2026. december 9.

Az izolált VPS-en két valódi Gazebo/MQTT kísérlet készült. A második, külön mért Python-, Xvfb- és konténer-kilépési kódú futtatás mindhárom kódja 0. Az eredmény 1 378 MQTT-üzenet (639 egyedi odometria-időbélyeg, 734 parancs, 5 állapot), 127 nulla parancs a megfigyelt megállás után, 1 922 fizikai pozícióminta, nulla mintavételezett ütközés és 5,001 szimulációs másodperc igazolt nyugalom. Az első kísérlet mérési eredményei sikeresek, a külső futtató 1-es kódjának oka nem tisztázott; az nem tiszta elfogadás.

A [kvalifikációs rekord](qualification-20261209.json) az eredeti forrásrevíziót, az öt tesztelt overlay/adapter fájl SHA-256 értékét, az image ID-t és az eredeti mérési naplók lenyomatait rögzíti. A második kísérlet közvetlen konténerparanccsal futott; a fent bemutatott teljes új build/futtató script még külön ellenőrzendő. Nem állítunk hatforgatókönyves telemetria-kvalifikációt, broker-kiesés alatti üzemi rendelkezésre állást vagy valós hardveres biztonságot.

A későbbi, két CPU-s GitHub runneren a teljes egyparancsos MQTT-futtató is sikeresen teljesült: [hosted kvalifikáció](https://github.com/PeterxVarga/var_e9t_warehouse_ipar4/actions/runs/48318392341). A 1 297 fogadott MQTT-üzenet, 1 903 fizikai minta, 5,013 szimulációs másodperc nyugalom és mindhárom nulla kilépési kód igazolt. A korábbi első külső 1-es kód továbbra is külön, nem elfogadott eredmény.

Opcionális [Node-RED felügyeleti mód](dashboard/README.md): csak megfigyelés, önálló böngészős és élő integrációs ellenőrzéssel.
