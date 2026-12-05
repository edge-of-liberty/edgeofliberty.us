import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
// Load the browser ES module without changing the website's package settings.
const source=readFileSync(new URL('../../booktest/checkout.js',import.meta.url),'utf8');
const {paymentCallbacks,mountCheckout,loadPayPal}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
function fixture(){
 const counts={create:0,capture:0,approved:0,error:0,canceled:0};
 const callbacks=paymentCallbacks({create:async()=>{counts.create++;return {state:'awaiting_approval',orderId:'ORDER1'};},capture:async()=>{counts.capture++;return {state:'paid'};},approved:r=>{assert.equal(r.state,'paid');counts.approved++;},error:()=>counts.error++,canceled:()=>counts.canceled++});
 return {callbacks,counts};
}
test('card and PayPal callbacks share one order, capture and confirmed result',async()=>{
 const {callbacks,counts}=fixture();
 assert.deepEqual(await Promise.all([callbacks.createOrder(),callbacks.createOrder()]),['ORDER1','ORDER1']);
 await Promise.all([callbacks.onApprove({orderID:'ORDER1'}),callbacks.onApprove({orderID:'ORDER1'})]);
 assert.deepEqual(counts,{create:1,capture:1,approved:1,error:0,canceled:0});
});
test('cancel and SDK errors never capture or confirm; mismatched approval fails closed',async()=>{
 const {callbacks,counts}=fixture();callbacks.onCancel();callbacks.onError();
 assert.equal(counts.capture,0);assert.equal(counts.approved,0);
 await assert.rejects(callbacks.onApprove({orderID:'OTHER'}),/mismatch/);
 assert.equal(counts.capture,0);assert.equal(counts.approved,0);
});
test('uncertain order and capture results never create duplicate payments',async()=>{
 let captures=0,approved=0;
 const callbacks=paymentCallbacks({create:async()=>({state:'awaiting_approval',orderId:'ORDER1'}),capture:async()=>{captures++;throw Error('unknown');},approved:()=>approved++,error:()=>{},canceled:()=>{}});
 await assert.rejects(callbacks.onApprove({orderID:'ORDER1'}));
 await assert.rejects(callbacks.onApprove({orderID:'ORDER1'}));
 assert.equal(captures,1);assert.equal(approved,0);
 const pending=paymentCallbacks({create:async()=>({state:'creating_paypal'}),error:()=>{}});
 await assert.rejects(pending.createOrder(),/status check/);
});
test('hosted fields validate before submit; name only is passed; ineligibility has no redirect fallback',async()=>{
 let valid=false,submitted,closed=0;const rendered=[];
 const input=()=>({render:async selector=>rendered.push(selector),close:async()=>closed++});
 const fields={isEligible:()=>true,NumberField:input,ExpiryField:input,CVVField:input,getState:async()=>({isFormValid:valid}),submit:async options=>{submitted=options;}};
 const sdk={CardFields:()=>fields,Buttons:()=>({render:async()=>{},close:async()=>closed++}),FUNDING:{PAYPAL:'paypal'}};
 const checkout=await mountCheckout({sdk,callbacks:fixture().callbacks,document:{getElementById:()=>({value:'Test Vendor'})}});
 await assert.rejects(checkout.submit(),/check your card/);assert.equal(submitted,undefined);
 valid=true;await checkout.submit();assert.deepEqual(submitted,{name:'Test Vendor'});
 assert.deepEqual(rendered,['#card-number','#card-expiry','#card-cvv']);await checkout.close();assert.equal(closed,4);
 fields.isEligible=()=>false;await assert.rejects(mountCheckout({sdk,callbacks:fixture().callbacks}),/unavailable/);
 assert.throws(()=>loadPayPal({mode:'live',clientId:'fixture',currency:'USD'}),/Card checkout/);
});
const {watchPayment}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
test('automatic confirmation reads only the same transaction and stops on verified payment',async()=>{
 let reads=0,shown=[],scheduled;
 watchPayment({read:async()=>({state:++reads===1?'capturing':'paid'}),show:r=>shown.push(r.state),pending:()=>{},schedule:fn=>{scheduled=fn;}});
 await new Promise(resolve=>setImmediate(resolve));assert.deepEqual(shown,['capturing']);
 await scheduled();assert.deepEqual(shown,['capturing','paid']);assert.equal(reads,2);
});
test('unsubmitted order offers recovery without announcing payment; uncertain checks are bounded',async()=>{
 let scheduled=0,shown;
 watchPayment({read:async()=>({state:'awaiting_approval',paymentStatus:'CREATED'}),show:r=>shown=r,pending:()=>{},schedule:()=>scheduled++});
 await new Promise(resolve=>setImmediate(resolve));assert.equal(shown.state,'awaiting_approval');assert.equal(scheduled,0);
 let long=false;
 watchPayment({read:async()=>{throw Error('offline');},show:()=>assert.fail(),pending:value=>long=value,limit:1,schedule:()=>scheduled++});
 await new Promise(resolve=>setImmediate(resolve));assert.equal(long,true);assert.equal(scheduled,0);
});
test('hosted frame dimensions and mobile columns are explicitly contained',()=>{
 const css=readFileSync(new URL('../../booktest/booking.css',import.meta.url),'utf8');
 assert.match(css,/\.card-field iframe\{[^}]*height:100%!important/);
 assert.match(css,/\.card-row>div\{min-width:0/);assert.match(css,/\.card-field\{min-height:78px/);assert.doesNotMatch(css,/\.card-field\{height:52px/);
});
test('verification and combined booking editing are explained without changing submission types',()=>{
 const html=readFileSync(new URL('../../booktest/index.html',import.meta.url),'utf8');
 assert.match(html,/Why do we ask you to verify your email/);assert.match(html,/Enter your 6-digit code/);
 assert.match(html,/Book dates \(with optional page changes\)/);assert.match(html,/Add page changes to this booking/);
 const js=readFileSync(new URL('../../booktest/booking.js',import.meta.url),'utf8');
 assert.match(js,/selection=Object.fromEntries\(new FormData\(form\)\)/);
 assert.match(js,/form.elements.review.value=editing\?'edit':'good'/);
});
