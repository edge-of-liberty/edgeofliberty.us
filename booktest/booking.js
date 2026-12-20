import {profileLimits,requiredProfileFields,validateProfile,validateEmail,validateCode,shortDescriptionState,setupErrors,showErrors} from './validation.js?v=social-blur';
import {focusWelcome,vendorView,profileNotice,profileValues,previewPath,confirmationView,registrationSession,resetRegistrationSessions,reviewRegistration,recoveryLink} from './vendor-view.js?v=paid-confirmation';
import {passOffer,beginReview,canReview,withDisabledButtons,verificationFailure} from './review-state.js?v=review-pass';
import {loadPayPal,mountCheckout,paymentCallbacks,watchPayment} from './checkout.js';
const api='https://6hy5v6405n5f1br8.dyb.lambda-web.us-east-2.on.aws/v1/vendors/eol/';
const params=new URLSearchParams(location.search),internal=params.get('flow')==='internal';
const storageKey='eol-registration-'+(internal?'internal':'paypal');
const $=id=>document.getElementById(id),form=$('registration-form');
for(const target of [$('email-form'),$('code-form'),form])setupErrors(target);
for(const [key,max] of Object.entries(profileLimits))if(max!==null)form.elements[key].maxLength=max;
const resetApplied=resetRegistrationSessions(sessionStorage,location.pathname,params);
const managing=params.get('manage')==='1';
const saved=registrationSession(sessionStorage,storageKey,params.get('manage')==='1');
if(resetApplied||params.get('manage')==='1'){params.delete('manage');history.replaceState(null,'',location.pathname+(params.size?'?'+params.toString():''));}
let stopPaymentWatch;
let token=saved.token||'',registration=reviewRegistration(saved,params),profile,challenge,selection,priced,requestId,checkout;
let option=saved.option==='season'?'season':'individual';
let individualDates=new Set();
const optionsUrl='/booktest/'+(internal?'?flow=internal':'');
function offerRecovery(pending){
 const href=recoveryLink({...saved,pending},internal);
 $('recovery').hidden=!href||!!registration;
 if(href)$('resume-order').href=href;
}
offerRecovery(saved.pending);
window.addEventListener('pageshow',event=>{
 if(event.persisted&&registration&&!new URLSearchParams(location.search).has('registration'))location.reload();
});
function chooseOption(requested){
 const annual=requested==='season'&&!$('annual-choice').hidden;
 form.elements.annual.checked=annual;
 option=annual?'season':'individual';

 $('dates-error').hidden=true;
 renderDates();updateReview();
 if(requested==='season'&&!annual&&!profile.existing.annual)notice('A season pass is unavailable for this registration. Choose from the available dates below.');
}
function openBooking(requested){
 $('booking-options').classList.add('registration-open');
 $('vendor-booking').hidden=false;
 if(!registration){
  option=requested;
  if(profile&&(!form.hidden||!$('order-summary').hidden)){
   $('order-summary').hidden=true;form.hidden=false;
   if(form.elements.pageOnly.checked&&!profile.existing.annual){
    setIntent('booking');
    if(!profile.historical)$('edit-profile').click();
   }
   notice('');
   chooseOption(requested);
  }
 }

 const step=!$('result').hidden?'result-title':!$('order-summary').hidden?'summary-title':
  !form.hidden?'welcome':!$('participation').hidden?'prior-question':
  !$('code-form').hidden?'code-title':'registration-title';
 focusWelcome($(step));
}
$('season-option').onclick=event=>{event.preventDefault();openBooking('season');};
$('individual-option').onclick=()=>openBooking('individual');
const notice=message=>{$('notice').textContent=message;$('notice').hidden=!message;};
const money=value=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(value/100);
const sandboxKey=$('sandbox-key');
sandboxKey.value=sessionStorage.getItem('eol-sandbox-key')||'';
sandboxKey.oninput=()=>sessionStorage.setItem('eol-sandbox-key',sandboxKey.value);
$('clear-sandbox').onclick=()=>{sessionStorage.removeItem('eol-sandbox-key');sessionStorage.removeItem(storageKey);location.assign('/booktest/');};
const save=(pending=false)=>{
 const session={token,registration,option,pending};
 sessionStorage.setItem(storageKey,JSON.stringify(session));
 $('recovery').hidden=true;
 // Refresh can resume an unresolved payment. Never put a verification token in the URL.
 const href=recoveryLink(session,internal);
 if(href)history.replaceState(null,'',href);
 else if(registration&&location.search.includes('registration='))history.replaceState(null,'',optionsUrl);
};
const messages={vendor_identity_requires_review:'Contact the organizer to verify your registration before booking.',vendor_booking_disabled:'Registration is not open yet. Please check back later.',verification_required:'Your verification expired. Please verify your email again.',invalid_code:'The code is incorrect or expired. Please check your email.',too_many_requests:'Too many attempts. Please try again later.',planning_unavailable:'We couldn’t load the current registration details. Please try again shortly.',history_unavailable:'We can’t record your registration right now. Please try again later.',registration_changed:'Another registration changed availability. Review your selection again.',registration_pending:'An unpaid checkout is holding dates for this business. Finish or cancel it in its original tab, or try again after its 15-minute hold expires.',price_changed:'The price has changed. Review your order again before continuing.',quote_expired:'This quote expired. Cancel this unpaid registration and review your selection again.',date_sold_out:'A selected date is full. Please choose another date.',ambiguous_vendor:'This email is shared by multiple businesses. Contact the organizer to identify the correct business.',vendor_identity_requires_review:'This name may match an existing business. Please contact craft-fairs@edgeofliberty.us for help before booking.',test_recipient_not_allowed:'Registration is restricted to invited email addresses.',event_closed:'A selected fair has already closed.',payment_not_approved:'Payment has not been approved in PayPal.',payment_requires_review:'Payment needs organizer review. Do not pay again.',paypal_request_unconfirmed:'PayPal’s response could not be confirmed. Do not start another payment. We will check the existing payment automatically.',test_not_authorized:'Authorization was not accepted.'};
async function call(path,method='GET',data){
 let response,result;
 try{
 response=await fetch(api+path+(internal?'?flow=internal':''),{method,signal:AbortSignal.timeout(15000),headers:{...(sandboxKey.value?{'X-EOL-Sandbox-Key':sandboxKey.value}:{}),...(token?{Authorization:'Bearer '+token}:{}),...(data?{'Content-Type':'application/json'}:{}),...(internal&&form.elements.testKey.value?{'X-EOL-Test-Key':form.elements.testKey.value}:{})},...(data?{body:JSON.stringify(data)}:{})});
 result=await response.json();
 }catch(error){
  if(path==='challenge'||path==='verify')throw new Error(verificationFailure(path,'connection'));
  throw error;
 }
 if(!response.ok){
  showServerError(result.error);
  const reason=verificationFailure(path,result.error);
  if(reason)throw new Error(reason);
  throw new Error(messages[result.error]||'Registration could not be completed. Your information is still here. Do not submit another payment if one may be pending.');}return result;
}
function updateShortDescription(){const state=shortDescriptionState(form.elements.shortDescription.value);$('short-description-counter').textContent=state.counter;}
form.elements.shortDescription.addEventListener('input',updateShortDescription);
form.elements.shortDescription.addEventListener('blur',()=>{form.elements.shortDescription.value=shortDescriptionState(form.elements.shortDescription.value).text;updateShortDescription();});
function currentErrors(){return validateProfile(Object.fromEntries(new FormData(form)),{returning:!!profile?.vendor,editing:!profile?.vendor||form.elements.review.value==='edit'});}
function showServerError(code){
 const link=code?.match(/^invalid_(facebook|instagram|tiktok|youtube|website|store)$/)?.[1];
 if(link)showErrors(form,{[link]:'Check this address and enter a valid URL.'});
 else if(code==='invalid_short_description')showErrors(form,{shortDescription:shortDescriptionState(form.elements.shortDescription.value).error||'Use a single-line short description of 10–70 characters.'});
 else if(code==='invalid_email')showErrors($('email-form'),{email:validateEmail('')});
 else if(code==='invalid_code')showErrors($('code-form'),{code:'That code is incorrect or expired. Enter the latest code from your email.'});
 else if(code==='invalid_registration')showErrors(form,currentErrors());
 else if(['invalid_selection','date_sold_out','event_closed','annual_not_eligible','season_already_booked'].includes(code)){
  $('dates-error').textContent=messages[code]||'Choose an available date or an eligible season pass.';$('dates-error').hidden=false;
 }
 else if(code==='test_not_authorized')showErrors(form,{testKey:'Enter the authorization key provided by the organizer.'});
}
async function action(fn){
 const options=[$('season-option'),$('individual-option')];
 options.forEach(button=>button.inert=true);
 try{return await withDisabledButtons([...document.querySelectorAll('#vendor-booking button')],fn,notice);}
 finally{options.forEach(button=>button.inert=false);}
}
function showPassOffer(stage,dates,quote){
 const box=$(stage+'-offer');
 const offer=!internal&&!registration&&!form.elements.pageOnly.checked&&!form.elements.annual.checked&&passOffer(profile,dates,quote);
 box.hidden=!offer;
 if(offer)box.querySelector('p').textContent="You've selected "+offer.count+' dates totaling '+money(offer.total)+'. Our Season Pass includes all '+profile.dates.length+' fairs for just '+money(profile.passMinor)+'. Switch to the Season Pass and save '+money(offer.savings)+'!';
}
for(const stage of ['selection','review']){
 $(stage+'-keep').onclick=()=>{
  $(stage+'-offer').hidden=true;
  $(stage==='review'?'summary-title':'review-order').focus({preventScroll:true});
 };
 $(stage+'-switch').onclick=()=>{
  if(registration||$('annual-choice').hidden)return;
  individualDates.clear();
  chooseOption('season');
  if(stage==='review'){
   $('order-summary').hidden=true;form.hidden=false;
   form.requestSubmit();
  }else form.elements.annual.focus();
 };
}
function updateReview(){
 const selected=[...$('dates').querySelectorAll('input:checked:not(:disabled)')];
 const enabled=canReview(profile,form.elements.annual.checked,selected,!!profile?.vendor&&form.elements.pageOnly.checked&&form.elements.review.value==='edit');
 const dates=selected.map(c=>c.value);
 const total=$('selection-total');
 total.hidden=!enabled||internal||form.elements.pageOnly.checked;
 if(!total.hidden)total.textContent='Total: '+money(form.elements.annual.checked?profile.passMinor:dates.reduce((sum,d)=>sum+profile.offers[d].amountMinor,0));
 showPassOffer('selection',dates);
 $('review-order').textContent=form.elements.pageOnly.checked?'Submit page updates':'Review order';
 const ready=enabled&&!profile?.historical?.needsOrganizerReview&&(!form.elements.confirmHistorical.required||form.elements.confirmHistorical.checked);
 $('review-order').dataset.locked=String(!ready);$('review-order').disabled=!ready;
}

