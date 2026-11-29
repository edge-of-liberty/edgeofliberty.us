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
