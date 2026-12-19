import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const source=readFileSync(new URL('../../booktest/review-state.js',import.meta.url),'utf8');
const {canReview,withDisabledButtons}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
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
