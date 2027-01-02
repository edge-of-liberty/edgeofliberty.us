// A pending checkout is not a paid date and must not permanently disable review.
// The server remains authoritative for temporary holds, prices and availability.
export function canReview(profile,annual,selectedDates,pageOnly=false){
 return !!profile&&(pageOnly||(!profile.existing.annual&&(annual||selectedDates.length>0)));
}
export async function withDisabledButtons(buttons,fn,onError){
 buttons.forEach(button=>button.disabled=true);
 try{return await fn();}
 catch(error){onError(error.message);}
 finally{buttons.forEach(button=>button.disabled=button.dataset.locked==='true');}
}

export function verificationFailure(path,code){
 if(!['challenge','verify'].includes(path))return '';
 if(code==='too_many_requests')return 'Too many attempts. Please wait before trying again. If a code arrived, use the latest one.';
 if(code==='verification_email_unavailable')return 'We couldn’t confirm that your code was sent. Check your inbox and spam folder before trying again.';
 if(!['planning_unavailable','booking_unavailable','connection'].includes(code))return '';
 return path==='challenge'
  ? 'We couldn’t confirm your email request. Check your inbox, then try again if no code arrives.'
  : 'We couldn’t load your registration. Please try the same code again shortly.';
}

export function passOffer(profile,dates,quote,double=false){
 if(!profile?.passMinor||profile.existing.annual||profile.existing.dates.length||quote?.annual||
    profile.dates.some(d=>!profile.offers?.[d]||profile.offers[d].closed||profile.offers[d].soldOut))return null;
 const multiplier=double?2:1,pass=profile.passMinor*multiplier;
 const total=quote?.amountMinor??dates.reduce((sum,d)=>sum+profile.offers[d].amountMinor,0)*multiplier;
 return total>pass?{total,savings:total-pass,count:dates.length}:null;
}

// Keep the heading visible while provider frames mount, unless the vendor moves on.
export function beginReview(title,panel,win=window){
 let moved=false;
 const events=['pointerdown','keydown','wheel','touchstart'];
 const move=()=>{moved=true;};
 const position=()=>{
  title.focus({preventScroll:true});
  title.scrollIntoView({block:'start',behavior:'instant'});
 };
 events.forEach(e=>win.addEventListener(e,move,true));
 panel.inert=true;
 position();
 return ()=>{
  panel.inert=false;
  events.forEach(e=>win.removeEventListener(e,move,true));
  if(!moved&&!title.closest('[hidden]'))position();
 };
}
