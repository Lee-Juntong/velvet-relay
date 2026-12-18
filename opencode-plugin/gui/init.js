const plugin = require('@opencode/plugin')
const ui = require('@opencode/ui')

function family(current, sessions) {
  const rows = sessions.filter(s => s.serverId === current.serverId)
  const byId = new Map(rows.map(s => [s.id, s]))
  byId.set(current.id, current)
  const seen = new Set()
  let root = current
  while (byId.has(root.parentId) && !seen.has(root.parentId)) {
    seen.add(root.id)
    root = byId.get(root.parentId)
  }
  const result = [root], included = new Set([root.id])
  for (const parent of result) {
    const children = rows.filter(s => s.parentId === parent.id && !included.has(s.id))
    children.sort((a, b) => priority(a) - priority(b))
    for (const child of children) { included.add(child.id); result.push(child) }
  }
  return result
}
function priority(s) {
  return (s.status || '').startsWith('waiting-') ? 0 : s.busy ? 1 : 2
}
function state(s) {
  return ({ 'waiting-permission': ['Needs permission','status-warning'],
    'waiting-question': ['Needs input','status-warning'], error: ['Failed','status-danger'],
    busy: ['Running','status-success'], idle: ['Idle','text-weak'] })[s.status] ||
    (s.busy ? ['Running','status-success'] : ['Unknown','text-weak'])
}
function activity(s,server) {
  const resource=server && server.Resource && server.Resource('/api/session/'+s.id+'/message?limit=12&order=desc',s.version)
  const recent=resource?.json?.data || [], parts=[]
  for (const m of recent) {
    if (m.type==='user') break
    if (m.type==='assistant') parts.push(...(m.content||[]).slice().reverse())
  }
  const call=parts.find(c=>c.type==='tool'), result=parts.find(c=>c.type==='text' && c.text?.trim())
  const verb=({read:'读取代码',grep:'搜索实现',glob:'查找文件',shell:'执行命令',subagent:'委派任务',velvet_parallel:'并行派工',velvet_implement:'实现与测试',velvet_propose_patch:'提交补丁',velvet_report:'提交结果'})[call?.name]
  const action=priority(s)===0?'等待确认':s.busy ? (verb ? (call.state?.status==='completed'?'最近完成 · ':'正在')+verb : '分析任务') : '本轮已结束'
  const text=parts.find(c=>c.name==='velvet_report' && c.state?.status==='completed')?.state?.input?.summary || result?.text || ''
  const sentence=text.replace(/[*#\x60]/g,'').split('\n').map(x=>x.replace(/^\s*(?:[-•]|\d+[.)])?\s*/,'')).find(x=>x.length>=8) || ''
  const line=sentence.replace(/([。！？]|[.!?]\s).*$/,'$1').trim()
  const safe=line && !/https?:|ses_|[a-f\d]{12}|token|secret|password|api.?key|\blease\b|sk-|密钥|密码|[A-Z]:\\/i.test(line)
  return action+'\n'+(safe?line.slice(0,96):s.busy?'正在处理「'+s.title+'」。':'暂无公开结果。')
}

module.exports = plugin.defineWindow(ctx => {
  const sessions = ctx.GetService('Sessions'), layout = ctx.GetService('Layout')
  const server = ctx.GetService('Server')
  const tabs = ctx.GetService('Tabs'), opened = new Set()
  const members = s => family(s, sessions.List({server: s.serverId}))
  ctx.AddCommand({id:'team', title:'Toggle Velvet team', bind:'mod+alt+y', editable:true,
    slash:{name:'velvet-team'}, run:() => layout.TogglePanel('team')})
  ctx.AddPanel({id:'team', title:'Velvet Team', width:340, first:true,
    mobile:{title:'Team', order:20, kind:'tab'},
    render(view, props) {
      const current = sessions.Get(props.sessionId)
      if (!current) return ui.text('Waiting for OpenCode…')
      const rows = members(current)
      const details = rows.map(s=>activity(s,server))
      const version = JSON.stringify([current.serverId, current.id, props.placement,details,
        rows.map(s => [s.id,s.status,s.busy,s.title,s.agent,s.providerId,s.modelId,s.variant])])
      return view.Memo('team',version,() => {
        const running = rows.filter(s => state(s)[0] === 'Running').length
        const waiting = rows.filter(s => priority(s) === 0).length
        return ui.col({w:'full', h:'full', scrollY:true, pad:16, gap:12}, [
          ui.text('VELVET RELAY',{size:11,tracking:1.5,weight:'semibold',color:'text-interactive'}),
          ui.text('Your agent team',{size:21,weight:'semibold',color:'text-strong'}),
          ui.text(rows.length+' sessions  ·  '+running+' running  ·  '+waiting+' waiting',{color:'text-weak'}),
          ...rows.map((s,i) => {
            const [status,color] = state(s), here = s.id === current.id
            const name = i ? s.agent || 'Subagent' : 'Coordinator'
            const title = s.title || 'Untitled session'
            return ui.col({key:s.id,w:'full',gap:7,pad:14,radius:12,role:'button',
              label:name+' '+title+' '+status, cursor:'pointer',
              border:here?'border-focus':'border-weak',fill:here?'status-info-bg':'surface-1',
              onPress:() => tabs.Open({sessionId:s.id,server:s.serverId,focus:true})},[
              ui.text(name,{weight:'medium',color:'text-weak',size:12}),
              ui.text(title,{size:15,weight:'semibold',wrap:true}),
              ui.text(details[i],{size:13,color:'text-weak',wrap:true}),
              ...(s.modelId ? [ui.text([s.providerId,s.modelId].filter(Boolean).join('/')+
                (s.variant && s.variant!=='default'?' · '+s.variant:''),{size:12,color:'text-weak',wrap:true})] : []),
              ui.text(status+(here?'  ·  Viewing':''),{size:12,color})])
          }),
          ui.text(rows.length===1?'Independent subagents appear here as they start.':
            'Select a session to open it. Use /velvet status for task acceptance.',{color:'text-weak',wrap:true})
        ])
      })
    }})
  function reveal() {
    const s = sessions.Routed()
    if (!s || s.parentId || layout.Narrow()) return
    const key = s.serverId+' / '+s.id
    if (opened.has(key) || !members(s).some(x => x.parentId && x.busy)) return
    opened.add(key)
    const first = !layout.RegionOpen(s.id)
    layout.OpenPanel('team',{sessionId:s.id})
    if (first && layout.SideWidth() > 580) layout.ResizeSide(360)
  }
  sessions.Changed.Connect(reveal)
  sessions.RoutedChanged.Connect(reveal)
  reveal()
})
