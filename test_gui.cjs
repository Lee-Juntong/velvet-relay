// Run with node --test test_gui.cjs. The suite never connects to a model.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const source = fs.readFileSync('opencode-plugin/gui-experimental.cjs', 'utf8');
const registrations = [];
const effects = [];
class Element {
  constructor(tag) { this.tag = tag; this.style = {}; this.children = []; this.attributes = {}; }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  setAttribute(name, value) { this.attributes[name] = value; }
}
const sandbox = { module: { exports: {} }, require(name) {
  if (name === '@opencode/plugin/gui') return {
    Plugin: { define: value => value }, Panel: 'panel', Command: 'command' };
  if (name === 'solid-js') return {
    createEffect: fn => { effects.push(fn); fn(); }, untrack: fn => fn() };
  throw Error(name);
}, document: { createElement: tag => new Element(tag) } };
vm.runInNewContext(source, sandbox);
const { snapshot, default: plugin } = sandbox.module.exports;
const rows = [
  { id: 'root', title: 'Velvet task' },
  { id: 'one', parentID: 'root', agent: 'explore', outcome: 'succeeded' },
  { id: 'two', parentID: 'root', agent: 'general' },
  { id: 'three', parentID: 'two', agent: 'explore', outcome: 'failed' },
  { id: 'other', title: 'Unrelated private history' },
];
const session = { id: 'one', key: 'server\none', background: [], server: {
  connected: true, data: { session: { root: () => 'root', list: () => rows,
    permission: { list: id => id === 'two' ? [{}] : [] },
    status: id => id === 'two' ? 'running' : 'idle' } } } };
