/* OpenCode Desktop 2.5.1 GUI contract. Uses the host's SDK and Solid instance. */
const { Plugin, Panel, Command } = require('@opencode/plugin/gui');
const { createEffect, untrack } = require('solid-js');

function snapshot(session) {
  const data = session.server.data.session;
  const all = data.list();
  let root = data.root(session.id) || session.id;
  const ancestors = new Set();
  while (!ancestors.has(root)) {
    ancestors.add(root);
    const parent = all.find(item => item.id === root)?.parentID;
    if (!parent) break;
    root = parent;
  }
  const family = new Set([root]);
  for (let i = 0; i < all.length; i++) {
    let changed = false;
    for (const item of all) {
      if (item.parentID && family.has(item.parentID) && !family.has(item.id)) {
        family.add(item.id);
        changed = true;
      }
    }
    if (!changed) break;
  }
  const rows = all.filter(item => family.has(item.id)).map(item => {
    const waiting = (data.permission.list(item.id) || []).length > 0;
    const native = data.status(item.id);
    const running = native === 'running' && !waiting;
    const status = waiting ? 'Needs permission' : running ? 'Running' :
      ({ succeeded: 'Finished', failed: 'Failed', interrupted: 'Interrupted' }[item.outcome] ||
        (native === 'idle' ? 'Idle' : 'Unknown'));
    let depth = 0, parent = item.parentID;
    const seen = new Set([item.id]);
    while (parent && family.has(parent) && !seen.has(parent)) {
      seen.add(parent);
      depth++;
      parent = all.find(row => row.id === parent)?.parentID;
    }
    return { id: item.id, title: item.title || 'Untitled session', depth, status,
      agent: item.id === root ? 'Coordinator' : item.agent || 'Subagent',
      current: item.id === session.id, running, waiting };
  });
  rows.sort((a, b) => (a.depth === 0 ? -1 : b.depth === 0 ? 1 :
    Number(b.waiting) - Number(a.waiting) || Number(b.running) - Number(a.running)));
  return { root, rows, connected: session.server.connected };
}

function node(tag, text, style) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (style) Object.assign(el.style, style);
  return el;
}

module.exports = { snapshot, default: Plugin.define({
  setup(ctx) {
    if (ctx.app.version !== '2.5.1') {
      ctx.toasts.show({ title: 'Velvet team panel needs OpenCode Desktop 2.5.1',
        description: 'The experimental GUI contract changed. Velvet MCP remains available.' });
      return;
    }
    const tab = { id: 'team', title: 'Velvet Team', pinned: true, closable: false };
    const opened = new Set();
    ctx.add(Command, { id: 'team', title: 'Toggle Velvet team', section: 'session',
      bind: 'mod+alt+y', slash: { name: 'velvet-team' },
      run() {
        const session = ctx.sessions.current();
        if (session) ctx.layout.toggle(`${ctx.id}:team`, session);
      } });
    createEffect(() => {
      const session = ctx.sessions.current();
      if (!session || !session.background.some(item => item.type === 'subagent')) return;
      if (opened.has(session.key)) return;
      opened.add(session.key);
      untrack(() => ctx.layout.open(`${ctx.id}:team`, session, { background: true }));
    });
    ctx.add(Panel, { id: 'team', region: 'side', width: 340,
      list: () => [tab],
      render(props) {
        const box = node('section', undefined, { padding: '24px 18px', height: '100%',
          overflow: 'auto', color: 'inherit', fontFamily: 'inherit' });
        box.setAttribute('aria-label', 'Velvet native agent team');
        const eyebrow = node('div', 'VELVET RELAY', { letterSpacing: '2px', fontSize: '11px',
          color: '#a078c8', fontWeight: '700', marginBottom: '8px' });
        const heading = node('h2', 'Your agent team', { fontSize: '22px', fontWeight: '650', margin: '0 0 10px' });
        const summary = node('p', '', { fontSize: '12px', opacity: '.7', margin: '0 0 22px' });
        summary.setAttribute('role', 'status');
        const list = node('div');
        const notice = node('p', 'Native session status only. Finished does not mean Velvet approval or task acceptance. Use /velvet status for the board. Select a card to open its OpenCode session.',
          { fontSize: '12px', lineHeight: '1.6', opacity: '.6', marginTop: '20px' });
        const error = node('p', '', { color: '#c86e72', fontSize: '12px' });
        const refresh = node('button', 'Refresh team', { padding: '7px 10px', cursor: 'pointer',
          border: '1px solid #8885', borderRadius: '7px', background: 'transparent', color: 'inherit' });
        let revision = 0;
        async function sync() {
          const own = ++revision, session = props.session;
          const root = snapshot(session).root;
          try {
            await session.server.data.session.sync(root, { children: true });
            if (revision === own) error.textContent = '';
          } catch (_) {
            if (revision === own) error.textContent = 'Could not refresh. Showing OpenCode cached state.';
          }
        }
        refresh.onclick = sync;
        box.append(eyebrow, heading, summary, list, notice, error, refresh);
        createEffect(() => { props.session.key; untrack(sync); });
        createEffect(() => {
          const session = props.session, model = snapshot(session);
          const active = model.rows.filter(row => row.running).length;
          const waiting = model.rows.filter(row => row.waiting).length;
          summary.textContent = model.connected ?
            `${model.rows.length} sessions · ${active} running · ${waiting} need permission` :
            'Disconnected · showing cached session state';
          const cards = model.rows.map(row => {
            const card = node('button', undefined, { display: 'block', width: '100%',
              textAlign: 'left', padding: '14px', marginBottom: '10px', cursor: 'pointer',
              border: `1px solid ${row.current ? '#a078c8' : '#8884'}`, borderRadius: '10px',
              background: row.current ? '#a078c812' : 'transparent', color: 'inherit' });
            card.setAttribute('aria-label', `${row.agent} ${row.title} ${row.status}`);
            card.setAttribute('aria-current', String(row.current));
            const color = row.waiting ? '#bf8734' : row.running ? '#6e9e86' :
              row.status === 'Failed' ? '#c86e72' : '#a078c8';
            card.append(node('div', `${row.depth ? '↳ ' : ''}${row.agent}`, {
              fontSize: '11px', fontWeight: '650', color, marginBottom: '7px' }),
            node('div', row.title, { fontSize: '14px', lineHeight: '1.5', overflowWrap: 'anywhere' }),
            node('div', `${row.running ? '● ' : ''}${row.status}${row.current ? ' · Viewing' : ''}`,
              { fontSize: '11px', color, marginTop: '9px' }));
            card.onclick = () => ctx.tabs.open({ server: session.server.id, id: row.id }, { focus: true });
            return card;
          });
          if (!cards.length) cards.push(node('p', 'No synced agents yet. Ask OpenCode to use Velvet for a task.'));
          list.replaceChildren(...cards);
        });
        return box;
      } });
  }
}) };
