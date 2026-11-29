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
