"""Run with the temporary Jekyll destination as argument. No external requests."""
import base64, http.server, os, shutil, subprocess, sys, tempfile, threading
from pathlib import Path

site = Path(sys.argv[1]).resolve()
route = sys.argv[2] if len(sys.argv)>2 else "booktest"
chrome = shutil.which("google-chrome") or shutil.which("chromium") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
script = """<script type="module">
await new Promise(resolve=>window.addEventListener('load',resolve,{once:true}));
try{
 await (async()=>{
 const el=id=>document.getElementById(id),click=id=>el(id).click(),rect=id=>el(id).getBoundingClientRect();
 const check=(ok,msg)=>{if(!ok)throw Error(msg)};
 const flush=async()=>{for(let i=0;i<50;i++)await Promise.resolve()};
 const dates=Array.from({length:13},(_,i)=>'2027-05-'+String(i+10));
 const profile={token:'fixture',vendor:{name:'Shop',profile:{shortDescription:'Local handmade crafts'}},confirmedEmail:'fixture@example.org',
  existing:{annual:false,dates:[]},dates,offers:Object.fromEntries(dates.map(d=>[d,{amountMinor:2500}])),passMinor:25000};
 const conflict=innerWidth===431;
 const historical=innerWidth===430||conflict;
 if(historical){
  profile.vendor=null;
  profile.historical={needsOrganizerReview:conflict,name:'Divine Dining Tarot',slug:'divine-dining-tarot',pageUrl:'https://www.edgeofliberty.us/divine-dining-tarot/',version:'fixture',
    profile:{contactName:'Example Vendor',description:'Original text',shortDescription:'Tarot card reader'}};
 }
 const newPage=[432,433,434,1301].includes(innerWidth),linked=[433,1301].includes(innerWidth);
 let reads=0;
 if(newPage){
  profile.vendor=null;
  if(innerWidth!==432)profile.historical={name:linked?'Bighorn Burnings':'No matching entry',pageUrl:null,profile:{contactName:'Old contact'}};
 }
 window.fetch=async(url,opt)=>{
  if(url==='/404.html'){reads++;return {ok:true,text:async()=>atob('LEGACY_FIXTURE')};}
  const input=JSON.parse(opt.body||'{}'),key=url.split('/').pop();
  const data={'page-changes':{id:'fixture',state:'submitted',quote:{amountMinor:0}},challenge:{challenge:'fixture'},verify:profile,'payment-config':{clientId:'mock',mode:'sandbox',currency:'USD'}};
  if(historical&&key==='quote')check(input.confirmHistorical==='yes'&&input.review==='edit'&&input.historicalVersion==='fixture','review payload');
  if(key==='quote')data.quote={annual:input.annual,dates:input.annual?dates:input.dates,previousDates:[],
   items:input.annual?[{label:'Pass',amountMinor:25000}]:input.dates.map(date=>({date,amountMinor:2500})),amountMinor:input.annual?25000:input.dates.length*2500};
  check(data[key],'unexpected API request');return {ok:true,json:async()=>data[key]};
 };
 const field=()=>({render:selector=>{const frame=document.createElement('iframe');document.querySelector(selector).append(frame);frame.focus();},close(){}});
 window.paypal={CardFields:()=>({isEligible:()=>true,NumberField:field,ExpiryField:field,CVVField:field}),Buttons:()=>({render(){},close(){}}),FUNDING:{PAYPAL:'paypal'}};
 document.head.append=s=>s.onload();
 const mobile=innerWidth<=1050;
 const menu=document.querySelector(mobile?'.mobile-nav .dates-dropdown':'.site-nav .dates-dropdown');
 if(mobile){
  document.querySelector('.menu-toggle').click();
  document.querySelector('.mobile-dates summary').click();
 }else menu.previousElementSibling.focus();
 const links=[...menu.querySelectorAll('a')];
 check(links.length===13&&links.every(a=>a.pathname.endsWith('-2027/')&&a.offsetHeight),'2027 Dates menu');
 const bounds=menu.getBoundingClientRect();
 check(bounds.left>=0&&bounds.right<=innerWidth,'Dates menu overflow');
 if(mobile)document.querySelector('.menu-close').click();
 else menu.previousElementSibling.blur();
 const [pass,individual]=[...document.querySelectorAll('.registration-cards section')].map(e=>e.getBoundingClientRect());
 check(Math.abs(pass.width-individual.width)<1&&(innerWidth<=800?pass.bottom<individual.top:pass.top===individual.top&&pass.right<individual.left),'card layout');
 check(rect('manage-vendor').top>=individual.bottom&&rect('vendor-policies').top>rect('manage-vendor').bottom,'landing order');
 check(document.documentElement.scrollWidth<=innerWidth,'landing overflow');
 check(el('booking-heading').textContent==='2027 Craft Fair Vendor Registration'&&!/advance|[$]40|[$]50|increase/.test(el('booking-options').textContent),'pricing copy');
 const top=['booking-heading','season-option','individual-option','2027-pricing'];
 const positions=top.map(id=>[rect(id).top+scrollY,rect(id).left]);
 const stable=()=>check(top.every((id,i)=>rect(id).width>0&&Math.abs(rect(id).top+scrollY-positions[i][0])<2&&Math.abs(rect(id).left-positions[i][1])<2),'landing moved');
 check(rect('vendor-policies').height>0&&el('vendor-booking').hidden,'initial FAQ');
 click(innerWidth<600?'season-option':innerWidth===1300?'manage-vendor':'individual-option');
 stable();
 check(!rect('vendor-policies').height&&!el('vendor-booking').hidden&&!el('back-options')&&!el('option-summary'),'FAQ replacement');
 check(document.activeElement===el('registration-title')&&rect('registration-title').top>=0&&rect('registration-title').bottom<innerHeight,'registration position');
 el('email-form').elements.email.value=profile.confirmedEmail;
 el('email-form').requestSubmit();await flush();check(document.activeElement===el('code-title'),'code focus');el('code-form').elements.code.value='123456';el('code-form').requestSubmit();await flush();
 const form=el('registration-form');
 check(document.activeElement===el('welcome')&&form.elements.annual.checked===(innerWidth<600),'verified intent');
 check(reads===(newPage&&profile.historical?1:0),'directory scope');
 if(newPage){
  const prior=profile.historical,link=el('historic-link');
  for(const [key,invalid,valid] of [['contactName','Horse','Horse Dog'],['phone','219-555','219-555-0123'],['publicEmail','wrong',''],['publicPhone','abc',''],['website','bad url','doghorse.com'],['store','bad url','etsy.com/doghorse']]){
   const field=form.elements[key];field.value=invalid;field.focus();field.blur();
   check(field.getAttribute('aria-invalid')==='true'&&field.value===invalid,'blur '+key);
   field.value=valid;field.focus();field.blur();
   check(!field.hasAttribute('aria-invalid'),'correct '+key);
   if(['website','store'].includes(key))check(field.value==='https://'+valid,'normalized '+key);
  }
  form.elements.contactName.value='';
  check(!form.hidden&&!el('participation')&&!el('questionnaire').hidden,'direct registration');
  check(form.elements.name.value===(prior?.name||'')&&!form.elements.contactName.value&&el('confirmed-email').textContent.includes(profile.confirmedEmail),'prefill');
  check(form.elements.confirmHistorical.required===!!prior&&(!prior||el('review-order').disabled),'confirmation');
  check(el('historic-info').hidden===!linked&&el('welcome').textContent===(linked?'Welcome back!':'Tell us about your business'),'archive message');
  if(linked){
   check(link.href==='https://blog.edgeofliberty.us/bighorn-burnings'&&link.relList.contains('noopener'),'archive destination');
   form.elements.contactName.value='In progress';
   let target;
   link.onclick=e=>{e.preventDefault();target=e.currentTarget.target;};
   link.click();
   check(target==='_blank'&&!form.hidden&&form.elements.contactName.value==='In progress'&&form.elements.annual.checked===(innerWidth<600),'registration retained');
  }
  check(document.documentElement.scrollWidth<=innerWidth,'registration overflow');
  document.body.textContent='PASS';return;
 }
 if(historical){
  check(el('welcome').textContent==="Welcome back, Divine Dining Tarot! Please review and confirm your existing vendor information before completing your purchase.",'welcome message');
  check(!el('participation')&&!el('questionnaire').hidden,'no lookup');
  check(form.elements.description.value===profile.historical.profile.description&&!!form.elements.description.value,'missing published text');
  check(form.elements.contactName.value===profile.historical.profile.contactName&&!form.elements.contactName.readOnly,'contact prefill');
  if(conflict){
   check(el('purchase-controls').hidden&&!el('archive-hold').hidden,'ownership conflict');
   form.elements.confirmHistorical.click();
   check(el('review-order').disabled,'no conflicting checkout');
   document.body.textContent='PASS';return;
  }
 }
 const anchored=id=>check(document.activeElement===el(id)&&rect(id).top>=0&&rect(id).bottom<innerHeight,'anchor '+id);
 click('individual-option');anchored('dates-title');
 if(!historical){
  click('choose-page');anchored('page-editor-title');
  check(el('purchase-controls').hidden,'no dates while editing');
  click('choose-booking');anchored('dates-title');
  click('edit-profile');
 }
 form.elements.description.value='Unsaved edits';
 if(historical){
  check(!el('participation')&&!el('questionnaire').hidden&&el('welcome').textContent.includes('Divine Dining Tarot'),'automatic return');
  check(el('confirmed-email').textContent.includes('Email verified successfully.')&&form.elements.contactName.value==='Example Vendor','verified prefill');
  const firstDate=el('dates').querySelector('input');firstDate.click();
  check(el('review-order').disabled,'confirmation missing');
  const label=el('historical-review'),parts=[label,label.querySelector('.field-requirement')];
  const redBold=part=>getComputedStyle(part).color==='rgb(163, 25, 25)'&&getComputedStyle(part).fontWeight==='700';
  check(parts.every(redBold),'unchecked confirmation styling');
  form.elements.confirmHistorical.click();
  check(!el('review-order').disabled,'confirmation not accepted');
  check(!parts.some(redBold),'checked confirmation styling');
  form.elements.description.dispatchEvent(new Event('input',{bubbles:true}));
  check(el('review-order').disabled&&!form.elements.confirmHistorical.checked,'review invalidation');
  form.elements.confirmHistorical.click();firstDate.click();
 }
 const boxes=()=>[...el('dates').querySelectorAll('input')];
 boxes()[0].click();click('season-option');anchored('dates-title');
 check(rect('annual-choice').top>=rect('dates-title').bottom&&rect('annual-choice').bottom<innerHeight,'season option below heading');
 check(form.elements.annual.checked&&boxes().every(b=>b.disabled)&&form.elements.description.value==='Unsaved edits','pass switch');
 click('individual-option');
 check(!form.elements.annual.checked&&boxes().filter(b=>b.checked).length===1,'date restoration');
 boxes().slice(1,10).forEach(b=>b.click());check(el('selection-offer').hidden,'equal price');
 boxes()[10].click();check(!el('selection-offer').hidden,'missing offer');
 click('selection-keep');check(boxes().filter(b=>b.checked).length===11,'lost selections');
 click('review-order');await flush();
 stable();check(!el('review-offer').hidden&&el('amount-due').textContent.includes('275'),'review amount');
 check(document.activeElement===el('summary-title')&&rect('summary-title').top>=0&&rect('amount-due').bottom<innerHeight,'review position');
 check(rect('card-number').height<=60&&rect('card-cvv').bottom<=rect('pay').top&&rect('pay').height>=44,'card layout');
 check(document.documentElement.scrollWidth<=innerWidth,'overflow '+[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>innerWidth).map(e=>e.id||e.tagName).join(','));
 const card=el('cardholder-name');
 card.value='123';card.focus();card.blur();
 check(!el('card-name-error').hidden,'invalid cardholder name');
 card.value='';card.dispatchEvent(new Event('input'));
 check(el('card-name-error').hidden,'optional cardholder name');
 click('review-switch');await flush();
 check(el('amount-due').textContent.includes('250')&&el('review-offer').hidden,'pass quote');
 click('edit');el('registration-form').elements.annual.click();check(!boxes().some(b=>b.checked),'selections not cleared');
 boxes()[0].click();click('review-order');await flush();click('season-option');
 check(!form.hidden&&form.elements.annual.checked&&form.elements.description.value==='Unsaved edits','switch from review');
 if(!historical){click('choose-page');anchored('page-editor-title');click('review-order');await flush();stable();
 check(!el('result').hidden&&document.activeElement===el('result-title'),'confirmation '+el('notice').textContent);}
 document.body.textContent='PASS';
})();
}catch(e){document.body.textContent='FAIL '+e.message}
</script>"""
if route=="book":script=script.replace("mode:'sandbox'","mode:'live'")
script=script.replace("LEGACY_FIXTURE",base64.b64encode((site/"404.html").read_bytes()).decode())
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    def copyfile(self,*args):
        try:super().copyfile(*args)
        except BrokenPipeError:pass

with tempfile.TemporaryDirectory() as directory:
    os.chdir(directory)
    for path in (route,'assets','css'):
        if (site/path).exists():Path(path).symlink_to(site/path)
    html=(site/route/'index.html').read_text().replace('<head>',"""<head><meta http-equiv="Content-Security-Policy" content="default-src 'self' 'unsafe-inline' data:;connect-src 'none'">""")
    Path('test.html').write_text(html.replace('</body>',script+'</body>'))
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        for width in ((390,1300) if "--smoke" in sys.argv else (390,430,431,432,433,434,820,1051,1300,1301)):
            Path('index.html').write_text(f'<iframe width="{width}" height="800" src="/test.html"></iframe><script>window.onload=()=>document.body.textContent=document.querySelector("iframe").contentDocument.body.textContent</script>')
            with tempfile.TemporaryDirectory() as profile:
                result=subprocess.run([chrome,'--headless','--disable-background-networking','--no-first-run','--user-data-dir='+profile,'--window-size=1400,930','--dump-dom',f'http://127.0.0.1:{server.server_port}/'],capture_output=True,text=True,timeout=12,check=True)
                body=result.stdout.split('<body>')[-1].split('</body>')[0]
                print(width,body[:100])
                assert body=='PASS'
