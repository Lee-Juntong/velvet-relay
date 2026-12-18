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
  const ctx = { app:{version:'2.6.3'},tool:{hook,transform:fn=>fn({add:t=>{callbacks[t.name]=t.execute}})}, session:{hook,synthetic:async m => queued.push(m)},
    command:{transform:async fn => fn({add:spec => { callbacks[spec.name] = spec.execute }})} }
  const id = 'ses_parent', key = 'abc123456789'
  const tool = (name, data, input={task:key}) => callbacks['execute.after']({sessionID:id,tool:'velvet_'+name,
    status:'completed',input,result:{content:[{type:'text',text:JSON.stringify(data)}]}})
  return {callbacks,queued,ctx,id,key,tool,opens}
}
test('User model choices use native subagent options for this turn only',async()=>{
  const {ctx,callbacks:h,id}=host26()
  await (await import('./opencode-plugin/index.js')).default.setup(ctx)
  function select(text){ h.prompt({sessionID:id,prompt:{text}}) }
  function call(agent,sessionID=id,tool='subagent'){
    const e={sessionID,tool,input:{agent,sessionID:'child'}}
    h['execute.before'](e)
    assert.equal(e.input.sessionID,'child')
    return e.input.model
  }
  select('Velvet [model=local/default, explore=other/review#high] check this')
  assert.equal(call('general'),'local/default')
  assert.equal(call('explore'),'other/review#high')
  assert.equal(call('explore','another'),undefined)
  assert.equal(call('explore',id,'read'),undefined)
  select('Velvet [general=local/code] fix this')
  assert.equal(call('explore'),undefined)
  assert.equal(call('general'),'local/code')
  select('Use Velvet and let me choose')
  assert.equal(call('explore'),undefined)
  const messages=[]
  h['experimental.step']({sessionID:id,first:true,messages})
  assert.match(messages[0].text,/models.*question.*subagent.model/)
  select('Other request mentioning Velvet [model=example/unsafe]')
  assert.equal(call('explore'),undefined)
})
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
  vm.runInNewContext(fs.readFileSync('opencode-plugin/gui/init.js','utf8'),host)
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
test('Mobile card handles delayed reads, visibility, stale responses and final results',()=>{
  const nodes={}, listeners={}, messages=[], timers=new Map()
  function element(){return {children:[],append(...items){this.children.push(...items)},replaceChildren(){this.children=[]}}}
  let seq=0, observe
  const on=(name,f)=>{listeners[name]=f}
  const document={querySelector:key=>nodes[key]??=element(),createElement:element,createTextNode:x=>x,
    documentElement:{classList:{toggle(){}}},addEventListener:on}
  const parent={postMessage:m=>messages.push(m)}
  const ctx={parent,document,addEventListener:on,setTimeout:(fn,ms)=>{timers.set(++seq,{fn,ms});return seq},
    clearTimeout:id=>timers.delete(id),IntersectionObserver:class{observe(){} constructor(fn){observe=fn}}}
  const fire=ms=>{
    const [id,{fn}]=[...timers].find(([,x])=>x.ms===ms)
    timers.delete(id)
    fn()
  }
  vm.runInNewContext(fs.readFileSync('team.html','utf8').split('<script>')[1].split('</script>')[0],ctx)
  const emit=(data,source=parent)=>listeners.message({source,data:{jsonrpc:'2.0',...data}})
  const start=ch=>({method:'ui/notifications/tool-result',params:{_meta:{velvetTeam:'ui://velvet/team/'+ch.repeat(32)}}})
  assert.equal(messages[0].method,'ui/initialize')
  emit({id:1,result:{}})
  emit(start('a'),{})
  emit(start('z'))
  assert.equal(timers.size,0)
  emit(start('a'))
  fire(0)
  const old=messages.at(-1).id
  fire(9000)
  fire(3000)
  emit({id:messages.at(-1).id,error:{}})
  fire(10000)
  emit(start('b'))
  fire(0)
  const read=messages.at(-1)
  const data={zh:true,summary:'已完成 1/1 项',members:[{role:'explore',title:'核对',state:'Active',model:'local/test'}],tasks:[{title:'核对金额',state:'Done',result:'金额一致'}]}
  const answer=(id,finished)=>emit({id,result:{contents:[{text:JSON.stringify({...data,finished})}]}})
  answer(old,true)
  assert.equal(nodes['#summary'],undefined)
  answer(read.id,false)
  assert.equal(nodes['#summary'].textContent,data.summary)
  assert.match(JSON.stringify(nodes['#members']),/金额一致/)
  assert.match(JSON.stringify(nodes['#agents']),/local\/test/)
  assert.equal(nodes['#team'].open,true)
  nodes['#team'].open=false
  observe([{isIntersecting:false}])
  assert.equal(timers.size,0)
  observe([{isIntersecting:true}])
  fire(0)
  answer(messages.at(-1).id,true)
  assert.equal(nodes['#team'].open,false)
  listeners.visibilitychange()
  assert.equal(timers.size,0)
})

