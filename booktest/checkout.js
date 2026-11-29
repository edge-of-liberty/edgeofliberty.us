// PayPal owns all card inputs/iframes. Card numbers and security codes never
// enter our application state, requests, storage or logs.
let sdkPromise;
export function loadPayPal(config, document=globalThis.document){
 if(config.mode!=='sandbox'||!config.clientId||config.currency!=='USD')throw new Error('Sandbox card checkout is unavailable. No payment was taken.');
 if(!sdkPromise){
  sdkPromise=new Promise((resolve,reject)=>{
   const script=document.createElement('script');
   const query=new URLSearchParams({'client-id':config.clientId,components:'buttons,card-fields',currency:config.currency,intent:'capture',commit:'true'});
   script.src='https://www.paypal.com/sdk/js?'+query;
   script.onload=()=>resolve(globalThis.paypal);
   script.onerror=()=>{sdkPromise=undefined;reject(new Error('PayPal could not load. Check your connection or content blocker and try again.'));};
   document.head.append(script);
  });
 }
 return sdkPromise;
}

// Both payment methods share a single server-created registration/order and
// capture promise. A canceled popup or declined card cannot create a new order.
export function paymentCallbacks({create, capture, approved, error, canceled}){
 let orderPromise,capturePromise;
 return {
  createOrder(){
   if(!orderPromise)orderPromise=Promise.resolve().then(create).then(result=>{
    if(result.state!=='awaiting_approval'||!result.orderId)throw new Error('The payment order needs a status check. Do not start another payment.');
    return result.orderId;
   }).catch(e=>{orderPromise=undefined;throw e;});
   return orderPromise;
  },
  onApprove(data){
   if(!capturePromise)capturePromise=Promise.resolve().then(async()=>{
    const orderId=await this.createOrder();
    if(data.orderID!==orderId)throw new Error('Payment reference mismatch. No confirmation was issued.');
    return approved(await capture());
   }).catch(e=>{error(e);throw e;});
   return capturePromise;
  },
  onCancel(){canceled();},
  onError(){error(new Error('The payment could not be completed. Check your card details, or check payment status if you already submitted payment.'));}
 };
}

export async function mountCheckout({sdk,callbacks,document=globalThis.document}){
 // Bind callbacks explicitly: PayPal controls the callback receiver.
 const options={createOrder:()=>callbacks.createOrder(),onApprove:data=>callbacks.onApprove(data),onCancel:()=>callbacks.onCancel(),onError:()=>callbacks.onError()};
 const fields=sdk.CardFields({...options,style:{input:{'font-size':'16px','font-family':'sans-serif','color':'#111827'},'.invalid':{color:'#b91c1c'}}});
 if(!fields.isEligible())throw new Error('Embedded card payment is unavailable for this PayPal configuration or browser. No payment was taken. Please contact the organizer.');
 const inputs=[fields.NumberField({placeholder:'Card number'}),fields.ExpiryField({placeholder:'MM / YY'}),fields.CVVField({placeholder:'Security code'})];
 await Promise.all(inputs.map((field,i)=>field.render(['#card-number','#card-expiry','#card-cvv'][i])));
 const buttons=sdk.Buttons({...options,fundingSource:sdk.FUNDING.PAYPAL,style:{layout:'vertical',label:'paypal',height:45}});
 await buttons.render('#paypal-buttons');
 return {
  async submit(){
   const state=await fields.getState();
   if(!state.isFormValid)throw new Error('Please check your card number, expiration date and security code.');
   // Registration contact name is prefilled, but can differ from cardholder.
   try{await fields.submit({name:document.getElementById('cardholder-name').value});}
   catch{throw new Error('Payment was not confirmed. Check your card details or use Check payment status before trying again.');}
  },
  async close(){await Promise.all([...inputs.map(field=>field.close()),buttons.close()]);}
 };
}
