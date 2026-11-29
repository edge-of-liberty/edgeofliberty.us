// Presentation only: the API remains authoritative for availability and prices.
export function vendorView(profile){
 const count=profile.existing.dates.length;
 return {canPurchase:!profile.existing.annual,status:profile.existing.annual?'Your full 2027 season is booked':profile.approvalPending?'Payment received · awaiting organizer approval':count?`${count} ${count===1?'date':'dates'} booked for 2027`:'Choose your place in the 2027 season'};
}
export function previewPath(value){
 try{const url=new URL(value);return url.protocol==='https:'&&['www.edgeofliberty.us','edgeofliberty.us'].includes(url.hostname)&&/^\/[a-z0-9-]+\/$/.test(url.pathname)?url.pathname:null;}catch{return null;}
}

export function confirmationView(result){
 const pageOnly=result.state==='submitted'&&result.quote.amountMinor===0;
 const payment=result.quote.amountMinor>0&&result.mode!=='complimentary'&&!pageOnly;
 return {pageOnly,payment,checkPayment:payment&&!['paid','cancelled','expired'].includes(result.state),manage:['paid','submitted','cancelled','expired','failed'].includes(result.state),title:pageOnly?'Your page changes have been submitted for review.':result.state==='paid'?'Payment received — pending organizer approval':'Registration: '+result.state.replaceAll('_',' ')};
}
export function registrationSession(storage,key,fresh=false){
 if(fresh){storage.removeItem(key);return {};}
 try{return JSON.parse(storage.getItem(key)||'{}');}catch{return {};}
}

export function resetRegistrationSessions(storage,path,params){
 if(path!=='/booktest/'||params.get('reset')!=='1')return false;
 for(const key of ['eol-registration-paypal','eol-registration-internal'])storage.removeItem(key);
 params.delete('reset');return true;
}
