<template>
  <div class="warehouse-monitor">
    <div v-if="!current" class="wm-alert">NINCS FRISS KAPCSOLAT A FELÜLETTEL · az értékek nem aktuálisak</div>
    <div v-else :class="['wm-alert', s.freshness === 'LIVE' ? 'wm-ok' : '']">
      MQTT: {{ s.connected ? 'kapcsolódva' : 'nincs kapcsolat' }} · {{ s.freshness }} · csak megfigyelés
    </div>
    <div class="wm-cards">
      <section><small>AUTONÓM ÁLLAPOT</small><strong :class="isFault ? 'wm-fault' : ''">{{ current && s.state ? s.state : 'ISMERETLEN' }}</strong><p>Megfigyelt ROS állapotjelzés</p></section>
      <section><small>BECSÜLT POZÍCIÓ · ODOM</small><strong>{{ current && s.position ? s.position.x.toFixed(2) + ' / ' + s.position.y.toFixed(2) + ' m' : '—' }}</strong><p>X / Y, nem független fizikai mérés</p></section>
      <section><small>KIADOTT PARANCS</small><strong>{{ current && s.command ? s.command.linear.toFixed(2) + ' m/s' : '—' }}</strong><p>{{ current && s.command ? s.command.angular.toFixed(2) + ' rad/s' : 'Nincs friss adat' }} · nem keréksebesség</p></section>
    </div>
    <div class="wm-columns">
      <section>
        <h3>Becsült odometriai pálya</h3>
        <p>Utolsó 160 mozgásminta · változó tengelytartomány</p>
        <svg viewBox="0 0 360 260" role="img" aria-label="Odometriai pálya">
          <rect x="38" y="12" width="302" height="216" rx="4" fill="#f3f6fa" stroke="#d7dfe9"/>
          <path d="M38 228H340 M38 12V228" fill="none" stroke="#8193a6"/>
          <g v-for="i in [1,2,3]" :key="i" stroke="#d7dfe9" stroke-dasharray="3 4">
            <line :x1="38+i*75.5" y1="12" :x2="38+i*75.5" y2="228"/><line x1="38" :y1="12+i*54" x2="340" :y2="12+i*54"/>
          </g>
          <polyline :points="points" fill="none" stroke="#177d90" stroke-width="2.5" stroke-linejoin="round"/>
          <circle v-if="current && s.position" :cx="px(s.position.x)" :cy="py(s.position.y)" r="5" fill="#177d90" stroke="white" stroke-width="2"/>
          <text x="38" y="246" font-size="10">{{ bounds.minX.toFixed(1) }}</text><text x="340" y="246" text-anchor="end" font-size="10">{{ bounds.maxX.toFixed(1) }}</text>
          <text x="190" y="258" text-anchor="middle" font-size="10">x (m)</text><text x="35" y="20" text-anchor="end" font-size="10">{{ bounds.maxY.toFixed(1) }}</text><text x="35" y="228" text-anchor="end" font-size="10">{{ bounds.minY.toFixed(1) }}</text><text x="8" y="120" font-size="10" transform="rotate(-90 8 120)">y (m)</text>
        </svg>
        <p v-if="!current || !s.position">A vonal történeti megfigyelés, nincs aktuális pozíciójelölő.</p>
      </section>
      <section>
        <h3>Autonóm események</h3>
        <p>Utolsó 16 megfigyelt átmenet · történeti adatok</p>
        <ol class="wm-events">
          <li v-for="(e,i) in [...(s.events || [])].reverse()" :key="i"><span :class="e.state.startsWith('FAULT') ? 'wm-fault' : ''">{{ e.state }}</span><small>MQTT kapcsolat #{{ e.session }}</small></li>
        </ol>
        <p v-if="!(s.events || []).length">Még nincs állapotjelzés.</p>
      </section>
    </div>
    <div class="wm-counters">
      <span>Fogadott állapot: <b>{{ s.counts?.state || 0 }}</b></span>
      <span>Odometria: <b>{{ s.counts?.odometry || 0 }}</b></span>
      <span>Parancs: <b>{{ s.counts?.command || 0 }}</b></span>
      <span>Elutasított: <b>{{ s.rejected || 0 }}</b></span>
    </div>
    <p class="wm-note">Szimulált CPS. A fogadott üzenetek száma nem kézbesítési garancia, a megfigyelő nem biztonsági vezérlő.</p>
  </div>
</template>
<script>
export default {
  data() { return { lastReceipt: 0, now: Date.now(), timer: null } },
  computed: {
    s() { return this.msg?.payload || { freshness: 'STALE', events: [], trail: [] } },
    current() { return this.lastReceipt > 0 && this.now - this.lastReceipt <= 2000 },
    isFault() { return this.current && this.s.state?.startsWith('FAULT') },
    bounds() {
      const t = [...(this.s.trail || []), ...(this.s.position ? [this.s.position] : [])];
      let minX = Math.min(0,...t.map(p=>p.x)), maxX = Math.max(1,...t.map(p=>p.x));
      let minY = Math.min(0,...t.map(p=>p.y)), maxY = Math.max(1,...t.map(p=>p.y));
      return {minX:minX-.15,maxX:maxX+.15,minY:minY-.15,maxY:maxY+.15};
    },
    points() { return (this.s.trail || []).map(p=>this.px(p.x)+','+this.py(p.y)).join(' ') }
  },
  watch: { msg: { handler() { this.lastReceipt=Date.now(); this.now=this.lastReceipt }, deep: true } },
  mounted() { this.timer=setInterval(()=>{this.now=Date.now()},250) },
  unmounted() { clearInterval(this.timer) },
  methods: {
    px(x) { return 38+302*(x-this.bounds.minX)/(this.bounds.maxX-this.bounds.minX) },
    py(y) { return 228-216*(y-this.bounds.minY)/(this.bounds.maxY-this.bounds.minY) }
  }
}
</script>
<style>
.warehouse-monitor { font-family: system-ui,sans-serif; color:#1e3044; padding: 8px; }
.warehouse-monitor h3 { margin:0 0 5px; font-size:16px; }
.warehouse-monitor p { color:#576b80; margin:4px 0; font-size:12px; }
.wm-alert { background:#fff0d6; color:#78450b; border:1px solid #e8c690; border-radius:8px; padding:12px; font-weight:650; }
.wm-ok { background:#e9f4f1; color:#185b4f; border-color:#afcfc7; }
.wm-cards,.wm-columns { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin:12px 0; }
.wm-columns { grid-template-columns:1fr 1fr; }
.warehouse-monitor section { border:1px solid #d6dfe8; border-radius:10px; padding:14px; min-width:0; background:#fff; }
.warehouse-monitor small { display:block; font-size:11px; font-weight:650; color:#65778a; margin-bottom:5px; }
.warehouse-monitor strong { display:block; font-size:20px; line-height:1.35; overflow-wrap:anywhere; }
.warehouse-monitor svg { width:100%; max-height:270px; margin:6px 0; }
.wm-fault { color:#a82424 !important; }
.wm-events { padding-left:22px; max-height:300px; overflow:auto; margin:8px 0; }
.wm-events li { margin:6px 0; border-bottom:1px solid #edf0f3; font-size:13px; overflow-wrap:anywhere; }
.wm-counters { display:flex; flex-wrap:wrap; gap:20px; padding:12px 4px; font-size:13px; }
.wm-note { border-top:1px solid #d6dfe8; padding-top:10px; }
@media(max-width:700px) { .wm-cards,.wm-columns { grid-template-columns:1fr; } }
</style>
