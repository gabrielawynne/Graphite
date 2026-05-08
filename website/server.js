// Shared init for all server-context pages

const SERVER_GUILD_ID = new URLSearchParams(location.search).get('guild');

// ── Synchronous pre-fill (no await) to prevent breadcrumb flash ───────────
// Reads localStorage immediately so the name is set before first paint.
if (SERVER_GUILD_ID) {
    try {
        const cached = localStorage.getItem('guild_' + SERVER_GUILD_ID);
        if (cached) {
            const g = JSON.parse(cached);
            const bcServer = document.getElementById('bc-server');
            if (bcServer) bcServer.textContent = g.name;
            const nameEl = document.getElementById('server-name');
            if (nameEl) nameEl.textContent = g.name;
            const iconEl = document.getElementById('server-icon');
            if (iconEl && g.icon) iconEl.src = g.icon;
            const siName = document.getElementById('si-name');
            const siId   = document.getElementById('si-id');
            const siIcon = document.getElementById('si-icon');
            if (siName) siName.textContent = g.name;
            if (siId)   siId.textContent = 'ID: ' + g.id;
            if (siIcon && g.icon) siIcon.src = g.icon;
        }
    } catch {}
}

// ── Async helpers ─────────────────────────────────────────────────────────

async function _fetchGuild() {
    if (!SERVER_GUILD_ID) return null;
    try {
        const res = await fetch('/api/guilds/' + SERVER_GUILD_ID);
        if (!res.ok) return null;
        const guild = await res.json();
        localStorage.setItem('guild_' + SERVER_GUILD_ID, JSON.stringify(guild));
        return guild;
    } catch { return null; }
}

async function populateChannels(container) {
    if (!SERVER_GUILD_ID) return;
    const selects = (container || document).querySelectorAll('.channel-select');
    if (!selects.length) return;
    try {
        const res = await fetch('/api/guilds/' + SERVER_GUILD_ID + '/channels');
        if (!res.ok) return;
        const channels = await res.json();
        selects.forEach(sel => {
            sel.innerHTML = '<option value="">— Select a channel —</option>';
            channels.forEach(ch => {
                const opt = document.createElement('option');
                opt.value = ch.id;
                opt.textContent = '#' + ch.name;
                sel.appendChild(opt);
            });
        });
    } catch {}
}

// ── Full async init ───────────────────────────────────────────────────────

(async function init() {
    // Wire subnav guild params
    if (SERVER_GUILD_ID) {
        document.querySelectorAll('.subnav-link').forEach(a => {
            a.href = a.pathname + '?guild=' + SERVER_GUILD_ID;
        });
        const bcServer = document.getElementById('bc-server');
        if (bcServer) bcServer.href = 'server-overview.html?guild=' + SERVER_GUILD_ID;
    }

    const guild = await _fetchGuild();
    if (!guild) return;

    // Update everything with fresh data (may be same as cached, no visible change)
    const bcServer = document.getElementById('bc-server');
    if (bcServer) bcServer.textContent = guild.name;

    const iconEl = document.getElementById('server-icon');
    const nameEl = document.getElementById('server-name');
    if (iconEl) iconEl.src = guild.icon || ('https://cdn.discordapp.com/embed/avatars/' + (parseInt(guild.id) % 5) + '.png');
    if (nameEl) nameEl.textContent = guild.name;

    const siIcon = document.getElementById('si-icon');
    const siName = document.getElementById('si-name');
    const siId   = document.getElementById('si-id');
    if (siIcon) siIcon.src = guild.icon || (iconEl ? iconEl.src : '');
    if (siName) siName.textContent = guild.name;
    if (siId)   siId.textContent = 'ID: ' + guild.id;

    await populateChannels(document);
})();