test('scopes children to the native root and separates permission, execution and outcome', () => {
  const model = snapshot(session);
  assert.equal(model.root, 'root');
  assert.equal(model.rows.length, 4);
  assert.equal(model.rows[0].agent, 'Coordinator');
  assert.equal(model.rows.find(x => x.id === 'one').status, 'Finished');
  assert.equal(model.rows.find(x => x.id === 'two').status, 'Needs permission');
  assert.equal(model.rows.find(x => x.id === 'two').running, false);
  assert.equal(model.rows.find(x => x.id === 'three').depth, 2);
  assert.equal(model.rows.find(x => x.id === 'three').status, 'Failed');
  assert.equal(model.rows.find(x => x.id === 'one').current, true);
});
test('idle sessions never claim successful completion', () => {
  assert.equal(snapshot(session).rows[0].status, 'Idle');
});
test('permission data may still be loading in the desktop host', () => {
  const before = session.server.data.session.permission.list;
  session.server.data.session.permission.list = () => undefined;
  assert.equal(snapshot(session).rows.find(x => x.id === 'two').status, 'Running');
  session.server.data.session.permission.list = before;
});
test('reconstructs ancestors and keeps siblings when root lookup has not loaded', () => {
  const data = session.server.data.session, before = data.root;
  data.root = () => undefined;
  assert.equal(snapshot(session).root, 'root');
  assert.equal(snapshot(session).rows.length, 4);
  data.root = before;
});
test('unrecognized native statuses remain unknown', () => {
  const data = session.server.data.session, before = data.status;
  data.status = () => undefined;
  assert.equal(snapshot(session).rows[0].status, 'Unknown');
  data.status = before;
});
test('registers native panel, command and auto-open without another agent runtime', () => {
  const opens = [];
  const ctx = { id: 'velvet-team', app: { version: '2.5.1' },
    sessions: { current: () => session }, add: (kind, value) => registrations.push({ kind, value }),
    layout: { open: (...args) => opens.push(args), toggle: (...args) => opens.push(args) } };
  plugin.setup(ctx);
  const panel = registrations.find(x => x.kind === 'panel').value;
  assert.equal(panel.region, 'side');
  assert.equal(panel.list()[0].title, 'Velvet Team');
  assert.equal(opens.length, 0);
  session.background = [{ type: 'subagent', id: 'two' }];
  effects.forEach(fn => fn());
  effects.forEach(fn => fn());
  assert.equal(opens.length, 1);
  registrations.find(x => x.kind === 'command').value.run();
  assert.equal(opens.length, 2);
});
test('a changed experimental contract is explicitly reported', () => {
  const messages = [];
  plugin.setup({ app: { version: '2.6.0' }, toasts: { show: m => messages.push(m) } });
  assert.equal(messages.length, 1);
});
test('renders host sessions, opens native tabs and exposes refresh errors', async () => {
  const tabs = [], data = session.server.data.session;
  session.server.id = 'sidecar';
  let reject = false;
  data.sync = async (id, options) => { assert.equal(id, 'root'); assert.equal(options.children, true); if (reject) throw Error('offline'); };
  const panel = registrations.find(x => x.kind === 'panel').value;
  // Register again with the actual navigation stub used by the render closure.
  plugin.setup({ id: 'velvet-team', app: { version: '2.5.1' },
    sessions: { current: () => undefined }, add: (kind, value) => {
      if (kind === 'panel') registrations.push({ kind, value });
    }, tabs: { open: (...args) => tabs.push(args) } });
  const box = registrations.at(-1).value.render({ session });
  await new Promise(resolve => setImmediate(resolve));
  const list = box.children[3], error = box.children[5], refresh = box.children[6];
  assert.equal(list.children.length, 4);
  assert.match(box.children[2].textContent, /4 sessions/);
  list.children[1].onclick();
  assert.equal(tabs[0][0].server, 'sidecar');
  assert.equal(tabs[0][1].focus, true);
  reject = true;
  await refresh.onclick();
  assert.match(error.textContent, /Could not refresh/);
  reject = false;
  await refresh.onclick();
  assert.equal(error.textContent, '');
});
function host26() {
  const callbacks = {}, queued = [], opens = []
  const hook = async (name,fn) => { callbacks[name] = fn }
  const ctx = { app:{version:'2.6.3'},tool:{hook}, session:{hook,synthetic:async m => queued.push(m)},
    command:{transform:async fn => fn({add:spec => { callbacks[spec.name] = spec.execute }})} }
  const id = 'ses_parent', key = 'abc123456789'
  const tool = (name, data, input={task:key}) => callbacks['execute.after']({sessionID:id,tool:'velvet_'+name,
    status:'completed',input,result:{content:[{type:'text',text:JSON.stringify(data)}]}})
  return {callbacks,queued,ctx,id,key,tool,opens}
}
test('2.6 only wakes a parent with reported ready work, with a finite retry budget', async () => {
  const {ctx,callbacks:h,queued,id,key,tool} = host26()
  await (await import('./opencode-plugin/index.js')).default.setup(ctx)
  h.prompt({sessionID:id,prompt:{text:'用Velvet完成验证'}})
  const call={sessionID:id,tool:'velvet_plan',input:{tasks:[{goal:'验证负数'}]}}
  h['execute.before'](call)
  assert.equal(call.input.tasks[0].coordinator,id)
  const idle=(background=[])=>h['experimental.idle']({sessionID:id,background})
  tool('claim',{lease:'private'})
  tool('report',{status:'ready'})
  await idle([{kind:'subagent'}])
  await h['experimental.idle']({sessionID:'other',background:[]})
  assert.equal(queued.length,0)
  for(let i=0;i<5;i++) await idle()
  assert.equal(queued.length,3)
  assert.equal(queued[0].sessionID,id)
  assert.ok(queued[0].text.includes(key))
  assert.ok(!queued[0].text.includes('private'))
})
test('2.6 completed, paused, cancelled, plan-only and superseded turns stay idle', async () => {
  const {ctx,callbacks:h,queued,id,key,tool} = host26()
  await (await import('./opencode-plugin/index.js')).default.setup(ctx)
  for(const action of ['done','paused','pause','cancel','plan','stop','unclaimed']) {
    h.prompt({sessionID:id,prompt:{text:'Use Velvet'}})
    if(action!=='unclaimed' && action!=='plan') tool('claim',{lease:'a'})
    if(action!=='plan') tool('report',{status:['done','paused'].includes(action)?action:'ready'})
    if(['pause','cancel'].includes(action)) tool('decide','paused',{key,action})
    if(action==='stop') h.prompt({sessionID:id,prompt:{text:'Stop'}})
    await h['experimental.idle']({sessionID:id,background:[]})
  }
  assert.deepEqual(queued,[])
})
test('2.6 Team tab tracks only native relatives on the same server and opens a child', () => {
  const root={id:'r',serverId:'local',title:'Verify modules',status:'busy',busy:true}
  const children=[{...root,id:'a',title:'Check greeting',parentId:'r',agent:'explore',status:'waiting-question'},
    {...root,id:'b',title:'Run assertions',parentId:'r',agent:'general'},
    {...root,id:'c',title:'Other server',parentId:'r',serverId:'remote'}, {...root,id:'unrelated'}]
  let panel,command,opened=0,tab,changed
  const services={Sessions:{List:()=>[root,...children],Get:()=>root,Routed:()=>root,
    Changed:{Connect:f=>{changed=f}},RoutedChanged:{Connect:()=>{}}},
    Tabs:{Open:s=>{tab=s}},Layout:{Narrow:()=>false,RegionOpen:()=>true,OpenPanel:()=>opened++}}
  const host={module:{},require:n=>n==='@opencode/plugin'?{defineWindow:f=>f}:
    {col:(props,kids)=>({props,kids}),text:text=>text}}
  vm.runInNewContext(fs.readFileSync('opencode-plugin/init.js','utf8'),host)
  host.module.exports({GetService:n=>services[n],AddCommand:c=>{command=c},AddPanel:p=>{panel=p}})
  changed()
  assert.equal(opened,1)
  assert.equal(panel.mobile.kind,'tab')
  assert.equal(command.slash.name,'velvet-team')
  const box=panel.render({Memo:(_k,_v,f)=>f()},{sessionId:'r',placement:'mobile'})
  assert.match(box.kids[2],/3 sessions.*2 running.*1 waiting/)
  assert.match(box.kids[4].props.label,/Needs input/)
  box.kids[4].props.onPress()
  assert.equal(tab.sessionId,'a')
  assert.equal(tab.server,'local')
})
test('paired client snapshot excludes unrelated sessions and private identifiers',async()=>{
  const {ctx,callbacks:h,queued,id}=host26()
  const root={id,title:'Review',time:{idle:4}},child={id:'child',parentID:id,title:'Check',time:{busy:5}}
  ctx.session.get=async ({sessionID})=>sessionID===id?root:child
  ctx.session.list=async ({parentID})=>({data:parentID===id?[child,{id:'foreign',title:'Private'}]:[]})
  await (await import('./opencode-plugin/index.js')).default.setup(ctx)
  await h['velvet-agents']({sessionID:'child'})
  assert.match(queued[0].text,/Check.*Active/)
  assert.doesNotMatch(queued[0].text,/Private|ses_parent/)
})
