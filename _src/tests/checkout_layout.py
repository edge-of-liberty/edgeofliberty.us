"""Run with the temporary Jekyll destination as argument. No external requests."""
import http.server, os, shutil, subprocess, sys, tempfile, threading
from pathlib import Path

site = Path(sys.argv[1]).resolve()
chrome = shutil.which("google-chrome") or shutil.which("chromium") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
script = """<script type="module">
await new Promise(resolve=>window.addEventListener('load',resolve,{once:true}));
try{
 const el=id=>document.getElementById(id),click=id=>el(id).click(),rect=id=>el(id).getBoundingClientRect();
 const check=(ok,msg)=>{if(!ok)throw Error(msg)};
 const flush=async()=>{for(let i=0;i<50;i++)await Promise.resolve()};
 const dates=Array.from({length:13},(_,i)=>'2027-05-'+String(i+10));
 const profile={token:'fixture',vendor:{name:'Shop',profile:{}},confirmedEmail:'fixture@example.org',
  existing:{annual:false,dates:[]},dates,offers:Object.fromEntries(dates.map(d=>[d,{amountMinor:2500}])),passMinor:25000};
 window.fetch=async(url,opt)=>{
  const input=JSON.parse(opt.body||'{}'),key=url.split('/').pop();
  const data={challenge:{challenge:'fixture'},verify:profile,'payment-config':{clientId:'mock',mode:'sandbox',currency:'USD'}};
  if(key==='quote')data.quote={annual:input.annual,dates:input.annual?dates:input.dates,previousDates:[],
   items:input.annual?[{label:'Pass',amountMinor:25000}]:input.dates.map(date=>({date,amountMinor:2500})),amountMinor:input.annual?25000:input.dates.length*2500};
  check(data[key],'unexpected API request');return {ok:true,json:async()=>data[key]};
 };
 const field=()=>({render:selector=>{const frame=document.createElement('iframe');document.querySelector(selector).append(frame);frame.focus();},close(){}});
 window.paypal={CardFields:()=>({isEligible:()=>true,NumberField:field,ExpiryField:field,CVVField:field}),Buttons:()=>({render(){},close(){}}),FUNDING:{PAYPAL:'paypal'}};
 document.head.append=s=>s.onload();
 click('individual-option');el('email-form').elements.email.value=profile.confirmedEmail;
 el('email-form').requestSubmit();await flush();el('code-form').elements.code.value='123456';el('code-form').requestSubmit();await flush();
 const boxes=()=>[...el('dates').querySelectorAll('input')];
 boxes().slice(0,10).forEach(b=>b.click());check(el('selection-offer').hidden,'equal price');
 boxes()[10].click();check(!el('selection-offer').hidden,'missing offer');
 click('selection-keep');check(boxes().filter(b=>b.checked).length===11,'lost selections');
 click('review-order');await flush();
 check(!el('review-offer').hidden&&el('amount-due').textContent.includes('275'),'review amount');
 check(document.activeElement===el('summary-title')&&rect('summary-title').top>=0&&rect('amount-due').bottom<innerHeight,'review position');
 check(rect('card-number').height<=60&&rect('card-cvv').bottom<=rect('pay').top&&rect('pay').height>=44,'card layout');
 check(document.documentElement.scrollWidth<=innerWidth,'overflow '+[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>innerWidth).map(e=>e.id||e.tagName).join(','));
 click('review-switch');await flush();
 check(el('amount-due').textContent.includes('250')&&el('review-offer').hidden,'pass quote');
 click('edit');el('registration-form').elements.annual.click();check(!boxes().some(b=>b.checked),'selections not cleared');
 document.body.textContent='PASS';
}catch(e){document.body.textContent='FAIL '+e.message}
</script>"""
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    def copyfile(self,*args):
        try:super().copyfile(*args)
        except BrokenPipeError:pass

with tempfile.TemporaryDirectory() as directory:
    os.chdir(directory)
    for path in ('booktest','assets','css'):
        if (site/path).exists():Path(path).symlink_to(site/path)
    html=(site/'booktest/index.html').read_text().replace('<head>',"""<head><meta http-equiv="Content-Security-Policy" content="default-src 'self' 'unsafe-inline' data:;connect-src 'none'">""")
    Path('test.html').write_text(html.replace('</body>',script+'</body>'))
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        for width in (390,1300):
            Path('index.html').write_text(f'<iframe width="{width}" height="800" src="/test.html"></iframe><script>window.onload=()=>document.body.textContent=document.querySelector("iframe").contentDocument.body.textContent</script>')
            with tempfile.TemporaryDirectory() as profile:
                result=subprocess.run([chrome,'--headless','--disable-background-networking','--no-first-run','--user-data-dir='+profile,'--window-size=1400,930','--dump-dom',f'http://127.0.0.1:{server.server_port}/'],capture_output=True,text=True,timeout=12,check=True)
                body=result.stdout.split('<body>')[-1].split('</body>')[0]
                print(width,body[:100])
                assert body=='PASS'
