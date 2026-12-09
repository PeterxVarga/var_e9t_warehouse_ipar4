'use strict';
// Only a loopback listener on a host. 0.0.0.0 is allowed inside the disposable
// container ONLY, with no published port or a host-loopback publication.
const bind = process.env.WAREHOUSE_DASHBOARD_BIND || '127.0.0.1';
if (!['127.0.0.1', '0.0.0.0'].includes(bind)) throw Error('invalid bind');
module.exports = {
    uiHost: bind,
    uiPort: Number(process.env.WAREHOUSE_DASHBOARD_PORT || 1880),
    flowFile: 'flows.json',
    mqttReconnectTime: 500,
    httpAdminRoot: false,
    disableEditor: true,
    functionGlobalContext: { supervision: require('./supervision.js') },
    contextStorage: { default: { module: 'memory' } },
    logging: { console: { level: 'info', metrics: false, audit: false } },
    editorTheme: { projects: { enabled: false } },
    externalModules: { autoInstall: false }
};
