import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const load=async file=>import('data:text/javascript;base64,'+Buffer.from(readFileSync(new URL('../../booktest/'+file,import.meta.url),'utf8')).toString('base64'));
const {vendorView,previewPath}=await load('vendor-view.js');
const {canReview}=await load('review-state.js');
test('full-season vendors see status and can update their page without a purchase',()=>{
 const profile={existing:{annual:true,dates:Array(13).fill('2027-05-16')}};
 assert.equal(vendorView(profile).canPurchase,false);assert.match(vendorView(profile).status,/full 2027 season/);
 assert.equal(canReview(profile,false,[],true),true);assert.equal(canReview(profile,false,['2027-05-16']),false);
});
test('partial bookings and pending approval remain distinct',()=>{
 const profile={existing:{annual:false,dates:['2027-05-16']}};
 assert.equal(vendorView(profile).status,'1 date booked for 2027');assert.equal(vendorView(profile).canPurchase,true);
 assert.match(vendorView({...profile,approvalPending:true}).status,/awaiting organizer/);
});
test('preview only embeds a same-site vendor path, never arbitrary URLs',()=>{
 assert.equal(previewPath('https://www.edgeofliberty.us/luciano-orion/'),'/luciano-orion/');
 for(const url of ['javascript:alert(1)','https://attacker.example/page/','https://edgeofliberty.us.evil.com/page/',null])assert.equal(previewPath(url),null);
});
test('shared customer page has accessible preview and no sandbox copy or edit radio controls',()=>{
 const html=readFileSync(new URL('../../booktest/index.html',import.meta.url),'utf8');
 assert.match(html,/iframe id="vendor-frame" title=/);assert.match(html,/id="full-page" target="_blank"/);
 assert.doesNotMatch(html,/type="radio"|PayPal Sandbox|SANDBOX TEST/);
 assert.match(html,/id="purchase-controls"/);assert.match(html,/id="confirmed-email"/);
});
