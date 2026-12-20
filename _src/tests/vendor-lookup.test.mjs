import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const script=readFileSync(new URL('../../booktest/booking.js',import.meta.url),'utf8');
const validation=readFileSync(new URL('../../booktest/validation.js',import.meta.url),'utf8');
const {validateEmail}=await import('data:text/javascript;base64,'+Buffer.from(validation).toString('base64'));
const submit={preventDefault(){}};
function setup(){
 const elements={},renders=[],previews=[],calls=[];
 const $=id=>elements[id]??={value:'',focus(){}};
 let pending;
 const context={$,focusWelcome:heading=>heading.focus(),validateEmail,profile:{confirmedEmail:'new@example.org'},action:fn=>pending=fn(),
  renderProfile:newVendor=>renders.push(newVendor),showPreview:url=>previews.push(url),save(){},
  call:async(path,method,input)=>{
   calls.push(path);
   if(path==='challenge')return {challenge:'fixture'};
   if(path==='verify')return {token:'proof',vendor:{name:'Shop'}};
   if(input.previousEmail&&input.previousEmail!=='new@example.org')assert.equal(input.proofToken,'proof');
   return {found:input.pageUrl!=='https://www.edgeofliberty.us/missing/',name:'Shop',pageUrl:'/shop/',canContinue:!!input.previousEmail};
  }};
 runInNewContext(script.slice(script.indexOf('let previousChallenge'),script.indexOf('function renderProfile(')),context);
 return {$,renders,previews,calls,context,send:async id=>{$(id).onsubmit(submit);await pending;}};
}
test('URL preview grants no access and a failed search still allows immediate new registration',async()=>{
 const {$,send,renders,previews,context}=setup();
 $('vendor-identifier').value='edgeofliberty.us/missing';await send('find-page');
 assert.match($('lookup-result').textContent,/No matching/);
 $('vendor-identifier').value='https://www.edgeofliberty.us/shop/';await send('find-page');
 assert.deepEqual(previews,['/shop/']);assert.ok($('continue-existing').hidden);
 $('continue-existing').onclick();assert.deepEqual(renders,[]);
 $('create-vendor-page').onclick();assert.deepEqual(renders,[true]);assert.equal(context.profile.confirmedEmail,'new@example.org');
});
test('previous inbox proof precedes discovery and switching requires explicit continuation',async()=>{
 const {$,send,calls,context}=setup();
 $('vendor-identifier').value='old@example.org';await send('find-page');
 assert.deepEqual(calls,['challenge']);
 await send('previous-proof');assert.deepEqual(calls,['challenge','verify','lookup']);
 assert.equal(context.profile.confirmedEmail,'new@example.org');
 $('continue-existing').onclick();assert.equal(context.token,'proof');
});
test('unidentified vendors see the new-page action first and a single labeled lookup field',()=>{
 const html=readFileSync(new URL('../../booktest/index.html',import.meta.url),'utf8');
 const section=html.split('id="participation">')[1].split('</section>')[0];
 const initial=section.split('<p id="lookup-result"')[0];
 assert.equal(initial.match(/<input /g).length,1);
 assert.match(initial,/for="vendor-identifier"/);
 assert.doesNotMatch(section,/mailto:|contact the organizer/i);
 assert.equal(initial.replace(/<input [^>]+>/g,'INPUT').replace(/<[^>]+>/g,'').trim().replace(/\s+/g,' '),
  "Let's get you registered! We couldn't find a vendor registration associated with your email address. If you're new, select Start a New Vendor Page. Start a New Vendor Page If you've participated before, enter either the email address you previously used or the URL of your vendor page. INPUT Find My Vendor Information");
});
test('same verified address reuses proof and invalid identifiers never request codes',async()=>{
 const {$,send,calls}=setup();
 for(const input of ['','not an address','https://edgeofliberty.us.example.org/shop/','https://example.org/path@site.org']){
  $('vendor-identifier').value=input;await send('find-page');
 }
 assert.deepEqual(calls,[]);
 $('vendor-identifier').value=' NEW@EXAMPLE.ORG ';await send('find-page');
 assert.deepEqual(calls,['lookup']);
});
test('changing the identifier invalidates any outstanding previous-address challenge',async()=>{
 const {$,send,calls}=setup();
 $('vendor-identifier').value='old@example.org';await send('find-page');
 $('vendor-identifier').value='https://edgeofliberty.us/shop/?ref=mail';$('find-page').oninput();
 await send('previous-proof');await send('find-page');
 assert.deepEqual(calls,['challenge','lookup']);assert.ok($('continue-existing').hidden);
});
