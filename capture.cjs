// Optional browser capture for video producers. Uses a fresh Chromium profile.
const {chromium} = require('playwright-core')
const fs = require('node:fs')
const path = require('node:path')

async function capture(file, directory) {
  const plan = JSON.parse(fs.readFileSync(file, 'utf8'))
  const start = new URL(plan.url)
  if (!['http:', 'https:'].includes(start.protocol)) throw Error('Use HTTP or HTTPS')
  fs.mkdirSync(directory, {recursive:true})
  const browser = await chromium.launch(process.env.CHROME_PATH ?
    {executablePath: process.env.CHROME_PATH} : {channel:'chrome'})
  try {
    const page = await browser.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'})
    page.setDefaultTimeout(12000)
    await page.goto(start.href)
    const shots = []
    for (const step of plan.shots) {
      if (new URL(page.url()).origin !== start.origin) throw Error('Unexpected redirect')
      if (step.click) await page.locator(step.click).click()
      if (step.waitFor) await page.locator(step.waitFor).first().waitFor()
      if (new URL(page.url()).origin !== start.origin) throw Error('Unexpected redirect')
      if (step.caption) await page.evaluate(text=>{
        document.getElementById('velvet-caption')?.remove()
        const caption=document.createElement('div')
        caption.id='velvet-caption'
        Object.assign(caption.style,{position:'fixed',bottom:'24px',left:'50%',transform:'translateX(-50%)',
          background:'#221526ef',color:'white',padding:'12px 23px',borderRadius:'12px',
          font:'500 24px/1.4 system-ui',textAlign:'center',zIndex:2147483647,pointerEvents:'none'})
        caption.textContent=text
        document.body.append(caption)
      },step.caption)
      const frame = path.join(directory, String(shots.length+1).padStart(3,'0')+'.png')
      if (fs.existsSync(frame)) throw Error('Choose a new output directory')
      await page.screenshot({path:frame,animations:'disabled'})
      await page.evaluate(()=>document.getElementById('velvet-caption')?.remove())
      shots.push(frame)
    }
    console.log(JSON.stringify(shots))
  } finally { await browser.close() }
}
capture(...process.argv.slice(2)).catch(error=>{console.error(error.message);process.exitCode=1})
