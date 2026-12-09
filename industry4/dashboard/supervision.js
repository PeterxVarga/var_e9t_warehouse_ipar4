'use strict';
// Per-process, bounded observation state. No command output or robot writes.
const { performance } = require('node:perf_hooks');
const TOPIC = 'warehouse/telemetry/';
const FRESH_MS = 2000;
const STATES = new Set(['WAIT_SCAN', 'TRACKING', 'WAIT_CONFIRM', 'BLOCKED',
    'RECOVERING', 'REPLAN_WAIT_REST', 'REPLANNED', 'HOLD', 'FAULT', 'MANUAL_PAUSE']);

function initial() {
    return { connected: false, state: null, position: null, command: null,
        lastStamp: -1, trail: [], events: [], counts: { state: 0, odometry: 0, command: 0 },
        rejected: 0, sessions: 0 };
}
function finite(v) { return typeof v === 'number' && Number.isFinite(v); }
function parse(payload) {
    if (Buffer.isBuffer(payload)) payload = payload.toString('utf8');
    if (typeof payload !== 'string' || payload.length > 65536) throw Error('payload');
    return payload;
}
function resetLive(s) {
    s.state = s.position = s.command = null;
    s.lastStamp = -1;
    s.trail = [];
}
function accept(s, msg, now = performance.now()) {
    if (msg.status) {
        const online = msg.status.fill === 'green' &&
            msg.status.text === 'node-red:common.status.connected';
        if (online !== s.connected) {
            resetLive(s);
            s.connected = online;
            if (online) s.sessions++;
        }
        return s;
    }
    const kind = typeof msg.topic === 'string' && msg.topic.startsWith(TOPIC)
        ? msg.topic.slice(TOPIC.length) : '';
    try {
        if (!s.connected || msg.retain !== false || !Object.hasOwn(s.counts, kind)) throw Error('metadata');
        const text = parse(msg.payload);
        if (kind === 'state') {
            if (msg.qos !== 1 || text.length > 512 || !STATES.has(text.split(':')[0])) throw Error('state');
            if (!s.state || s.state.value !== text) {
                s.events.push({ state: text, session: s.sessions });
                if (s.events.length > 16) s.events.shift();
            }
            s.state = { value: text, at: now };
        } else if (kind === 'odometry') {
            const data = JSON.parse(text), h = data.header, p = data.pose.pose.position;
            if (msg.qos !== 0 || h.frame_id !== 'odom' ||
                !Number.isSafeInteger(h.stamp.sec) || h.stamp.sec < 0 ||
                !Number.isInteger(h.stamp.nanosec) || h.stamp.nanosec < 0 || h.stamp.nanosec >= 1e9 ||
                !finite(p.x) || !finite(p.y)) throw Error('odometry');
            const stamp = h.stamp.sec * 1e9 + h.stamp.nanosec;
            if (!Number.isSafeInteger(stamp) || stamp <= s.lastStamp) throw Error('stamp');
            s.lastStamp = stamp;
            s.position = { x: p.x, y: p.y, stamp, at: now };
            // 5 cm movement sampling, bounded visual trail, not a physical trajectory.
            const last = s.trail.at(-1);
            if (!last || Math.hypot(p.x-last.x, p.y-last.y) >= .05) {
                s.trail.push({ x: p.x, y: p.y });
                if (s.trail.length > 160) s.trail.shift();
            }
        } else {
            const data = JSON.parse(text), v = data.linear.x, w = data.angular.z;
            if (msg.qos !== 1 || !finite(v) || !finite(w)) throw Error('command');
            s.command = { linear: v, angular: w, at: now };
        }
        s.counts[kind]++;
    } catch (_) {
        s.rejected++;
        // Invalid payloads cannot make previous data current.
        if (kind === 'state') s.state = null;
        if (kind === 'odometry') s.position = null;
        if (kind === 'command') s.command = null;
    }
    return s;
}
function snapshot(s, now = performance.now()) {
    const fresh = v => !!v && s.connected && now >= v.at && now-v.at <= FRESH_MS;
    const position = fresh(s.position) ? { x: s.position.x, y: s.position.y, stamp: s.position.stamp } : null;
    const command = fresh(s.command) ? { linear: s.command.linear, angular: s.command.angular } : null;
    // State is change-driven, not a heartbeat. Require a live session and fresh telemetry.
    const state = s.connected && s.state && (position || command) ? s.state.value : null;
    return { connected: s.connected, state, position, command,
        freshness: !s.connected ? 'DISCONNECTED' : !position && !command ? 'STALE' :
            !state || !position || !command ? 'PARTIAL' : 'LIVE',
        counts: { ...s.counts }, rejected: s.rejected, sessions: s.sessions,
        events: s.events.map(e => ({ ...e })), trail: s.trail.map(p => ({ ...p })) };
}
module.exports = { initial, accept, snapshot, FRESH_MS };