async function batchHost(text='Velvet parallel reviews') {
  const {ctx,callbacks:h,id,tool}=host26(), launches=[], controller=new AbortController()
  const jobs=['aaaaaaaaaaaa','bbbbbbbbbbbb','cccccccccccc'].map((task,i)=>({task,agent:'explore',prompt:'Review '+i}))
  const claim=i=>tool('claim',{lease:'private',goal:['金额','免邮','折扣'][i],prompt:'Scope '+i},{task:jobs[i].task})
  const native={id:'subagent',execute:async(input,context)=>{
    launches.push(input)
    return {output:{sessionID:'child-'+input.description}}
  }}
  const reserve={id:'velvet_reserve_batch',execute:async()=>({output:{reserved:true}})}
  ctx.tool.list=async()=>[reserve,native]
  await (await import('./opencode-plugin/index.js')).default.setup(ctx)
  h.prompt({sessionID:id,prompt:{text}})
  claim(0)
  claim(1)
  const run=(batch=jobs.slice(0,2))=>h.velvet_parallel({jobs:batch},{sessionID:id,signal:controller.signal})
  return {h,id,tool,jobs,claim,launches,run,native,reserve,controller}
}
test('One native launch per task, all started before any returns, model chosen by name',async()=>{
  const {jobs,run,claim,native,h,id}=await batchHost('Velvet [explore=p/base,@免邮=p/sol#high,@金额=p/terra] 并行')
  claim(2)
  const pending=[]
  native.execute=(input,context)=>new Promise(resolve=>pending.push({input,context,resolve}))
  const result=run([...jobs].reverse())
  await new Promise(resolve=>setImmediate(resolve))
  assert.deepEqual(pending.map(p=>p.input.model),['p/base','p/sol#high','p/terra'])
  for (const {input,context,resolve} of pending.reverse()) {
    assert.equal(context.sessionID,id)
    assert.match(input.prompt,/Scope/)
    resolve({output:{sessionID:'child-'+input.description}})
  }
  const answer=await result
  assert.doesNotMatch(answer.content,/private/)
  assert.deepEqual(JSON.parse(answer.content.split('\n')[0]).map(r=>r.sessionID),['child-折扣','child-免邮','child-金额'])
  await assert.rejects(run(jobs),/unstarted/)
  const follow={sessionID:id,tool:'subagent',input:{agent:'explore',description:'More',sessionID:'child-金额'}}
  h['execute.before'](follow)
  assert.equal(follow.input.model,'p/terra')
})
test('Reject incomplete, conflicting, duplicate and cancelled work before launching',async()=>{
  const {h,id,tool,run,jobs,launches,controller}=await batchHost()
  assert.throws(()=>h['execute.before']({sessionID:id,tool:'subagent',input:{agent:'explore'}}),/velvet_parallel/)
  await assert.rejects(run([jobs[0],jobs[0]]),/distinct/)
  await assert.rejects(run(jobs),/Claim/)
  await assert.rejects(run([...jobs,jobs[0]]),/Claim/)
  await assert.rejects(run(jobs.slice(0,2).map((j,i)=>({...j,agent:'general',writes:[i?'src/a.js':'Src\\A.js']}))),/Conflicting/)
  tool('decide','cancelled',{key:jobs[1].task,action:'cancel'})
  await assert.rejects(run(),/Claim/)
  controller.abort()
  await assert.rejects(run(),/interrupted/)
  assert.equal(launches.length,0)
})
test('Current leases required even across cancellation during dispatch and new prompts',async()=>{
  for (const reason of ['expired','pause','stop','abort']) {
    const {h,id,tool,run,jobs,launches,reserve,controller}=await batchHost()
    reserve.execute=async({leases})=>{
      assert.equal(Object.keys(leases).length,2)
      if (reason==='pause') tool('decide','paused',{key:jobs[0].task,action:'pause'})
      if (reason==='stop') h.prompt({sessionID:id,prompt:{text:'stop'}})
      if (reason==='abort') controller.abort()
      return {output:{reserved:reason!=='expired'}}
    }
    await assert.rejects(run(),/Stale/)
    assert.deepEqual(launches,[])
  }
})
test('Independent model failures do not relaunch siblings or change their defaults',async()=>{
  const {jobs,run,native,launches}=await batchHost()
  jobs[1].model='provider/unavailable'
  const start=native.execute
  native.execute=async(input,ctx)=>{
    if (input.model) throw Error('Unavailable')
    return start(input,ctx)
  }
  const {content}=await run()
  assert.match(content,/child-金额.*Unavailable.*Block/)
  assert.equal(launches.length,1)
  assert.equal(launches[0].model,undefined)
  await assert.rejects(run(),/unstarted/)
})
test('No silent fallback for ambiguous model targets or absent native tools',async()=>{
  const {h,id}=await batchHost('Velvet [@金额=p/a,@免邮=p/b] 并行')
  const plan={sessionID:id,tool:'velvet_plan',input:{tasks:[{goal:'金额'},{goal:'金额'}]}}
  assert.throws(()=>h['execute.before'](plan),/exactly once/)
  h.prompt({sessionID:id,prompt:{text:'Velvet [@免邮=typo] check'}})
  assert.throws(()=>h['execute.before'](plan),/Invalid/)
  const tools={velvet_parallel:{},velvet_reserve_batch:{}}
  h.context({sessionID:id,tools})
  assert.deepEqual(tools,{})
})

