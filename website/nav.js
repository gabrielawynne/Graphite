const sidebar = document.querySelector('.sidebar');
const trigger = document.querySelector('.mode-trigger');

// ── Topbar right ──────────────────────────────────────────────────────────
const topbar = document.querySelector('.topbar');
if (topbar) {
    const right = document.createElement('div');
    right.className = 'topbar-right';
    topbar.appendChild(right);

    const sharedLeft = `<a href="/invite" class="topbar-btn topbar-btn-add">Add to Server</a>`;

    const helpFeedback = `
        <div class="topbar-vdivider"></div>
        <a href="support.html" class="topbar-btn">
            <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><circle cx="8" cy="8" r="6.25"/><path d="M6.5 6.25a1.5 1.5 0 012.872.625C9.372 7.7 8 8 8 9m0 2.25v.25"/></svg>
            Help
        </a>
        <button class="topbar-btn">
            <svg viewBox="0 0 16 16" fill="currentColor"><path d="M2 2h12a1 1 0 011 1v8a1 1 0 01-1 1H5l-3 2V3a1 1 0 011-1z"/></svg>
            Feedback
        </button>
    `;

    function renderTopbar(user) {
        if (user) {
            right.innerHTML = sharedLeft + `
                <a href="dashboard.html" class="topbar-btn">Manage Servers</a>
            ` + helpFeedback + `
                <div class="topbar-vdivider"></div>
                <div class="topbar-user">
                    <img class="topbar-avatar" src="${user.avatar}" alt="Avatar">
                    <span class="topbar-username">@${user.username}</span>
                </div>
                <a href="/logout" class="topbar-btn" title="Log out">
                    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10 11l3-3-3-3M13 8H6M7 3H4a1 1 0 00-1 1v8a1 1 0 001 1h3"/></svg>
                </a>
            `;
        } else {
            right.innerHTML = sharedLeft + `
                <a href="/login" class="topbar-btn">Log in with Discord</a>
            ` + helpFeedback;
        }
    }

    // Render immediately from cache — no flash
    try {
        const cached = localStorage.getItem('me_cache');
        if (cached) renderTopbar(JSON.parse(cached));
    } catch {}

    // Fetch in background to refresh
    fetch('/api/me').then(r => r.ok ? r.json() : null).then(user => {
        if (user) {
            localStorage.setItem('me_cache', JSON.stringify(user));
        } else {
            localStorage.removeItem('me_cache');
        }
        renderTopbar(user);
    }).catch(() => {
        if (!localStorage.getItem('me_cache')) renderTopbar(null);
    });
}

const popup = document.createElement('div');
popup.className = 'mode-popup';
popup.innerHTML = `
    <button class="mode-option" data-mode="hover">
        <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M1 8h14M11 5l3 3-3 3M5 5L2 8l3 3"/></svg>
        On hover
    </button>
    <button class="mode-option" data-mode="expanded">
        <svg viewBox="0 0 16 16" fill="currentColor"><rect x="2" y="2" width="3" height="12" rx="1"/><rect x="7" y="2" width="7" height="12" rx="1"/></svg>
        Expanded
    </button>
    <button class="mode-option" data-mode="collapsed">
        <svg viewBox="0 0 16 16" fill="currentColor"><rect x="2" y="2" width="3" height="12" rx="1"/><rect x="7" y="2" width="7" height="12" rx="1" opacity="0.35"/></svg>
        Collapsed
    </button>
`;
document.body.appendChild(popup);

let hideTimer;

function positionPopup() {
    const rect = trigger.getBoundingClientRect();
    const top = Math.max(8, Math.min(
        rect.top + rect.height / 2 - popup.offsetHeight / 2,
        window.innerHeight - popup.offsetHeight - 8
    ));
    popup.style.left = (rect.right + 8) + 'px';
    popup.style.top = top + 'px';
}

function showPopup() {
    clearTimeout(hideTimer);
    popup.classList.add('visible');
    positionPopup();
}

function scheduleHide() {
    hideTimer = setTimeout(() => popup.classList.remove('visible'), 120);
}

trigger.addEventListener('mouseenter', showPopup);
trigger.addEventListener('mouseleave', scheduleHide);
popup.addEventListener('mouseenter', () => clearTimeout(hideTimer));
popup.addEventListener('mouseleave', scheduleHide);

function applyMode(mode) {
    document.documentElement.classList.remove('sidebar-expanded', 'sidebar-collapsed');
    if (mode === 'expanded')  document.documentElement.classList.add('sidebar-expanded');
    if (mode === 'collapsed') document.documentElement.classList.add('sidebar-collapsed');
    popup.querySelectorAll('.mode-option').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.mode === mode);
    });
    localStorage.setItem('sidebarMode', mode);
}

applyMode(localStorage.getItem('sidebarMode') || 'hover');

popup.querySelectorAll('.mode-option').forEach(btn => {
    btn.addEventListener('click', () => {
        applyMode(btn.dataset.mode);
        popup.classList.remove('visible');
    });
});

// ── Hover-mode nav continuity ─────────────────────────────────────────────
// When a nav link is clicked in hover mode, flag it so the next page can
// keep the sidebar open until CSS :hover takes over.
document.querySelectorAll('.sidebar-nav .nav-item').forEach(link => {
    link.addEventListener('click', () => {
        if ((localStorage.getItem('sidebarMode') || 'hover') === 'hover') {
            sessionStorage.setItem('sidebarNavHover', '1');
        }
    });
});

// If we arrived here via a flagged nav click, hand off to CSS :hover.
// The sidebar is already open from the head script; once the mouse registers
// as hovering the sidebar we remove the class so normal hover rules apply.
if (document.documentElement.classList.contains('sidebar-nav-open')) {
    const handOff = () => document.documentElement.classList.remove('sidebar-nav-open');
    sidebar.addEventListener('mousemove', handOff, { once: true });
    sidebar.addEventListener('mouseleave', handOff, { once: true });
}