function line(parent,text){const p=document.createElement('p');p.textContent=text;parent.append(p);}
$('email-form').onsubmit=event=>{event.preventDefault();const error=validateEmail(event.target.elements.email.value);if(!showErrors(event.target,error?{email:error}:{}))return;action(async()=>{const data=Object.fromEntries(new FormData(event.target));const result=await call('challenge','POST',data);challenge=result.challenge;
 $('code-form').reset();showErrors($('code-form'),{});$('verification-status').textContent='';
 $('email-form').elements.email.oninput=()=>{challenge=null;$('code-form').hidden=true;};
 $('code-form').hidden=false;notice(result.message);focusWelcome($('code-title'));});};
let verifying=false;
$('code-form').onsubmit=event=>{
 event.preventDefault();
 if(verifying||!challenge)return;
 const code=event.target.elements.code.value.trim(),error=validateCode(code);
 if(!showErrors(event.target,error?{code:error}:{}))return;
 verifying=true;
 const pending=challenge;
 $('verification-status').textContent='Checking your code…';
 action(async()=>{
  try{
   const result=await call('verify','POST',{challenge:pending,code});
   if(pending!==challenge)return;
   profile=result;token=result.token;registration='';
   try{save();}catch{/* Keep the in-memory session usable if storage is full. */}
   renderProfile();
   $('verification-status').textContent='';
   $('code-form').reset();
  }catch(error){
   $('verification-status').textContent=error.name==='Error'?error.message:'We couldn’t load your registration. Try the same code again.';
  }finally{verifying=false;}
 });
};
let previousChallenge,previousProfile,lookupVersion=0;
const lookupResult=$('lookup-result');
function resetLookup(){
 lookupVersion++;
 previousChallenge=previousProfile=null;
 $('previous-proof').hidden=$('continue-existing').hidden=$('page-preview').hidden=true;
 $('previous-code').value=lookupResult.textContent='';
}
$('find-page').oninput=resetLookup;
$('create-vendor-page').onclick=()=>{
 resetLookup();
 $('participation').hidden=true;
 renderProfile(true);
};
function showMatch(match,verified){
 if(!match.found){
  lookupResult.textContent=match.ambiguous?'More than one page matches. Try another email address or vendor-page URL.':'No matching page found. Check your details, try another search or start a new vendor page.';
  return;
 }
 previousProfile=match.canContinue&&(verified?.vendor||verified?.historical?.name)?verified:null;
 $('continue-existing').hidden=!previousProfile;
 $('continue-existing').textContent='Continue with verified information';
 lookupResult.textContent=match.name+(previousProfile?' — Continue to confirm your information and book.':' — Enter the email used for this registration to verify ownership.');
 if(match.pageUrl)showPreview(match.pageUrl);
}
function search(actionFn){
 const version=lookupVersion;
 action(async()=>{
  try{await actionFn(version);}
  catch(error){
   if(version===lookupVersion)lookupResult.textContent=error.name==='Error'?error.message:'Please check your details and try again.';
  }
 });
}
$('find-page').onsubmit=event=>{
 event.preventDefault();resetLookup();
 const value=$('vendor-identifier').value.trim();
 const page=/^(?:https?:\/\/)?(?:www\.)?edgeofliberty\.us\/([a-z0-9]+(?:-[a-z0-9]+)*)\/?(?:[?#].*)?$/i.exec(value);
 const pageUrl=page?'https://www.edgeofliberty.us/'+page[1].toLowerCase()+'/':'';
 const previousEmail=!page&&!validateEmail(value)?value.toLowerCase():'';
 if(!previousEmail&&!pageUrl){lookupResult.textContent='Enter a previous email address or vendor-page URL.';return;}
 search(async version=>{
  if(previousEmail&&previousEmail!==profile.confirmedEmail){
   const result=await call('challenge','POST',{email:previousEmail,website:''});
   if(version!==lookupVersion)return;
   previousChallenge={challenge:result.challenge,previousEmail,pageUrl};
   lookupResult.textContent='Check your previous inbox for a code. We verify your address before showing any matches.';
   $('previous-proof').hidden=false;focusWelcome($('previous-title'));return;
  }
  const match=await call('lookup','POST',{previousEmail,pageUrl});
  if(version===lookupVersion)showMatch(match,profile);
 });
};
$('previous-proof').onsubmit=event=>{
 event.preventDefault();
 if(!previousChallenge)return;
 const {challenge,previousEmail,pageUrl}=previousChallenge;
 search(async version=>{
  const verified=await call('verify','POST',{challenge,code:$('previous-code').value});
  if(version!==lookupVersion)return;
  const match=await call('lookup','POST',{previousEmail,pageUrl,proofToken:verified.token});
  if(version!==lookupVersion)return;
  $('previous-proof').hidden=true;$('previous-code').value='';
  showMatch(match,verified);
 });
};
$('continue-existing').onclick=()=>{
 if(!previousProfile)return;
 profile=previousProfile;token=profile.token;registration='';
 resetLookup();$('participation').hidden=true;
 try{save();}catch{/* Session remains usable in memory. */}
 renderProfile(true);
};
function renderProfile(newVendor=false){
 if(saved.token===token)offerRecovery(saved.pending??profile.pending);
 $('registration-intro').hidden=true;
 notice('Email verified successfully.');
 if(profile.ambiguous){$('code-form').hidden=true;notice(profile.message);$('notice').scrollIntoView();return;}
 if(!profile.vendor&&!newVendor&&!profile.historical?.name){
  $('email-form').hidden=true;$('code-form').hidden=true;$('participation').hidden=false;
  focusWelcome($('prior-question'));
  const prior=profile.historical;
  if(prior?.conflict){$('new-page-help').hidden=$('create-vendor-page').hidden=true;lookupResult.textContent='We found a possible match under another registration. Verify the current registration email.';}
  return;
 }
 if(profile.historical?.pageUrl)profile.vendor=profile.historical;
 const prior=profile.historical?.name?profile.historical:null;
 $('welcome').textContent=prior
  ?'Welcome back, '+prior.name+'! Please review and confirm your existing vendor information before completing your purchase.'
  :profile.vendor?'Welcome back, '+profile.vendor.name+'!':'Tell us about your business';
 $('archive-hold').hidden=!prior?.needsOrganizerReview;
 $('historical-review').hidden=!prior;
 const confirmation=form.elements.confirmHistorical;
 confirmation.disabled=!prior;confirmation.required=!!prior;confirmation.checked=false;
 form.elements.name.readOnly=!!prior?.pageUrl;
 for(const [field,value] of Object.entries(profileValues(profile.historical?.name?{vendor:profile.historical}:profile)))form.elements[field].value=value;
 updateShortDescription();
 $('vendor-actions').hidden=!profile.vendor;
 $('choose-page').hidden=!!profile.historical;

 $('vendor-page').hidden=!profile.vendor?.pageUrl;
 $('page-unavailable').hidden=!profile.vendor||!!profile.vendor.pageUrl;
 const view=vendorView(profile);
 $('booking-status').textContent=view.status;

 $('booked-dates').replaceChildren();
 for(const date of profile.existing.dates){const tag=document.createElement('span');tag.textContent=formatDate(date)+' · Booked';$('booked-dates').append(tag);}
 $('choose-booking').hidden=!!prior||!view.canPurchase;
 form.elements.annual.checked=false;
 setIntent(profile.existing.annual?'page':'booking');
 $('pass-price').textContent=profile.passMinor?money(profile.passMinor):'';
 $('annual-choice').hidden=!profile.offers||Object.values(profile.offers).some(o=>o.closed||o.soldOut)||profile.existing.annual||profile.existing.dates.length>0;
 $('internal-test').hidden=!internal;
 reviewChanged();
 $('confirmed-email').textContent='Email verified successfully. '+(profile.confirmedEmail||'');
 notice(prior?'':profileNotice(profile));
 chooseOption(option);
 updateReview();
 $('email-form').hidden=true;$('code-form').hidden=true;form.hidden=false;
 focusWelcome($('welcome'));
}
const formatDate=date=>new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',timeZone:'UTC'}).format(new Date(date+'T12:00:00Z'));
function renderDates(){
 const chosen=individualDates;$('dates').replaceChildren();
 for(const date of profile.dates){const label=document.createElement('label'),check=document.createElement('input'),span=document.createElement('span');check.type='checkbox';check.name='dates';check.value=date;const booked=profile.existing.annual||profile.existing.dates.includes(date);if(booked)continue;const offer=profile.offers?.[date];
  check.disabled=!offer||offer.closed||offer.soldOut||form.elements.annual.checked;
  check.checked=form.elements.annual.checked||(!check.disabled&&chosen.has(date));
  const detail=!offer?'Availability unavailable':offer.past?'Fair ended':offer.closed?
   ((offer.spaces==null?'Contact us for walk-in availability':offer.spaces===0?'Sold out':offer.spaces+' walk-in spaces')+' · '+money(offer.walkInMinor)+' cash, subject to availability. Arrive 9:00–9:30 am.'):
   offer.soldOut?'Sold out':money(offer.amountMinor);
  span.textContent=formatDate(date)+' · '+detail;
  label.append(check,span);$('dates').append(label);}
}
function reviewChanged(){
 const editing=!profile.vendor||form.elements.review.value==='edit';
 $('questionnaire').hidden=!editing;
 const required=requiredProfileFields(!!profile.vendor,editing);
 for(const key of ['name','contactName','phone','shortDescription']){
  const field=form.elements[key];field.required=required.includes(key);
  field.closest('label').querySelector('.field-requirement').textContent=field.required?'Required':'Optional';
 }
 $('saved-information').hidden=!profile.vendor;
 showErrors(form,{});
}

form.elements.confirmHistorical.onchange=updateReview;
$('questionnaire').addEventListener('input',()=>{
 if(form.elements.confirmHistorical.checked){form.elements.confirmHistorical.checked=false;updateReview();}
});
form.elements.annual.onchange=()=>chooseOption(form.elements.annual.checked?'season':'individual');
$('dates').onchange=()=>{individualDates=new Set([...$('dates').querySelectorAll('input:checked:not(:disabled)')].map(x=>x.value));$('dates-error').hidden=true;updateReview();};
function setIntent(intent){
 const page=!!profile.vendor&&(intent==='page'||profile.existing.annual);
 form.elements.pageOnly.checked=page;
 form.elements.review.value=page||profile.historical?.pageUrl?'edit':profile.vendor?'good':'new';
 $('purchase-controls').hidden=page||profile.existing.annual||!!profile.historical?.needsOrganizerReview;
 $('edit-profile').hidden=page||!profile.vendor||!!profile.historical;
 $('edit-profile').setAttribute('aria-expanded',String(page));$('edit-profile').textContent='Add page changes to this booking';
 $('choose-page').setAttribute('aria-pressed',String(page));$('choose-booking').setAttribute('aria-pressed',String(!page));
 reviewChanged();updateReview();
}
$('choose-page').onclick=()=>setIntent('page');$('choose-booking').onclick=()=>setIntent('booking');
$('edit-profile').onclick=()=>{const editing=form.elements.review.value!=='edit';form.elements.review.value=editing?'edit':'good';$('edit-profile').setAttribute('aria-expanded',String(editing));$('edit-profile').textContent=editing?'Keep existing information':'Add page changes to this booking';reviewChanged();updateReview();};
$('close-preview').onclick=()=>{$('page-preview').hidden=true;$('vendor-page').setAttribute('aria-expanded','false');($('participation').hidden?$('vendor-page'):$('vendor-identifier')).focus();};
$('vendor-page').onclick=()=>showPreview(profile.vendor?.pageUrl);
async function showPreview(pageUrl){
 const panel=$('page-preview'),frame=$('vendor-frame'),status=$('preview-status');panel.hidden=false;$('vendor-page').setAttribute('aria-expanded','true');
 const path=previewPath(pageUrl);
 if(!path){status.textContent='Your page is not available to preview. You can still update your information.';return;}
 $('full-page').href=path;
 if(frame.getAttribute('src')!==path){
  frame.hidden=true;status.textContent='Loading your published page…';
  try{
   const response=await fetch(path,{method:'HEAD',signal:AbortSignal.timeout(8000)});
   if(panel.hidden||$('full-page').getAttribute('href')!==path)return;
   if(!response.ok)throw Error('Page unavailable');
   const timer=setTimeout(()=>{status.textContent='Preview is taking too long. Open the full page above; your information stays here.';},10000);
   frame.onload=()=>{clearTimeout(timer);status.textContent='Published page — your edits appear after organizer review.';frame.hidden=false;};
   frame.onerror=()=>{clearTimeout(timer);frame.hidden=true;status.textContent='The preview could not load. Please use the full-page link above.';};
   frame.src=path;
  }catch{status.textContent='The page could not be loaded. You can keep editing or try the full-page link above.';}
 }
 if(matchMedia('(max-width:800px)').matches)panel.scrollIntoView({behavior:'auto',block:'start'});
};
form.onsubmit=event=>{event.preventDefault();
 if(profile.historical?.needsOrganizerReview){$('archive-hold').scrollIntoView({block:'center'});return;}
 if(form.elements.confirmHistorical.required&&!form.elements.confirmHistorical.checked){
  notice('Please review and confirm your vendor information before continuing.');
  form.elements.confirmHistorical.focus();return;
 }
 if(!showErrors(form,currentErrors())){notice('Please correct the marked fields. Your information is still here.');return;}action(async()=>{selection=Object.fromEntries(new FormData(form));
 if(profile.historical?.pageUrl)selection.historicalVersion=profile.historical.version;
 if(!profile.vendor||profile.historical)selection.participated="no";selection.shortDescription=shortDescriptionState(selection.shortDescription||'').text;delete selection.testKey;if(form.elements.pageOnly.checked){const result=await call('page-changes','POST',{...selection,requestId:[...crypto.getRandomValues(new Uint8Array(24))].map(x=>x.toString(16).padStart(2,'0')).join('')});registration=result.id;save();renderResult(result);return;}selection.annual=form.elements.annual.checked;selection.dates=[...$('dates').querySelectorAll('input:checked:not(:disabled)')].map(x=>x.value);priced=await call('quote','POST',selection);requestId=[...crypto.getRandomValues(new Uint8Array(24))].map(x=>x.toString(16).padStart(2,'0')).join('');$('summary-lines').replaceChildren();line($('summary-lines'),'Previously booked: '+(priced.previousDates.join(', ')||'None'));for(const item of priced.items)line($('summary-lines'),(item.label||item.date)+' — '+money(item.amountMinor));form.hidden=true;$('order-summary').hidden=false;if(internal){$('payment-explanation').textContent='This complimentary registration does not require payment.';$('pay').textContent='Complete complimentary registration';}notice('Review your selection before paying.');await preparePayment();});};
$('edit').onclick=()=>{$('order-summary').hidden=true;form.hidden=false;focusWelcome($('welcome'));};
async function preparePayment(){
 $('amount-due').textContent=internal?'Complimentary total: $0':'Total due: '+money(priced.amountMinor);
 showPassOffer('review',priced.dates,priced);
 const finish=beginReview($('summary-title'),$('embedded-payment'));
 try{await loadPaymentFields();}finally{finish();}
}
async function loadPaymentFields(){
 $('pay').dataset.locked='true';$('pay').disabled=true;
 if(internal){$('pay').dataset.locked='false';$('pay').disabled=false;return;}
 if(checkout){await checkout.close();checkout=null;}
 for(const id of ['card-number','card-expiry','card-cvv','paypal-buttons'])$(id).replaceChildren();
 $('embedded-payment').hidden=false;$('paypal-alternative').hidden=true;
 $('pay').textContent='Pay '+money(priced.amountMinor);
 $('cardholder-name').value=selection?.contactName||form.elements.contactName.value||'';
 const sdk=await loadPayPal(await call('payment-config'));
 const callbacks=paymentCallbacks({
  create:async()=>{
   if(registration){const result=await call('registrations/'+registration);return result;}
   const result=await call('registrations','POST',{...selection,quoteToken:priced.quoteToken,requestId});
   registration=result.id;save(true);
   lockSelection();return result;
  },
  capture:()=>call('registrations/'+registration+'/capture','POST',{}),
  approved:result=>{renderResult(result);if(result.state!=='paid')confirmPayment();},
  error:e=>{notice(e.message);if(registration){lockSelection();confirmPayment();}},
  canceled:()=>notice('PayPal was closed without completing payment. You can use the card fields or cancel this unpaid registration.')
 });
 checkout=await mountCheckout({sdk,callbacks});
 $('paypal-alternative').hidden=false;$('pay').dataset.locked='false';$('pay').disabled=false;
 if(registration)lockSelection();
}
function lockSelection(){
 $('review-offer').hidden=true;
 $('edit').dataset.locked='true';$('edit').disabled=true;
 $('payment-status').hidden=true;$('cancel-payment').hidden=false;
}
$('pay').onclick=()=>action(async()=>{
 if(internal){const result=await call('registrations','POST',{...selection,quoteToken:priced.quoteToken,requestId});registration=result.id;save();renderResult(result);return;}
 if(checkout){notice("We're confirming your payment. Please wait.");try{await checkout.submit();}finally{if(registration)confirmPayment();}}
});
function confirmPayment(){
 if(!registration)return;
 stopPaymentWatch?.();
 $('pay').dataset.locked='true';$('pay').disabled=true;
 $('paypal-alternative').hidden=true;$('cancel-payment').hidden=true;
 notice("We're confirming your payment. Please wait.");
 stopPaymentWatch=watchPayment({read:()=>call('registrations/'+registration),show:result=>{
  if(['paid','failed','cancelled','expired','review'].includes(result.state)||['CREATED','PAYER_ACTION_REQUIRED'].includes(result.paymentStatus))renderResult(result);
 },pending:long=>notice(long?'Confirmation is taking longer than expected. Do not submit another payment yet. Keep this tab and return to this page to retrieve the result automatically.':"We're confirming your payment. Please wait.")});
}
$('payment-status').onclick=()=>action(async()=>renderResult(await call('registrations/'+registration)));
$('cancel-payment').onclick=()=>action(async()=>renderResult(await call('registrations/'+registration+'/cancel','POST',{})));
async function resumePayment(result){
 priced=result.quote;
 $('result').hidden=true;$('order-summary').hidden=false;
 $('summary-lines').replaceChildren();
 for(const item of priced.items)line($('summary-lines'),(item.label||item.date)+' — '+money(item.amountMinor));

 await preparePayment();
}
function renderResult(result){
 const view=confirmationView(result);
 const entering=$('result').hidden||$('result-title').textContent!==view.title;
 $('registration-intro').hidden=true;
 form.hidden=true;$('email-form').hidden=true;$('code-form').hidden=true;$('order-summary').hidden=true;$('result').hidden=false;$('result-details').replaceChildren();
 const paid=result.state==='paid';
 if(result.id===registration){
  try{save(view.checkPayment);}catch{/* Storage failure must not hide a verified result. */}
 }
 $('result-title').textContent=view.title;
 line($('result-details'),'Confirmation reference: '+result.id);
 if(result.vendorName)line($('result-details'),'Vendor: '+result.vendorName);
 if(view.pageOnly){line($('result-details'),'We’ll review your updates before publishing them. No payment was required.');}
 else{line($('result-details'),(result.quote.annual?'Season pass: ':'Dates: ')+result.quote.dates.join(', '));line($('result-details'),result.mode==='complimentary'?'Complimentary registration':money(result.quote.amountMinor));}
 if(['CREATED','PAYER_ACTION_REQUIRED'].includes(result.paymentStatus))line($('result-details'),'PayPal has not completed this payment. Return to secure payment to check your card details and continue with this same order.');
 if(result.state==='expired')line($('result-details'),'This unpaid checkout expired. No payment was confirmed; use Manage my registration to choose dates again.');
 if(paid)line($('result-details'),'Thank you for joining us! The organizer will review your booking and any page changes before publishing them. You’ll receive a separate email with your vendor-page link when everything is published.');
 if(result.state==='failed')line($('result-details'),'The payment was declined. No paid booking was confirmed. Use Manage my registration to choose your dates and try again.');
 if(view.confirmation)line($('result-details'),view.confirmation);
 if(view.payment&&result.state==='awaiting_approval'){const button=document.createElement('button');button.textContent='Return to secure payment';button.onclick=()=>action(()=>resumePayment(result));$('result-details').append(button);}
 $('manage-registration').hidden=!view.manage;
 $('capture').hidden=true;$('cancel').hidden=!view.payment||result.state!=='awaiting_approval';$('check-status').hidden=true;
 notice(result.state==='submitted'?'Your page updates have been sent for review. No payment was taken.':paid?'Keep your confirmation reference for your records.':'No paid confirmation is issued until payment is verified.');
 if(entering)focusWelcome($('result-title'));
}
$('capture').onclick=()=>action(async()=>renderResult(await call('registrations/'+registration+'/capture','POST',{})));
$('check-status').onclick=()=>action(async()=>renderResult(await call('registrations/'+registration)));
$('cancel').onclick=()=>action(async()=>{renderResult(await call('registrations/'+registration+'/cancel','POST',{}));notice('Unpaid registration cancelled. Reload this page to start a new selection.');});
if((registration&&token)||managing)openBooking(option);
if(registration&&token){action(async()=>{const result=await call('registrations/'+registration);renderResult(result);if(['capturing','awaiting_approval'].includes(result.state))confirmPayment();if(params.get('cancel')==='1')notice('Payment was not completed. Return to secure payment or cancel the unpaid registration below.');});}
else if(token){
 const restore=()=>action(async()=>{profile=await call('profile');renderProfile();});
 if(managing)restore();
 else $('booking-options').addEventListener('click',event=>{
  if(event.target.closest('#season-option,#individual-option')&&!profile)restore();
 });
}

$('manage-registration').href='/booktest/?manage=1'+(internal?'&flow=internal':'');
