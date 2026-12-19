import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const script=readFileSync(new URL('../../booktest/booking.js',import.meta.url),'utf8');
const submit={preventDefault(){}};
function setup(){
 const elements={},renders=[],previews=[],calls=[];
 const $=id=>elements[id]??={value:'',focus(){}};
 let pending;
 const context={$,profile:{confirmedEmail:'new@example.org'},action:fn=>pending=fn(),
  renderProfile:newVendor=>renders.push(newVendor),showPreview:url=>previews.push(url),save(){},
  call:async(path,method,input)=>{
   calls.push(path);
   if(path==='challenge')return {challenge:'fixture'};
   if(path==='verify')return {token:'proof',vendor:{name:'Shop'}};
   if(input.previousEmail)assert.equal(input.proofToken,'proof');
   return {found:input.pageUrl!=='missing',name:'Shop',pageUrl:'/shop/',canContinue:!!input.previousEmail};
  }};
 runInNewContext(script.slice(script.indexOf('let previousChallenge'),script.indexOf('function renderProfile(')),context);
 return {$,renders,previews,calls,context,send:async id=>{$(id).onsubmit(submit);await pending;}};
}
test('URL preview grants no access and a failed search still allows immediate new registration',async()=>{
 const {$,send,renders,previews,context}=setup();
 $('previous-url').value='missing';await send('find-page');
 assert.match($('lookup-result').textContent,/No matching/);
 $('previous-url').value='https://www.edgeofliberty.us/shop/';await send('find-page');
 assert.deepEqual(previews,['/shop/']);assert.ok($('continue-existing').hidden);
 $('continue-existing').onclick();assert.deepEqual(renders,[]);
 $('create-vendor-page').onclick();assert.deepEqual(renders,[true]);assert.equal(context.profile.confirmedEmail,'new@example.org');
});
test('previous inbox proof precedes discovery and switching requires explicit continuation',async()=>{
 const {$,send,calls,context}=setup();
 $('previous-email').value='old@example.org';await send('find-page');
 assert.deepEqual(calls,['challenge']);
 await send('previous-proof');assert.deepEqual(calls,['challenge','verify','lookup']);
 assert.equal(context.profile.confirmedEmail,'new@example.org');
 $('continue-existing').onclick();assert.equal(context.token,'proof');
});
