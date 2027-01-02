import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const source=readFileSync(new URL('../../booktest/review-state.js',import.meta.url),'utf8');
const {passOffer,beginReview,canReview,withDisabledButtons}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
test('Review Order enables selected purchasable dates despite an unpaid attempt',()=>{
 const profile={existing:{annual:false,dates:['2027-05-16']},pending:true};
 assert.equal(canReview(profile,false,[]),false);
 assert.equal(canReview(profile,false,['2027-07-11','2027-08-22']),true);
 assert.equal(canReview(profile,true,[]),true);
 assert.equal(canReview({...profile,existing:{annual:true}},false,['2027-07-11']),false);
});
test('request failure shows an error and restores review without unlocking ineligible actions',async()=>{
 const buttons=[{disabled:false,dataset:{locked:'false'}},{disabled:true,dataset:{locked:'true'}}];let message;
 await withDisabledButtons(buttons,async()=>{assert.ok(buttons.every(b=>b.disabled));throw Error('Could not retrieve price. Try again.');},text=>message=text);
 assert.equal(message,'Could not retrieve price. Try again.');assert.equal(buttons[0].disabled,false);assert.equal(buttons[1].disabled,true);
 let completed=false;await withDisabledButtons(buttons,async()=>{completed=true;},()=>{});assert.ok(completed);assert.equal(buttons[0].disabled,false);
});
test('verification errors give recovery steps without walk-in or payment advice',async()=>{
 const {verificationFailure}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
 for(const code of ['planning_unavailable','connection','booking_unavailable','verification_email_unavailable','too_many_requests']){
  const message=verificationFailure('challenge',code);
  assert.match(message,/inbox|latest/);assert.doesNotMatch(message,/walk-in|payment/);
 }
 assert.match(verificationFailure('verify','planning_unavailable'),/same code/);
 assert.equal(verificationFailure('quote','planning_unavailable'),'');
});
test('pass savings use live eligibility, offer prices and the server review total',()=>{
 const dates=Array.from({length:13},(_,i)=>String(i));
 const p={existing:{dates:[]},dates,offers:Object.fromEntries(dates.map(d=>[d,{amountMinor:2500}])),passMinor:25000};
 for(const count of [9,10])assert.equal(passOffer(p,dates.slice(0,count)),null);
 for(const count of [11,12,13])assert.equal(passOffer(p,dates.slice(0,count)).savings,(count-10)*2500);
 assert.equal(passOffer(p,dates,{amountMinor:27000}).savings,2000);
 p.passMinor=30000;assert.equal(passOffer(p,dates).savings,2500);
 p.existing.dates=['0'];assert.equal(passOffer(p,dates),null);
});
test('review focuses top and prevents hosted autofocus while respecting subsequent keyboard navigation',()=>{
 let focus=0,scroll=0;
 const win=new EventTarget(),panel={},title={closest:()=>null,focus:o=>{assert.ok(o.preventScroll);focus++;},scrollIntoView:o=>{assert.equal(o.block,'start');scroll++;}};
 const finish=beginReview(title,panel,win);
 assert.equal(focus,1);assert.ok(panel.inert);finish();assert.equal(scroll,2);assert.ok(!panel.inert);
 const second=beginReview(title,panel,win);win.dispatchEvent(new Event('keydown'));second();assert.equal(focus,3);
});

test('double pass savings compare doubled dates to doubled pass without doubling server quotes twice',()=>{
 const dates=Array.from({length:13},(_,i)=>String(i));
 const p={existing:{dates:[]},dates,offers:Object.fromEntries(dates.map(d=>[d,{amountMinor:2500}])),passMinor:25000};
 assert.equal(passOffer(p,dates.slice(0,10),undefined,true),null);
 assert.deepEqual(passOffer(p,dates,undefined,true),{total:65000,savings:15000,count:13});
 assert.deepEqual(passOffer(p,dates,{amountMinor:65000},true),{total:65000,savings:15000,count:13});
});
