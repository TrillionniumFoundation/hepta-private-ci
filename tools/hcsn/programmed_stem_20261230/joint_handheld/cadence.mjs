// Post-run timing control. Same page, no application changes.
import {settle,traces,open,ready,write,peek,tap,expect,pause} from './touch.mjs'
const browser=await open()
try{
  await ready(browser,320,568)
  const rows=[]
  for(let i=0;i<12;i++){
    const delays=i%2?[360,0]:[0,360]
    for(const extra of delays){
      await write(browser,traces[0][7])
      await pause(extra)
      const start=await browser.evaluate('checkEvents.retries')
      await tap(browser,'action')
      const n=await browser.evaluate('checkEvents.retries')
      const state=await peek(browser)
      expect(state.mode==='review'&&state.days[0]==='7','wrong preview')
      await tap(browser,'clear')
      expect((await peek(browser)).mode==='empty','not cleared')
      rows.push([settle+extra,n-start,await browser.evaluate('checkEvents.retries')-n])
    }
  }
  console.log(JSON.stringify({rows,events:await browser.evaluate('window.checkEvents')},null,1))
}finally{await browser.close()}
