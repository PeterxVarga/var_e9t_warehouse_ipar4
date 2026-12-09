# Kiberfizikai raktárlogisztika – Ipar 4.0

## Cél és rendszerhatár

A feladat egy ismert alaprajzú raktár komissiózási megbízásainak szimulált végrehajtása. Három rendelési sorrend (FIFO, NN, NN + 2-opt) összehasonlítása mellett az üzemzavar kezelését vizsgáljuk: fizikai akadály, elérhetetlen folyosó és a LiDAR-adatfolyam megszakadása. A cél a szükségtelen út csökkentése, az állapot megfigyelhetősége és a hibás folytatás megelőzése.

Az alap a saját [autonóm raktárrobot](https://github.com/PeterxVarga/var_e9t_warehouse/tree/94cc480363f1c0a0129f66ba0a5f43de160f0778) lezárt változata. A négy ROS-csomag és a robot vezérlése változatlan. Az Ipar 4.0 változat az ipari folyamat leírásával, CPS-modellel és a korábbi mérési bizonyítékok offline KPI-kiértékelésével egészül ki.

| CPS-elem | Megvalósítás | Szerep |
| --- | --- | --- |
| Fizikai (szimulált) | Gazebo, robotmodell, raktár | Mozgás és fizikai akadályok |
| Jelátalakító | Kerékodometria, IMU, LiDAR, bridge | Időbélyegzett mérési jelek és hajtásparancs |
| Logikai | Helyzetbecslő, gráftervező, küldetésvezérlő | Visszacsatolás, döntés, újratervezés |
| Emberi | Operátor, RViz | Megbízás, megfigyelés, kézi szüneteltetés |
| Utólagos adatfeldolgozás | Offline KPI-kiértékelő | Eredmények, eltérések és bizonyítékok összegzése |

A valódi árufelvételt egy szimulált várakozás helyettesíti. Nincs WMS-, ERP-, MES- vagy PLC-integráció, nincs valós gyártósori kapcsolat. A független tesztelő megfigyelheti a Gazebo fizikai pozícióját, de ez az adat nem kerül a vezérlőhöz.

## Komponensmodell és adatút

Az alábbi komponensnézet a megvalósított rendszert mutatja, nem egy teljes SysML modellcsomagot.

```mermaid
flowchart LR
    O[Operátor] -->|Felvételi megbízások| C[Küldetésvezérlő]
    O -->|Pause / resume service| C
    subgraph CPS[Szimulált CPS]
      P[Gazebo: robot és raktár] --> B[ROS-Gazebo bridge]
      B -->|Kerékodometria és IMU| E[Helyzetbecslő]
      E -->|/warehouse/imu_odom| C
      P --> L[LiDAR bridge]
      L -->|/warehouse/scan| C
      G[Gráf és útvonaltervező] --- C
      C -->|/warehouse/cmd_vel| B
      B --> P
    end
    C -->|Terv és autonóm állapot| V[RViz / állapotfigyelő]
    P -->|Független fizikai minták| T[Tesztelő]
    C -->|Megfigyelt parancsok és állapotok| T
    T --> J[Mérési JSON]
    J --> K[Offline KPI-kiértékelő]
```

| Adat | Irány | Kommunikáció |
| --- | --- | --- |
| /warehouse/odom, /warehouse/imu | Gazebo → helyzetbecslő | Pub/sub, sensor-data QoS |
| /warehouse/imu_odom | Helyzetbecslő → vezérlő | Pub/sub, best effort |
| /warehouse/scan | LiDAR → vezérlő | Pub/sub, sensor-data QoS |
| /clock | Gazebo → ROS csomópontok | Szimulációs idő |
| /warehouse/cmd_vel | Vezérlő → hajtás | Pub/sub, reliable, volatile |
| /warehouse/mission_plan_markers | Vezérlő → RViz | Pub/sub, reliable, transient local |
| /warehouse/autonomy_state | Felügyelet → megfigyelő | Pub/sub, transient local |
| Pause / resume | Operátor → vezérlő | ROS 2 service, kérés/válasz |

A ROS 2 a middleware/RMW rétegen keresztül biztosítja a kommunikációt; DDS-alapú RMW esetén a megfelelő üzenettípus és QoS szükséges. A tervező Python-könyvtár, nem külön ROS-csomópont. A LiDAR-felügyelet ugyanazon vezérlőben fut és nem ad ki párhuzamos sebességparancsokat. Részletek: [interfészek, QoS és TF](system.md#control-and-communication).

## Viselkedésmodell

Az állapotnézet az autonóm akadálykezelés egyszerűsített folyamatát szemlélteti. Az állapotüzenetek és a küldetésvezérlő belső állapotai nem azonos fogalmak; a pontos átmeneti feltételek a [LiDAR leírásban](autonomous-obstacles.md) és a forráskódban találhatók.

```mermaid
flowchart TD
    W[Érvényes scan várása] -->|Friss scan és odometria| T[Küldetés követése]
    T -->|Akadály| S[Megállás]
    S -->|Azonosított él és szabad visszatérési folyosó| R[Visszatérés gráfcsomópontra]
    S -->|Már a csomópontban| P[Nyugalom ellenőrzése]
    R --> P
    P -->|Érvényes új út| T
    P -->|Nincs út| H[Biztonságos várakozás]
    T -->|Küldetés teljesült| D[Depóban áll]
    T -->|Érvénytelen szenzoradat| F[FAULT]
    R -->|Érvénytelen szenzoradat| F
    F --> Z[Nulla mozgásparancs]
```

A hibás scan vagy nem illeszthető időbélyeg a küldetés megkezdése után reteszelt hibához vezethet. A scan visszatérése önmagában nem indítja újra a robotot. A gráflezárás megőrzi a már teljesített kéréseket, a manuális szüneteltetés felülírhatja az automatikus helyreállítást.

## Mérési eredmények és ipari értelmezés

A [történeti útvonalbenchmark](ordering-comparison.md) azonos három kérésre 32, 28 és 24 m tervezett utat mutatott. A 2-opt eredménye 25%-kal rövidebb a FIFO-nál ebben a példában. A 100 darab szintetikus, offline küldetésből 94 esetben érte el az egzakt optimumot. Ezek nem reprezentatív üzemi minták.

A [teljes fizikai CI-kampány](full-ci-validation-20261209.json) adataiból a külön Ipar 4.0 kiértékelő a következő mérőszámokat reprodukálja:

| Mérőszám | Mért érték | Jelentés |
| --- | ---: | --- |
| Elvárt sikeres küldetések | 3/3 | Normál, statikus akadály, menet közbeni akadály |
| Elvárt biztonságos leállások | 3/3 | Elérhetetlen út, két LiDAR-kiesés |
| Legnagyobb depópozíció-hiba | 4,90 cm | Három sikeres küldetés |
| Statikus lezárástól az új tervig | 0,552 szim. s | BLOCKED → REPLANNED megfigyelt állapot |
| Menet közbeni lezárástól az új tervig | 9,199 szim. s | Visszatérést és nyugalmat is tartalmaz |
| Szenzorkieséstől FAULT-ig, menetben | 0,363 szim. s | Megfigyelt állapotjelzés, nem fékút |
| Szenzorkieséstől FAULT-ig, visszatéréskor | 0,350 szim. s | Megfigyelt állapotjelzés |
| Fizikai minták / mintavételezett ütközés | 33 228 / 0 | Diszkrét mintavétel, nem folytonos garancia |
| Hibát követő nem nulla parancsok | 0 | Visszatérési kiesésteszt, az eredeti validátor mérési ablaka |

A 3/3 biztonságos leállást nem számítjuk sikeres árukiszállításnak. Nem számítunk a hat forgatókönyvből üzemi rendelkezésre állást, OEE-t, átbocsátóképességet vagy költségmegtakarítást.

```bash
python3 scripts/industry4_kpis.py
python3 scripts/test_industry4_kpis.py
```

A [kiértékelt JSON](industry4-kpis.json) az eredeti forráscommitot, futtatást és bemeneti SHA-256-ot is tartalmazza. A program hiányos kampányt, sikertelen esetet, nem véges mérési értéket és a biztonsági feltételekkel ellentétes adatot nem fogad el.

## Követelmény – megvalósítás – bizonyíték

Ez a projekt saját mérnöki elfogadási mátrixa, nem az oktató hivatalos pontozási táblája.

| ID | Követelmény | Megvalósítás | Bizonyíték |
| --- | --- | --- | --- |
| R1 | Visszacsatolt szimulált mozgás | ROS 2 bridge, IMU-odometria, vezérlő | [Integráció](imu-odometry-integration.md) |
| R2 | Komissiózási sorrend optimalizálása | Dijkstra, FIFO, NN, 2-opt | [Benchmark](ordering-comparison.md) |
| R3 | Akadály után folytatás elérhető út esetén | Scan-alapú lezárás és újratervezés | [Teljes CI](full-ci-validation-20261209.json) |
| R4 | Hibánál új mozgás megakadályozása | Frissességi és terminális állapotkapuk | [Hibajavítási bizonyíték](recovery-fault-validation-20261209.json) |
| R5 | Eredmények reprodukálhatósága | Konténer, tesztfuttató, forrásrevízió | [Futtatás](usage.md) |
| R6 | Mérések nyomon követése, elkülönített kimenetek | Offline KPI-kiértékelő | [JSON](industry4-kpis.json) és hét offline teszt |

## Élő M2M-adatút

A külön [telemetria-integráció](../industry4/README.md) a ROS 2/DDS végpontokat MQTT-alapú megfigyeléssel egészíti ki. Az upstream mqtt_client, a Mosquitto broker és a független Paho fogyasztó nem változtatja meg a robotvezérlést. A [mérési rekord](../industry4/qualification-20261209.json) a tényleges recovery-fault szimuláció és az MQTT megfigyelés egyezését igazolja. A korábbi offline KPI-k továbbra is történeti bizonyítékok; az élő adatút új kísérlet, egyetlen forgatókönyvvel.

## Ipari felügyeleti réteg

A [Node-RED és FlowFuse dashboard](../industry4/dashboard/README.md) a meglévő MQTT-adatút önálló, csak olvasó fogyasztója. A becsült pozíció, a sebességparancs és az autonóm állapot elkülönül. A frissességi és kapcsolati kapuk a felületen ismeretlennek jelölik a hiányzó aktuális adatot. A megfigyelő nem irányítja a robotot.

## Korlátok és források

Az eredeti robotmodell ismert térképet, szimulált szenzorokat, alacsony sebességet és helyi ROS-tartományt használ. Ez nem valós hardveres biztonsági minősítés; a vezérlőhiba vagy a parancshíd kiesése más biztonsági megoldást is igényelhetne. A mérési eredmények forrásrevíziója változatlanul fel van tüntetve. Az offline KPI-kiértékelés nem új fizikai kísérlet; az élő telemetria külön, új szimulációs kísérlet.

A robotikai algoritmusok, ROS és Gazebo szakirodalmi háttere a [README hivatkozásai](../README.md#references) között található. Az egyetemi jelentés külön dokumentum, nem része ennek a forráskód-repositorynak.
