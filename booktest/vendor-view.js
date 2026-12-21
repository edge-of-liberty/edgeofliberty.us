// Presentation only: the API remains authoritative for availability and prices.
export function vendorView(profile){
 const count=profile.existing.dates.length;
 return {canPurchase:!profile.existing.annual,status:profile.existing.annual?'Your full 2027 season is booked':profile.approvalPending?'Payment received · awaiting organizer approval':count?`${count} ${count===1?'date':'dates'} booked for 2027`:'Register for the 2027 Craft Fair Season'};
}
export function previewPath(value){
 try{const url=new URL(value);return url.protocol==='https:'&&['www.edgeofliberty.us','edgeofliberty.us'].includes(url.hostname)&&/^\/[a-z0-9-]+\/$/.test(url.pathname)?url.pathname:null;}catch{return null;}
}

export function confirmationView(result){
 const pageOnly=result.state==='submitted'&&result.quote.amountMinor===0;
 const payment=result.quote.amountMinor>0&&result.mode!=='complimentary'&&!pageOnly;
 const confirmation=result.state==='paid'?'Check your email for your booking confirmation.':'';
 return {pageOnly,payment,confirmation,checkPayment:payment&&!['paid','cancelled','expired'].includes(result.state),manage:(result.state==='paid'&&!payment)||['submitted','cancelled','expired','failed'].includes(result.state),title:pageOnly?'Your page changes have been submitted for review.':result.state==='paid'?"Thank you! Your payment was received.":({failed:'Your payment was not completed.',expired:'This checkout has expired.',cancelled:'Your unpaid checkout was cancelled.',review:'Your payment needs a closer look.',awaiting_approval:'Your payment is not complete yet.',capturing:'We’re confirming your payment.'}[result.state]||'We’re checking your registration.')};
}
// A stored receipt is a recovery reference, never the next checkout's order.
export function reviewRegistration(saved,params){
 const id=params.get('registration');
 return saved.token&&params.getAll('registration').length===1&&/^[a-f0-9]{48}$/.test(id)&&id===saved.registration?id:'';
}
export function recoveryLink(saved,internal){
 if(!saved.token||!saved.pending||!/^[a-f0-9]{48}$/.test(saved.registration))return '';
 return '/booktest/?registration='+saved.registration+(internal?'&flow=internal':'');
}
export function registrationSession(storage,key,fresh=false){
 try{const saved=JSON.parse(storage.getItem(key)||'{}');
  if(fresh){const session=saved.token?{token:saved.token}:{};storage.setItem(key,JSON.stringify(session));return session;}
  return saved;
 }catch{return {};}
}

export function resetRegistrationSessions(storage,path,params){
 if(path!=='/booktest/'||params.get('reset')!=='1')return false;
 for(const key of ['eol-registration-paypal','eol-registration-internal'])storage.removeItem(key);
 params.delete('reset');return true;
}

export function profileNotice(profile){
 return profile.approvalPending?'Your payment is recorded and is awaiting organizer approval. Additional purchases are blocked until review is complete.':profile.pending?'An unpaid checkout is still holding dates. Finish or cancel it in the original tab; unused checkout holds expire after 15 minutes.':profile.existing.annual?'':'Choose your dates, then review the current price.';
}
export function profileValues(profile){
 const values={name:profile.vendor?.name||''};
 for(const field of ['contactName','phone','shortDescription','description','products','website','store','facebook','instagram','youtube','tiktok','publicEmail','publicPhone'])values[field]=profile.vendor?.profile?.[field]||'';
 return values;
}

export function focusWelcome(heading){
 heading.focus({preventScroll:true});
 heading.scrollIntoView({block:'start',behavior:'instant'});
}

// Mirror _src/parse_csv.py slugify only for finding a public link after email verification.
export function archiveLink(name, links){
 const slug=name.normalize('NFKD').replace(/[^\x00-\x7f]|&/g,'').toLowerCase()
  .replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
 if(!slug)return null;
 const expected='https://blog.edgeofliberty.us/'+slug;
 return links.find(url=>url===expected||url===expected+'/')||null;
}

export async function previousPage(prior){
 if(!prior?.name||prior.pageUrl||prior.needsOrganizerReview)return null;
 try{
  const response=await fetch('/404.html',{credentials:'omit',redirect:'error',signal:AbortSignal.timeout(4000)});
  if(!response.ok)return null;
  const template=document.createElement('template');
  template.innerHTML=await response.text();
  return archiveLink(prior.name,Array.from(template.content.querySelectorAll('.old-site-links a[href]'),a=>a.getAttribute('href')));
 }catch{return null;} // An unavailable directory must never block registration.
}