test('Project activation uses a user marker and skips native child prompts',async()=>{
  const {ctx,id,callbacks:h}=host26()
  const {default:plugin,optedIn}=await import('./opencode-plugin/index.js')
  const path=require('node:path'), os=require('node:os'), dir=fs.mkdtempSync(path.join(os.tmpdir(),'velvet-'))
  const marker=path.join(dir,'.local/share/velvet-relay/projects')
  const name=fs.realpathSync.native(dir)
  const hash=require('node:crypto').createHash('sha256').update(process.platform==='win32'?name.toLowerCase():name).digest('hex')
  const file=path.join(marker,hash+'.json')
  assert.equal(optedIn(dir,dir),false)
  fs.mkdirSync(marker,{recursive:true})
  fs.writeFileSync(file,'{}')
  assert.equal(optedIn(dir,dir),true)
  assert.equal(optedIn(marker,dir),false)
  const prev=process.env.HOME, profile=process.env.USERPROFILE
  try {
    process.env.HOME=process.env.USERPROFILE=dir
    ctx.location={directory:dir}
    ctx.session.get=async({sessionID})=>sessionID===id?{}:{parentID:id}
    await plugin.setup(ctx)
    async function turn(sessionID) {
      const messages=[]
      h.prompt({sessionID,prompt:{text:'核对原价和免邮'}})
      await h['experimental.step']({sessionID,first:true,messages})
      return messages
    }
    assert.match((await turn(id))[0].text,/automatically use Velvet/)
    assert.deepEqual(await turn('child'),[])
    fs.unlinkSync(file)
    assert.deepEqual(await turn(id),[])
  } finally {
    if (prev===undefined) delete process.env.HOME
    else process.env.HOME=prev
    if (profile===undefined) delete process.env.USERPROFILE
    else process.env.USERPROFILE=profile
    fs.rmSync(dir,{recursive:true,force:true})
  }
})
test('A copied lease from the wrong task cannot be reported',async()=>{
  const {h,id,tool,jobs}=await batchHost()
  const e={sessionID:id,tool:'velvet_report',input:{task:jobs[0].task,lease:'other'}}
  assert.throws(()=>h['execute.before'](e),/Retry only this report/)
  e.input.lease='private'
  assert.doesNotThrow(()=>h['execute.before'](e))
})
test('Development requires a current claim, native edit, actual suite and independent review',async()=>{
  const {ctx,id,callbacks:h,key,tool}=host26(), signal=new AbortController().signal
  ctx.location={directory:'.'}
  let current=false, edits=0, outcome='failed', deny=false
  const patchText='*** Begin Patch\n*** Add File: test.js\n+ok\n*** End Patch'
  ctx.tool.list=async()=>[
    {id:'subagent',execute:async(_,c)=>{
      await c.progress({sessionID:'design'})
      await h.velvet_propose_patch({patchText},{sessionID:'design'})
      return {}
    }},
    {id:'velvet_check_lease',execute:async()=>({output:current})},
    {id:'patch',execute:async()=>{if(deny) throw Error('permission denied'); edits++; return {output:{},content:'ok'}}}
  ]
  ctx.session.get=async()=>({parentID:id,time:{busy:1,idle:2},outcome})
  await (await import('./opencode-plugin/index.js')).default.setup(ctx)
  h.prompt({sessionID:id,prompt:{text:'Velvet fix'}})
  h.context({sessionID:id,tools:{patch:{},subagent:{}}})
  const claim=role=>tool('claim',{lease:'secret',role,team:'development',prompt:'Fix'})
  const apply=()=>h.velvet_implement({constraints:'Fix'},{sessionID:id,signal})
  const pass=()=>h['execute.before']({sessionID:id,tool:'velvet_report',input:{task:key,lease:'current',outcome:'pass'}})
  await assert.rejects(apply(),/active/)
  claim('engineer')
  assert.throws(pass,/native edit/)
  await assert.rejects(apply(),/stale/)
  current=deny=true
  await assert.rejects(apply(),/denied/)
  deny=false
  await assert.rejects(apply(),/active/)
  claim('engineer')
  assert.equal((await apply()).output,undefined)
  assert.equal(edits,1)
  pass()
  claim('validator')
  const shell=command=>h['execute.after']({sessionID:id,tool:'shell',input:{command},status:'completed',result:{metadata:{exit:0}}})
  shell('pwd')
  assert.throws(pass,/suite/)
  shell('python -m unittest')
  pass()
  claim('reviewer')
  h['execute.after']({sessionID:id,tool:'subagent',input:{agent:'explore'},status:'completed',result:{output:{sessionID:'review'}}})
  await assert.rejects(pass(),/Wait/)
  outcome='succeeded'
  await pass()
})
